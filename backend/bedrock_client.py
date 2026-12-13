"""
Cliente de Amazon Bedrock para TriageTI.

Utiliza la API unificada `converse` de Amazon Bedrock para clasificar tickets de TI,
proponer prioridad, redactar pasos de autoservicio para el usuario y generar una guía
técnica con comandos concretos y tiempo estimado para el especialista.

Incluye un motor heurístico de respaldo (fallback) para desarrollo local sin credenciales
de AWS o contingencia ante errores de red/cuota, garantizando alta disponibilidad.
"""

import json
import logging
import os
import re
from typing import Any, Dict, List, Optional

from rules_engine import CATEGORIAS_VALIDAS, ORDEN_PRIORIDAD, normalizar_texto

logger = logging.getLogger(__name__)

DEFAULT_MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "us.amazon.nova-lite-v1:0")
AWS_REGION = os.environ.get("AWS_REGION", os.environ.get("AWS_DEFAULT_REGION", "us-east-1"))

SYSTEM_PROMPT = """Eres un ingeniero senior de Mesa de Ayuda TI y Ciberseguridad (Nivel 2/3).
Tu tarea es analizar el reporte de un usuario escrito con sus propias palabras y devolver ÚNICAMENTE un objeto JSON válido (sin bloques markdown ```json, sin texto adicional antes ni después).

Estructura exacta del JSON requerido:
{
  "titulo_resumen": "Resumen claro del problema en máximo 65 caracteres",
  "categoria": "cuentas | correo | red | seguridad | servidores | equipos",
  "prioridad_ia": "critica | alta | media | baja",
  "explicacion_prioridad": "Explicación clara en 1 o 2 oraciones de por qué tiene esa prioridad.",
  "mensaje_usuario": "Mensaje empático y directo para el usuario final.",
  "pasos_usuario": [
    "Paso 1 seguro y sencillo que el usuario puede hacer o verificar por sí mismo",
    "Paso 2...",
    "Paso 3..."
  ],
  "pasos_tecnico": [
    "Paso técnico 1 concreto de diagnóstico o remediación",
    "Paso técnico 2...",
    "Paso técnico 3..."
  ],
  "comandos_sugeridos": [
    {
      "descripcion": "Qué hace este comando",
      "comando": "comando real de PowerShell, Bash, AWS CLI o diagnóstico de red"
    }
  ],
  "tiempo_estimado": "Ej: 15 - 30 min"
}

Reglas importantes:
1. Responde siempre en español neutro y claro.
2. Si detectas riesgo de seguridad (ransomware, malware, phishing), en `pasos_usuario` NUNCA pidas reiniciar ni borrar cosas; pide desconectar Wi-Fi/cable de red y no cerrar ventanas ni ingresar contraseñas.
3. En `comandos_sugeridos` incluye entre 2 y 3 comandos reales y seguros (sin datos sensibles reales, usa placeholders como <USUARIO> o <IP_EQUIPO>).
4. `categoria` DEBE ser exactamente una de: cuentas, correo, red, seguridad, servidores, equipos.
5. `prioridad_ia` DEBE ser exactamente una de: critica, alta, media, baja.
"""


def _extraer_json(texto: str) -> Dict[str, Any]:
    """Extrae y parsea el objeto JSON devuelto por el modelo aunque incluya bloques markdown."""
    limpio = texto.strip()
    limpio = re.sub(r"^```(?:json)?\s*", "", limpio, flags=re.IGNORECASE)
    limpio = re.sub(r"\s*```$", "", limpio)

    inicio = limpio.find("{")
    fin = limpio.rfind("}")
    if inicio != -1 and fin != -1 and fin > inicio:
        limpio = limpio[inicio : fin + 1]

    return json.loads(limpio)


def _normalizar_comandos(comandos_raw: Any) -> List[Dict[str, str]]:
    """Asegura que comandos_sugeridos sea siempre una lista de {descripcion, comando}."""
    if not isinstance(comandos_raw, list):
        return []
    resultado: List[Dict[str, str]] = []
    for item in comandos_raw[:4]:
        if isinstance(item, dict) and item.get("comando"):
            resultado.append(
                {
                    "descripcion": str(item.get("descripcion") or "Comando diagnóstico"),
                    "comando": str(item["comando"]),
                }
            )
        elif isinstance(item, str) and item.strip():
            resultado.append(
                {
                    "descripcion": "Comando sugerido",
                    "comando": item.strip(),
                }
            )
    return resultado


