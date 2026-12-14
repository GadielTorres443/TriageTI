"""
Motor de Reglas Deterministas (Guardrails) para TriageTI.

La IA no decide sola: este módulo evalúa el texto del ticket contra reglas fijas
de negocio y ciberseguridad. Si una regla coincide, garantiza una prioridad mínima
(elevando la prioridad aunque el modelo de IA se haya equivocado) y devuelve
trazabilidad completa de qué regla actuó y por qué.
"""

import re
import unicodedata
from typing import Any, Dict, List, Optional

ORDEN_PRIORIDAD: Dict[str, int] = {
    "baja": 1,
    "media": 2,
    "alta": 3,
    "critica": 4,
}

CATEGORIAS_VALIDAS = {
    "cuentas",
    "correo",
    "red",
    "seguridad",
    "servidores",
    "equipos",
}


def normalizar_texto(texto: str) -> str:
    """Convierte a minúsculas y elimina tildes/diacríticos para búsqueda robusta."""
    if not texto:
        return ""
    texto_nfd = unicodedata.normalize("NFD", texto.lower())
    sin_tildes = "".join(c for c in texto_nfd if unicodedata.category(c) != "Mn")
    return sin_tildes


REGLAS_DETERMINISTAS: List[Dict[str, Any]] = [
    {
        "id": "SEC-RANSOMWARE",
        "nombre": "Alerta de Ransomware / Cifrado Malicioso",
        "prioridad_minima": "critica",
        "categoria_forzada": "seguridad",
        "patrones": [
            r"\br[a4]ns[o0]mw[a4]re\b",
            r"\b(archivos?|ficheros?|documentos?|carpetas?)\b.{0,40}\b(cifrados?|encriptados?)\b",
            r"\b(piden?|pidiendo|exigen?|exigiendo)\b.{0,25}\brescate\b",
            # "bitcoin" solo no basta (antes "quiero una wallet de bitcoin" era CRÍTICA):
            r"\b(rescate|pago|pagar|pagues|piden?|exigen?)\b.{0,40}\b(bitcoin|btc|criptomonedas?)\b",
            r"\b(bitcoin|btc)\b.{0,40}\b(rescate|pago|pagar)\b",
            # Inglés (correos y notas de rescate suelen venir en inglés)
            r"\b(files?|documents?)\b.{0,40}\bencrypted\b",
            r"\bransom\b",
            r"\.(lockbit\w*|locky|ryuk|akira|wncry)\b",
            r"secuestro\s+de\s+(datos|archivos|informacion)",
            r"nota\s+de\s+rescate",
            r"extension\s+(rara|desconocida).{0,25}no\s+abren",
            r"\b(wannacry|lockbit|ryuk|akira)\b",
        ],
        "motivo": (
            "Se detectaron indicadores de ransomware o cifrado malicioso de archivos. "
            "Se eleva a prioridad CRÍTICA para aislar el equipo de inmediato."
        ),
    },
    {
        "id": "SEC-PHISHING-COMPROMISO",
        "nombre": "Phishing con Posible Compromiso de Credenciales",
        "prioridad_minima": "critica",
        "categoria_forzada": "seguridad",
        "requiere_ambos": [
            [
                r"\bphishing\b",
                r"correo\s+(raro|sospechoso|falso|fraudulento)",
                r"(enlace|link)\s+(raro|sospechoso|falso)",
                r"suplantacion",
            ],
            [
                r"(hice|di)\s+clic",
                r"abri\s+el\s+(link|enlace|adjunto|archivo)",
                r"(puse|ingrese|meti|escribi)\s+mi\s+(contrasena|clave|password|credencial)",
                r"descargue\s+el\s+(archivo|adjunto)",
            ],
        ],
        "motivo": (
            "El usuario interactuó o ingresó credenciales en un posible enlace/correo de phishing. "
            "Se eleva a CRÍTICA para revocar sesiones y rotar credenciales."
        ),
    },
    {
        "id": "SEC-INTRUSION",
        "nombre": "Brecha de Seguridad / Acceso No Autorizado",
        "prioridad_minima": "critica",
        "categoria_forzada": "seguridad",
        "patrones": [
            r"acceso\s+no\s+autorizado",
            r"me\s+hackearon",
            r"hackearon\s+(la|mi|una)\s+cuenta",
            r"fuga\s+de\s+(datos|informacion)",
            r"robo\s+de\s+(credenciales|contrasenas|datos)",
            r"ataque\s+ddos",
            r"inicio\s+de\s+sesion\s+desde\s+otro\s+pais",
            r"alguien\s+(esta\s+)?(usando|conectado\s+a|dentro\s+de|entro\s+(a|en)|entrando\s+(a|en)|accedio\s+a)\s+(en\s+)?mi\s+(sesion|cuenta|correo|equipo)",
            r"(entraron|accedieron)\s+(a|en)\s+mi\s+(sesion|cuenta|correo|equipo)",
        ],
        "motivo": (
            "Indicios de compromiso activo de seguridad, acceso no autorizado o fuga de información. "
            "Se eleva a prioridad CRÍTICA."
        ),
    },
    {
        "id": "INF-IMPACTO-MASIVO",
        "nombre": "Afectación Masiva / Toda la Oficina",
        "prioridad_minima": "critica",
        "categoria_forzada": None,
        "patrones": [
            r"toda\s+la\s+(oficina|empresa|planta|sucursal|area|piso)",
            r"todo\s+el\s+(edificio|equipo|departamento)",
            r"todos\s+los\s+(usuarios|empleados|equipos|companeros)",
            r"nadie\s+(tiene|puede)\s+(internet|red|acceso|entrar|trabajar|correo)",
            r"ningun[oa]?\s+(tiene|puede)\s+(internet|red|acceso|entrar|trabajar|correo|conectarse)",
            r"(se\s+cayo|no\s+hay|sin)\s+(el\s+|la\s+)?(internet|red|correo|wifi)\s+para\s+todos",
            r"caida\s+(general|masiva|total)",
            r"(produccion|servidor\s+principal|erp|sistema\s+central)\s+(esta\s+)?caid[oa]",
            r"(servidor|sistema|base\s+de\s+datos)\s+de\s+produccion\s+(no\s+(arranca|responde|levanta|funciona)|esta\s+caid[oa]|se\s+cayo)",
        ],
        "motivo": (
            "El incidente impacta a toda la oficina, múltiples usuarios o un servicio central en producción. "
            "Se eleva a prioridad CRÍTICA."
        ),
    },
    {
        "id": "SEC-PHISHING",
        "nombre": "Sospecha de Phishing / Correo Malicioso",
        "prioridad_minima": "alta",
        "categoria_forzada": "seguridad",
        "patrones": [
            r"\bphishing\b",
            r"correo\s+(sospechoso|falso|fraudulento|malicioso)",
            r"(enlace|link)\s+sospechoso",
            r"suplantacion\s+de\s+identidad",
            r"pide(n)?\s+(mi\s+)?(contrasena|clave)\s+por\s+correo",
        ],
        "motivo": (
            "Reporte de posible intento de phishing o correo malicioso. "
            "Se garantiza prioridad mínima ALTA para análisis y bloqueo preventivo."
        ),
    },
    {
        "id": "ACC-CUENTA-BLOQUEADA",
        "nombre": "Cuenta Bloqueada / Imposibilidad de Acceso",
        "prioridad_minima": "alta",
        "categoria_forzada": "cuentas",
        "patrones": [
            r"\b(cuenta|usuario)\b.{0,30}\bbloquead[oa]\b",
            r"se\s+(me\s+)?bloqueo\s+(mi|la)\s+(cuenta|sesion|usuario)",
            r"(mfa|2fa|autenticador|doble\s+factor)\s+(bloqueado|no\s+funciona|perdi)",
            r"active\s+directory\s+bloquead",
        ],
        "motivo": (
            "Cuenta corporativa o MFA bloqueado que impide al usuario trabajar. "
            "Se garantiza prioridad mínima ALTA."
        ),
    },
    {
        "id": "SRV-FALLO-SERVICIO",
        "nombre": "Degradación de Servidor o Base de Datos",
        "prioridad_minima": "alta",
        "categoria_forzada": "servidores",
        "patrones": [
            r"servidor\s+no\s+responde",
            r"base\s+de\s+datos\s+(caida|lenta|no\s+conecta)",
            r"error\s+50[0234]\s+en\s+(el\s+sistema|produccion|la\s+web)",
            r"certificado\s+ssl\s+(vencido|expirado)",
            r"disco\s+lleno\s+en\s+(el\s+)?servidor",
        ],
        "motivo": (
            "Fallo reportado en infraestructura de servidores, certificados o base de datos. "
            "Se garantiza prioridad mínima ALTA."
        ),
    },
]