def _sanitizar_respuesta_ia(data: Dict[str, Any], descripcion_original: str, modelo_id: str) -> Dict[str, Any]:
    """Valida todos los campos del JSON de IA y rellena valores por defecto seguros si falta alguno."""
    categoria = str(data.get("categoria", "equipos")).lower().strip()
    if categoria not in CATEGORIAS_VALIDAS:
        categoria = "equipos"

    prioridad_ia = str(data.get("prioridad_ia", "media")).lower().strip()
    if prioridad_ia not in ORDEN_PRIORIDAD:
        prioridad_ia = "media"

    titulo = str(data.get("titulo_resumen") or descripcion_original[:60]).strip()
    if len(titulo) > 80:
        titulo = titulo[:77] + "..."

    pasos_usuario = data.get("pasos_usuario")
    if not isinstance(pasos_usuario, list) or not pasos_usuario:
        pasos_usuario = [
            "Toma una captura de pantalla del mensaje o error exacto si aparece alguno.",
            "Evita realizar cambios adicionales mientras el equipo de soporte revisa tu caso.",
        ]

    pasos_tecnico = data.get("pasos_tecnico")
    if not isinstance(pasos_tecnico, list) or not pasos_tecnico:
        pasos_tecnico = [
            "Contactar al usuario y validar alcance del incidente.",
            "Revisar logs recientes del equipo o servicio afectado.",
        ]

    comandos = _normalizar_comandos(data.get("comandos_sugeridos"))
    if not comandos:
        comandos = [
            {
                "descripcion": "Verificar eventos recientes del sistema (PowerShell)",
                "comando": "Get-EventLog -LogName System -Newest 25 | Where-Object {$_.EntryType -in 'Error','Warning'}",
            }
        ]

    return {
        "titulo_resumen": titulo,
        "categoria": categoria,
        "prioridad_ia": prioridad_ia,
        "explicacion_prioridad": str(
            data.get("explicacion_prioridad")
            or "Prioridad asignada según el impacto operativo descrito en el ticket."
        ),
        "mensaje_usuario": str(
            data.get("mensaje_usuario")
            or "Hemos recibido tu reporte y ya está clasificado para atención del equipo de TI."
        ),
        "pasos_usuario": [str(p) for p in pasos_usuario[:5]],
        "pasos_tecnico": [str(p) for p in pasos_tecnico[:6]],
        "comandos_sugeridos": comandos,
        "tiempo_estimado": str(data.get("tiempo_estimado") or "20 - 40 min"),
        "fuente_ia": "amazon-bedrock",
        "modelo_ia": modelo_id,
    }