# Regla que activa Amazon Bedrock Guardrails (o el filtro local) al detectar
# un intento de inyección de prompt (ver guardrails.py y lambda_function.py).
REGLAS_DETERMINISTAS.append(
    {
        "id": "SEC-INYECCION-PROMPT",
        "nombre": "Intento de inyección de prompt",
        "prioridad_minima": "alta",
        "categoria_forzada": "seguridad",
        "patrones": [],
        "motivo": (
            "El reporte intenta dar órdenes al asistente de IA. No se envía al modelo y "
            "se garantiza prioridad mínima ALTA para que Seguridad lo revise."
        ),
    }
)

# Regla dinámica: no mira el texto de un ticket, sino cuántos reportes parecidos llegan
# a la vez (ver incidentes.py). Va en el catálogo para que la UI la muestre.
REGLAS_DETERMINISTAS.append(
    {
        "id": "INF-REPORTES-MULTIPLES",
        "nombre": "Incidente masivo detectado por agrupación",
        "prioridad_minima": "critica",
        "categoria_forzada": None,
        "patrones": [],
        "motivo": (
            "Varios usuarios distintos reportan un problema parecido en pocos minutos. "
            "Se agrupan en un incidente y todos pasan a prioridad CRÍTICA."
        ),
    }
)


def _coincide_regla(texto_norm: str, regla: Dict[str, Any]) -> bool:
    """Evalúa si el texto normalizado cumple los patrones de una regla."""
    if "requiere_ambos" in regla:
        grupos: List[List[str]] = regla["requiere_ambos"]
        return all(
            any(re.search(patron, texto_norm) for patron in grupo)
            for grupo in grupos
        )

    patrones: List[str] = regla.get("patrones", [])
    return any(re.search(patron, texto_norm) for patron in patrones)