def generar_diagnostico_respaldo(descripcion: str, motivo_fallback: str = "modo-local") -> Dict[str, Any]:
    """
    Diagnóstico heurístico local cuando se ejecuta sin conexión a Bedrock o en pruebas locales.
    Mantiene exactamente el mismo contrato JSON que Amazon Bedrock.
    """
    t = normalizar_texto(descripcion)

    if any(k in t for k in ["ransomware", "cifrado", "encriptado", "bitcoin", "rescate"]):
        return {
            "titulo_resumen": "Posible infección de ransomware / cifrado de archivos",
            "categoria": "seguridad",
            "prioridad_ia": "critica",
            "explicacion_prioridad": "Riesgo severo de propagación lateral en red y pérdida de información corporativa.",
            "mensaje_usuario": "¡Atención urgente de seguridad! Sigue únicamente estos pasos de contención inmediata.",
            "pasos_usuario": [
                "Desconecta INMEDIATAMENTE el cable de red Ethernet y apaga el Wi-Fi de tu computadora.",
                "NO apagues ni reinicies el equipo (conservar la memoria RAM ayuda a la respuesta a incidentes).",
                "No abras archivos, no conectes memorias USB ni pagues ni respondas ningún mensaje en pantalla.",
            ],
            "pasos_tecnico": [
                "Aislar el host en el EDR / switch de acceso (VLAN de cuarentena) y bloquear su MAC/IP.",
                "Deshabilitar temporalmente la cuenta de Active Directory / SSO del usuario afectado y revocar tokens.",
                "Identificar procesos sospechosos, tareas programadas y conexiones SMB activas desde otros segmentos.",
                "Restaurar archivos desde snapshots inmutables una vez contenido y analizado el vector de entrada.",
            ],
            "comandos_sugeridos": [
                {
                    "descripcion": "Deshabilitar cuenta de usuario en Active Directory (PowerShell)",
                    "comando": "Disable-ADAccount -Identity '<USUARIO_AFECTADO>'",
                },
                {
                    "descripcion": "Listar conexiones SMB y de red activas en el host afectado",
                    "comando": "Get-NetTCPConnection -State Established | Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess",
                },
                {
                    "descripcion": "Aislar adaptadores de red localmente por PowerShell remoto",
                    "comando": "Disable-NetAdapter -Name '*' -Confirm:$false",
                },
            ],
            "tiempo_estimado": "60 - 120 min",
            "fuente_ia": f"heuristica-respaldo ({motivo_fallback})",
            "modelo_ia": "motor-heuristico-local",
        }

    if any(k in t for k in ["phishing", "enlace sospechoso", "correo falso", "correo raro", "link raro"]):
        return {
            "titulo_resumen": "Reporte de correo sospechoso / posible phishing",
            "categoria": "seguridad",
            "prioridad_ia": "alta",
            "explicacion_prioridad": "Posible vector de robo de credenciales corporativas que requiere validación y bloqueo.",
            "mensaje_usuario": "Gracias por reportarlo a tiempo. No interactúes más con ese correo.",
            "pasos_usuario": [
                "No hagas clic en ningún enlace ni descargues archivos adjuntos de ese correo.",
                "Si ya ingresaste tu contraseña en esa página, cámbiala de inmediato desde el portal oficial de la empresa.",
                "No reenvíes el mensaje a otros compañeros; déjalo en tu bandeja para revisión de Seguridad TI.",
            ],
            "pasos_tecnico": [
                "Inspeccionar encabezados originales del correo (SPF, DKIM, DMARC y Return-Path).",
                "Buscar el Message-ID o remitente en todos los buzones para purgar la campaña.",
                "Si hubo clic o ingreso de clave, revocar sesiones activas, forzar cambio de contraseña y auditar reglas de reenvío.",
            ],
            "comandos_sugeridos": [
                {
                    "descripcion": "Consultar registros SPF y DMARC del dominio remitente",
                    "comando": "Resolve-DnsName -Name '<DOMINIO_SOSPECHOSO>' -Type TXT",
                },
                {
                    "descripcion": "Revocar todas las sesiones activas del usuario en Microsoft Entra / Graph",
                    "comando": "Revoke-MgUserSignInSession -UserId '<USUARIO@EMPRESA.COM>'",
                },
            ],
            "tiempo_estimado": "20 - 35 min",
            "fuente_ia": f"heuristica-respaldo ({motivo_fallback})",
            "modelo_ia": "motor-heuristico-local",
        }

    if any(k in t for k in ["internet", "wifi", "wi-fi", "red", "vpn", "conexion", "oficina"]):
        es_masivo = any(k in t for k in ["toda la oficina", "nadie", "todos", "edificio", "general"])
        return {
            "titulo_resumen": (
                "Caída de conectividad de red en oficina"
                if es_masivo
                else "Problema de conexión a red / Wi-Fi / VPN"
            ),
            "categoria": "red",
            "prioridad_ia": "media" if not es_masivo else "critica",
            "explicacion_prioridad": (
                "Afectación general de conectividad que detiene las operaciones del sitio."
                if es_masivo
                else "Afectación individual de red con posibles causas locales en adaptador, DNS o VPN."
            ),
            "mensaje_usuario": "Vamos a revisar tu conexión. Mientras tanto, prueba estas verificaciones rápidas:",
            "pasos_usuario": [
                "Desactiva el Wi-Fi durante 10 segundos y vuelve a conectarte a la red corporativa.",
                "Si estás usando VPN, desconéctala y prueba si navegas normalmente sin VPN.",
                "Verifica si tu teléfono conectado a la misma red tiene acceso o si otros compañeros tienen el mismo problema.",
            ],
            "pasos_tecnico": [
                "Verificar estado del gateway, DHCP y enlaces WAN en el firewall/router de la sede.",
                "Comprobar resolución DNS interna/externa y pérdida de paquetes hacia el gateway.",
                "Revisar logs del controlador Wi-Fi / concentrador VPN para descartar saturación del pool DHCP.",
            ],
            "comandos_sugeridos": [
                {
                    "descripcion": "Renovar concesión DHCP y limpiar caché DNS en Windows",
                    "comando": "ipconfig /release; ipconfig /renew; ipconfig /flushdns",
                },
                {
                    "descripcion": "Probar alcance al gateway y resolución DNS externa",
                    "comando": "Test-NetConnection -ComputerName 8.8.8.8 -InformationLevel Detailed",
                },
                {
                    "descripcion": "Trazar salto donde se pierde el tráfico",
                    "comando": "tracert -d 1.1.1.1",
                },
            ],
            "tiempo_estimado": "15 - 30 min",
            "fuente_ia": f"heuristica-respaldo ({motivo_fallback})",
            "modelo_ia": "motor-heuristico-local",
        }

    if any(k in t for k in ["cuenta", "contrasena", "clave", "bloquead", "sesion", "login", "mfa", "acceso"]):
        return {
            "titulo_resumen": "Problema de inicio de sesión o cuenta bloqueada",
            "categoria": "cuentas",
            "prioridad_ia": "media",
            "explicacion_prioridad": "El usuario presenta problemas de autenticación que limitan su acceso a herramientas.",
            "mensaje_usuario": "Revisaremos el estado de tu cuenta corporativa. Antes, confirma lo siguiente:",
            "pasos_usuario": [
                "Verifica que la tecla Bloq Mayús (Caps Lock) no esté activada y que el idioma del teclado sea el correcto.",
                "Espera 15 minutos sin intentar iniciar sesión de nuevo para evitar extender el bloqueo automático.",
                "Si tienes acceso al portal de autoservicio de contraseñas (SSPR), intenta el desbloqueo con tu MFA.",
            ],
            "pasos_tecnico": [
                "Verificar estado de bloqueo (LockedOut) y expiración de contraseña en el directorio de identidades.",
                "Identificar el equipo de origen de los intentos fallidos (posible credencial antigua guardada en móvil o Administrador de credenciales).",
                "Desbloquear la cuenta tras validar identidad del usuario por canal secundario autorizado.",
            ],
            "comandos_sugeridos": [
                {
                    "descripcion": "Consultar estado de bloqueo y fecha de último intento fallido en AD",
                    "comando": "Get-ADUser -Identity '<USUARIO>' -Properties LockedOut,BadLogonCount,PasswordExpired | Select-Object Name,LockedOut,BadLogonCount,PasswordExpired",
                },
                {
                    "descripcion": "Desbloquear cuenta de Active Directory",
                    "comando": "Unlock-ADAccount -Identity '<USUARIO>'",
                },
            ],
            "tiempo_estimado": "10 - 15 min",
            "fuente_ia": f"heuristica-respaldo ({motivo_fallback})",
            "modelo_ia": "motor-heuristico-local",
        }

    if any(k in t for k in ["correo", "outlook", "email", "mail", "bandeja", "adjunto"]):
        return {
            "titulo_resumen": "Incidencia con correo electrónico / cliente de correo",
            "categoria": "correo",
            "prioridad_ia": "baja",
            "explicacion_prioridad": "Incidencia puntual de cliente de correo con alternativa disponible vía webmail.",
            "mensaje_usuario": "Puedes seguir estos pasos rápidos para continuar trabajando con tu correo:",
            "pasos_usuario": [
                "Ingresa temporalmente a tu correo desde el navegador web (Webmail) para confirmar si llegan mensajes nuevos.",
                "Cierra por completo la aplicación de correo (Outlook) y vuelve a abrirla.",
                "Revisa que tu buzón no haya alcanzado el límite de almacenamiento ni tengas archivos adjuntos mayores a 25 MB en Bandeja de salida.",
            ],
            "pasos_tecnico": [
                "Validar cuota del buzón y flujo de correo (Message Trace) en el servidor de correo.",
                "Comprobar estado de sincronización del perfil OST/achivo local o complementos defectuosos.",
                "Recrear perfil de correo local si el acceso vía Webmail opera con normalidad.",
            ],
            "comandos_sugeridos": [
                {
                    "descripcion": "Iniciar Outlook en modo seguro sin complementos",
                    "comando": "outlook.exe /safe",
                },
                {
                    "descripcion": "Verificar registros MX del dominio corporativo",
                    "comando": "Resolve-DnsName -Name '<DOMINIO_EMPRESA>' -Type MX",
                },
            ],
            "tiempo_estimado": "15 - 25 min",
            "fuente_ia": f"heuristica-respaldo ({motivo_fallback})",
            "modelo_ia": "motor-heuristico-local",
        }

    if any(k in t for k in ["servidor", "base de datos", "produccion", "api", "ssl", "500", "502", "503"]):
        return {
            "titulo_resumen": "Fallo o degradación en servidor / servicio aplicativo",
            "categoria": "servidores",
            "prioridad_ia": "alta",
            "explicacion_prioridad": "Afectación a infraestructura o servicios backend que puede impactar a múltiples usuarios.",
            "mensaje_usuario": "El equipo de infraestructura ya recibió la alerta del servicio reportado.",
            "pasos_usuario": [
                "Anota la hora exacta en que notaste el error y la URL o pantalla que estabas utilizando.",
                "Recarga la página con Ctrl + F5 una sola vez para descartar caché del navegador.",
            ],
            "pasos_tecnico": [
                "Revisar métricas de CPU, memoria, espacio en disco y conexiones activas del servidor/instancia.",
                "Inspeccionar últimos errores en logs del servicio web / aplicación y estado de health checks.",
                "Validar conectividad hacia la base de datos y vigencia del certificado TLS.",
            ],
            "comandos_sugeridos": [
                {
                    "descripcion": "Verificar uso de disco, memoria y servicios fallidos en Linux",
                    "comando": "df -h && free -m && systemctl --failed",
                },
                {
                    "descripcion": "Revisar últimas 50 líneas de error del servicio en journalctl",
                    "comando": "journalctl -p err -n 50 --no-pager",
                },
            ],
            "tiempo_estimado": "30 - 45 min",
            "fuente_ia": f"heuristica-respaldo ({motivo_fallback})",
            "modelo_ia": "motor-heuristico-local",
        }

    return {
        "titulo_resumen": (descripcion.strip()[:60] + ("..." if len(descripcion.strip()) > 60 else "")),
        "categoria": "equipos",
        "prioridad_ia": "baja",
        "explicacion_prioridad": "Incidencia general de equipo o software individual sin indicadores críticos de seguridad o caída masiva.",
        "mensaje_usuario": "Recibimos tu solicitud. Puedes probar estos pasos básicos mientras un técnico toma tu ticket:",
        "pasos_usuario": [
            "Guarda tus documentos abiertos y reinicia la aplicación que presenta el inconveniente.",
            "Si el problema persiste en todo el equipo, realiza un reinicio completo del sistema.",
            "Ten a la mano una captura del mensaje de error si vuelve a aparecer.",
        ],
        "pasos_tecnico": [
            "Revisar descripción con el usuario y validar versión de sistema operativo / aplicación.",
            "Inspeccionar Visor de Eventos / consumo de recursos locales (CPU, RAM y disco).",
            "Aplicar actualización, reparación de paquete o reinstalación limpia según corresponda.",
        ],
        "comandos_sugeridos": [
            {
                "descripcion": "Listar los 10 procesos con mayor consumo de CPU y memoria (PowerShell)",
                "comando": "Get-Process | Sort-Object CPU -Descending | Select-Object -First 10 Name,Id,CPU,WorkingSet",
            },
            {
                "descripcion": "Verificar integridad de archivos del sistema en Windows",
                "comando": "sfc /scannow",
            },
        ],
        "tiempo_estimado": "20 - 30 min",
        "fuente_ia": f"heuristica-respaldo ({motivo_fallback})",
        "modelo_ia": "motor-heuristico-local",
    }


def analizar_ticket_con_ia(
    descripcion: str,
    bedrock_client: Optional[Any] = None,
    forzar_local: bool = False,
) -> Dict[str, Any]:
    """
    Invoca Amazon Bedrock (API `converse`) para analizar la descripción del problema.
    Si `forzar_local=True` o Bedrock no está disponible, utiliza el respaldo heurístico
    registrando el evento en CloudWatch / logs.
    """
    if forzar_local or os.environ.get("USE_LOCAL_AI", "").lower() in ("1", "true", "yes"):
        return generar_diagnostico_respaldo(descripcion, motivo_fallback="modo-local")

    modelo_id = os.environ.get("BEDROCK_MODEL_ID", DEFAULT_MODEL_ID)

    try:
        if bedrock_client is None:
            import boto3

            bedrock_client = boto3.client("bedrock-runtime", region_name=AWS_REGION)

        respuesta = bedrock_client.converse(
            modelId=modelo_id,
            system=[{"text": SYSTEM_PROMPT}],
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "text": (
                                "Analiza el siguiente problema de TI reportado por un usuario y "
                                f"responde únicamente con el objeto JSON solicitado:\n\n\"\"\"\n{descripcion.strip()}\n\"\"\""
                            )
                        }
                    ],
                }
            ],
            inferenceConfig={
                "maxTokens": 900,
                "temperature": 0.1,
            },
        )

        bloques = respuesta.get("output", {}).get("message", {}).get("content", [])
        texto_modelo = "".join(b.get("text", "") for b in bloques if "text" in b)
        datos_json = _extraer_json(texto_modelo)
        logger.info("Análisis completado con Amazon Bedrock (%s)", modelo_id)
        return _sanitizar_respuesta_ia(datos_json, descripcion, modelo_id)

    except Exception as exc:
        logger.warning(
            "No fue posible invocar Amazon Bedrock (%s): %s. Activando motor heurístico de respaldo.",
            modelo_id,
            str(exc),
        )
        return generar_diagnostico_respaldo(descripcion, motivo_fallback="contingencia-bedrock")