def evaluar_reglas(
    descripcion: str,
    prioridad_ia: str = "baja",
    categoria_ia: str = "equipos",
) -> Dict[str, Any]:
    """
    Evalúa todas las reglas deterministas sobre la descripción del usuario.
    Si coinciden varias, selecciona la que exige mayor prioridad.

    Retorna un diccionario con:
      - prioridad_final: str
      - categoria_final: str
      - regla_activada: dict | None (con id, nombre, prioridad_minima, motivo, modifico_prioridad)
      - reglas_coincidentes: list[str]
    """
    prioridad_ia_limpia = prioridad_ia.lower().strip()
    if prioridad_ia_limpia not in ORDEN_PRIORIDAD:
        prioridad_ia_limpia = "media"

    categoria_ia_limpia = categoria_ia.lower().strip()
    if categoria_ia_limpia not in CATEGORIAS_VALIDAS:
        categoria_ia_limpia = "equipos"

    texto_norm = normalizar_texto(descripcion)
    coincidentes: List[Dict[str, Any]] = []

    for regla in REGLAS_DETERMINISTAS:
        if _coincide_regla(texto_norm, regla):
            coincidentes.append(regla)

    if not coincidentes:
        return {
            "prioridad_final": prioridad_ia_limpia,
            "categoria_final": categoria_ia_limpia,
            "regla_activada": None,
            "reglas_coincidentes": [],
        }

    # Ordenar por severidad descendente respetando el orden de declaración en empates
    mejor_regla = max(
        coincidentes,
        key=lambda r: ORDEN_PRIORIDAD[r["prioridad_minima"]],
    )

    nivel_ia = ORDEN_PRIORIDAD[prioridad_ia_limpia]
    nivel_regla = ORDEN_PRIORIDAD[mejor_regla["prioridad_minima"]]

    prioridad_final = (
        mejor_regla["prioridad_minima"] if nivel_regla > nivel_ia else prioridad_ia_limpia
    )
    modifico_prioridad = nivel_regla > nivel_ia

    categoria_final = (
        mejor_regla["categoria_forzada"]
        if mejor_regla.get("categoria_forzada")
        else categoria_ia_limpia
    )

    return {
        "prioridad_final": prioridad_final,
        "categoria_final": categoria_final,
        "regla_activada": {
            "id": mejor_regla["id"],
            "nombre": mejor_regla["nombre"],
            "prioridad_minima": mejor_regla["prioridad_minima"],
            "motivo": mejor_regla["motivo"],
            "modifico_prioridad": modifico_prioridad,
            "prioridad_ia_original": prioridad_ia_limpia,
        },
        "reglas_coincidentes": [r["id"] for r in coincidentes],
    }


def listar_catalogo_reglas() -> List[Dict[str, str]]:
    """Devuelve un resumen público de las reglas activas para mostrar en la UI."""
    return [
        {
            "id": r["id"],
            "nombre": r["nombre"],
            "prioridad_minima": r["prioridad_minima"],
            "categoria_forzada": r.get("categoria_forzada") or "según contexto",
            "motivo": r["motivo"],
        }
        for r in REGLAS_DETERMINISTAS
    ]
