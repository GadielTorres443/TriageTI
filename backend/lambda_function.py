"""
Handler principal de AWS Lambda para TriageTI.

Orquesta:
1. Clasificación y diagnóstico con Amazon Bedrock (`bedrock_client.py`).
2. Evaluación y elevación de prioridad con el Motor de Reglas Deterministas (`rules_engine.py`).
3. Persistencia y gestión de cola en Amazon DynamoDB (con modo local JSON para desarrollo).
4. Notificación por correo electrónico con Amazon SNS cuando un ticket resulta CRÍTICO.
5. Registro estructurado de auditoría en Amazon CloudWatch Logs.

Compatible tanto con Amazon API Gateway REST API (v1) como HTTP API (v2).
"""

import binascii
import html
import hmac
import json
import logging
import os
import re
import secrets
import threading
import time
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from bedrock_client import analizar_ticket_con_ia, generar_diagnostico_respaldo
from guardrails import proteger_texto
from incidentes import ID_REGLA as ID_REGLA_INCIDENTE
from incidentes import detectar_incidente, regla_incidente
from rules_engine import ORDEN_PRIORIDAD, evaluar_reglas, listar_catalogo_reglas
import nivel_pro

logger = logging.getLogger("TriageTI")
logger.setLevel(logging.INFO)

ESTADOS_VALIDOS = {"abierto", "en curso", "resuelto"}

AWS_REGION = os.environ.get("AWS_REGION", os.environ.get("AWS_DEFAULT_REGION", "us-east-1")).strip()
TICKETS_TABLE = os.environ.get("TICKETS_TABLE", "TriageTI-Tickets").strip()
SNS_TOPIC_ARN = os.environ.get("SNS_TOPIC_ARN", "").strip()
SES_FROM_EMAIL = os.environ.get("SES_FROM_EMAIL", "").strip()
PORTAL_URL = os.environ.get("PORTAL_URL", "https://triageti-amwk85.amplify.app").strip()
_REGEX_CORREO = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")
LOCAL_DB_PATH = Path(
    os.environ.get(
        "LOCAL_DB_PATH",
        str(Path(__file__).resolve().parent / ".local_tickets.json"),
    )
)


# Límites anti-abuso (configurables por variable de entorno)
MAX_ALERTAS_SNS_DIA = int(os.environ.get("MAX_ALERTAS_SNS_DIA", "50"))
LIMITE_LISTADO_DEFECTO = 200
LIMITE_LISTADO_MAX = 500
PREFIJO_INTERNO = "__"  # ids reservados (contadores), nunca se listan como tickets

# Un solo proceso (servidor local con hilos): este candado evita que dos peticiones
# lean y escriban el JSON a la vez y se pisen (antes se perdían tickets o se rompía el fichero).
_CANDADO_DB_LOCAL = threading.Lock()


class DecimalEncoder(json.JSONEncoder):
    """Convierte objetos Decimal de DynamoDB a int/float al serializar a JSON."""

    def default(self, obj: Any) -> Any:
        if isinstance(obj, Decimal):
            return int(obj) if obj % 1 == 0 else float(obj)
        return super().default(obj)


def _usar_almacenamiento_local() -> bool:
    return os.environ.get("USE_LOCAL_STORAGE", "").lower() in ("1", "true", "yes")


def _ahora_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _comparar_secreto(recibido: Any, esperado: str) -> bool:
    """compare_digest con bytes: con str no ASCII lanzaría TypeError (HTTP 500)."""
    if not isinstance(recibido, str) or not esperado:
        return False
    return hmac.compare_digest(recibido.encode("utf-8"), esperado.encode("utf-8"))


def _sin_clave(ticket: Any) -> Any:
    """Copia del ticket sin clave_autoservicio: solo la recibe quien crea el ticket, ni siquiera el panel
    admin (si ADMIN_TOKEN faltara, la cola filtraría las claves de todos)."""
    if isinstance(ticket, dict):
        return {k: v for k, v in ticket.items() if k not in _CAMPOS_INTERNOS}
    return ticket


_CAMPOS_INTERNOS = {"clave_autoservicio", "embedding"}


def _admin_protegido() -> bool:
    return bool(os.environ.get("ADMIN_TOKEN", "").strip())


def _es_admin_autorizado(event: Dict[str, Any], payload: Optional[Dict[str, Any]] = None) -> bool:
    token_esperado = os.environ.get("ADMIN_TOKEN", "").strip()
    if not token_esperado:
        return True
    recibido = ""
    headers = event.get("headers") or {}
    if isinstance(headers, dict):
        for clave, valor in headers.items():
            if not isinstance(clave, str) or not isinstance(valor, str):
                continue
            k = clave.lower()
            if k == "x-admin-token":
                recibido = valor.strip()
                break
            if k == "authorization" and valor.lower().startswith("bearer "):
                recibido = valor[7:].strip()
    if not recibido:
        params = event.get("queryStringParameters") or {}
        if isinstance(params, dict) and isinstance(params.get("admin_token"), str):
            recibido = params["admin_token"].strip()
    if not recibido and isinstance(payload, dict) and isinstance(payload.get("admin_token"), str):
        recibido = payload["admin_token"].strip()
    if not recibido:
        return False
    return _comparar_secreto(recibido, token_esperado)


def _respuesta_no_autorizado() -> Dict[str, Any]:
    return _respuesta_http(
        401,
        {"error": "Acceso restringido. Ingresa la clave de administrador válida."},
    )


def _respuesta_http(status_code: int, body: Any) -> Dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json; charset=utf-8",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
            "Cache-Control": "no-store",
            "Access-Control-Allow-Origin": os.environ.get("CORS_ALLOW_ORIGIN", "*"),
            "Access-Control-Allow-Headers": "Content-Type,Authorization,X-Requested-With,X-Admin-Token",
            "Access-Control-Allow-Methods": "GET,POST,PATCH,PUT,OPTIONS",
        },
        "body": json.dumps(body, ensure_ascii=False, cls=DecimalEncoder),
    }


# ---------------------------------------------------------------------------
# Capa de persistencia (Amazon DynamoDB o archivo JSON local para pruebas)
# ---------------------------------------------------------------------------
def _leer_db_local() -> List[Dict[str, Any]]:
    if not LOCAL_DB_PATH.exists():
        return []
    try:
        datos = json.loads(LOCAL_DB_PATH.read_text(encoding="utf-8"))
        if not isinstance(datos, list):
            raise ValueError("el fichero no contiene una lista")
        return datos
    except Exception as exc:
        # Antes se devolvía [] y el siguiente guardado borraba TODOS los tickets.
        # Ahora se aparta el fichero dañado para poder recuperarlo a mano.
        respaldo = LOCAL_DB_PATH.with_name(f"{LOCAL_DB_PATH.name}.corrupto-{time.time_ns()}")
        try:
            LOCAL_DB_PATH.replace(respaldo)
        except OSError:
            pass
        logger.error("Base local dañada (%s); copia apartada en %s", exc, respaldo)
        return []


def _escribir_db_local(tickets: List[Dict[str, Any]]) -> None:
    # Escritura atómica: se escribe un temporal y se renombra (nunca queda medio fichero).
    temporal = LOCAL_DB_PATH.with_name(f"{LOCAL_DB_PATH.name}.tmp")
    temporal.write_text(
        json.dumps(tickets, ensure_ascii=False, indent=2, cls=DecimalEncoder),
        encoding="utf-8",
    )
    os.replace(temporal, LOCAL_DB_PATH)


def _obtener_tabla_dynamodb(dynamodb_resource: Optional[Any] = None) -> Any:
    if dynamodb_resource is None:
        import boto3

        dynamodb_resource = boto3.resource("dynamodb", region_name=AWS_REGION)
    return dynamodb_resource.Table(TICKETS_TABLE)


def guardar_ticket(ticket: Dict[str, Any], dynamodb_resource: Optional[Any] = None) -> None:
    if _usar_almacenamiento_local():
        with _CANDADO_DB_LOCAL:
            tickets = _leer_db_local()
            tickets.append(ticket)
            _escribir_db_local(tickets)
        return

    tabla = _obtener_tabla_dynamodb(dynamodb_resource)
    tabla.put_item(Item=ticket)


def obtener_ticket_por_id(
    ticket_id: str,
    dynamodb_resource: Optional[Any] = None,
) -> Optional[Dict[str, Any]]:
    if ticket_id.startswith(PREFIJO_INTERNO):
        return None
    if _usar_almacenamiento_local():
        with _CANDADO_DB_LOCAL:
            tickets = _leer_db_local()
        for t in tickets:
            if t.get("id") == ticket_id:
                return t
        return None

    tabla = _obtener_tabla_dynamodb(dynamodb_resource)
    res = tabla.get_item(Key={"id": ticket_id})
    return res.get("Item")


def listar_tickets(
    estado_filtro: Optional[str] = None,
    dynamodb_resource: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    if _usar_almacenamiento_local():
        with _CANDADO_DB_LOCAL:
            items = _leer_db_local()
    else:
        tabla = _obtener_tabla_dynamodb(dynamodb_resource)
        respuesta = tabla.scan()
        items = respuesta.get("Items", [])
        while "LastEvaluatedKey" in respuesta:
            respuesta = tabla.scan(ExclusiveStartKey=respuesta["LastEvaluatedKey"])
            items.extend(respuesta.get("Items", []))

    items = [t for t in items if not str(t.get("id", "")).startswith(PREFIJO_INTERNO)]
    if estado_filtro and estado_filtro in ESTADOS_VALIDOS:
        items = [t for t in items if t.get("estado") == estado_filtro]

    # Orden de cola: 1) abiertos/en curso antes que resueltos si empatan, o prioridad estricta:
    # Crítica (4) -> Alta (3) -> Media (2) -> Baja (1), y más recientes primero
    def clave_orden(t: Dict[str, Any]) -> Tuple[int, int, str]:
        prioridad_num = int(ORDEN_PRIORIDAD.get(str(t.get("prioridad", "baja")), 1))
        no_resuelto = 0 if t.get("estado") == "resuelto" else 1
        creado = str(t.get("creado_en", ""))
        return (no_resuelto, prioridad_num, creado)

    items.sort(key=clave_orden, reverse=True)
    return items


def actualizar_ticket(
    ticket_id: str,
    nuevo_estado: Optional[str] = None,
    notas_tecnico: Optional[str] = None,
    resuelto_por_usuario: Optional[bool] = None,
    dynamodb_resource: Optional[Any] = None,
    campos_extra: Optional[Dict[str, Any]] = None,
    solo_si_activo: bool = False,
    solo_si_autoservicio: bool = False,
    exigir_estado: Optional[str] = None,
    exigir_sin_atributo: Optional[str] = None,
    quitar_campos: Optional[List[str]] = None,
) -> Optional[Dict[str, Any]]:
    """Devuelve None si el ticket no existe o si no cumple la condición pedida.

    solo_si_activo: solo actualiza si el ticket no está resuelto (atómico).
    solo_si_autoservicio: además exige que no sea crítico ni de un incidente masivo.
    exigir_estado: solo si el estado actual es ese (p. ej. "abierto").
    exigir_sin_atributo: solo si el ticket aún no tiene ese campo (p. ej. "valoracion").
    """
    ahora = _ahora_iso()
    extra = dict(campos_extra or {})
    solo_si_activo = solo_si_activo or solo_si_autoservicio

    def _cumple(t: Dict[str, Any]) -> bool:
        if solo_si_activo and t.get("estado") == "resuelto":
            return False
        if solo_si_autoservicio and (
            t.get("prioridad") == "critica" or isinstance(t.get("incidente_masivo"), dict)
        ):
            return False
        if exigir_estado is not None and t.get("estado") != exigir_estado:
            return False
        if exigir_sin_atributo and t.get(exigir_sin_atributo) is not None:
            return False
        return True

    if ticket_id.startswith(PREFIJO_INTERNO):
        return None
    if _usar_almacenamiento_local():
        with _CANDADO_DB_LOCAL:
            tickets = _leer_db_local()
            for t in tickets:
                if t.get("id") == ticket_id:
                    if not _cumple(t):
                        return None
                    if nuevo_estado is not None:
                        t["estado"] = nuevo_estado
                    if notas_tecnico is not None:
                        t["notas_tecnico"] = notas_tecnico
                    if resuelto_por_usuario is not None:
                        t["resuelto_por_usuario"] = resuelto_por_usuario
                    t.update(extra)
                    for campo in quitar_campos or []:
                        t.pop(campo, None)
                    t["actualizado_en"] = ahora
                    _escribir_db_local(tickets)
                    return t
        return None

    tabla = _obtener_tabla_dynamodb(dynamodb_resource)
    from botocore.exceptions import ClientError

    partes = ["actualizado_en = :u"]
    nombres: Dict[str, str] = {}
    valores: Dict[str, Any] = {":u": ahora}

    if nuevo_estado is not None:
        partes.append("#est = :e")
        nombres["#est"] = "estado"
        valores[":e"] = nuevo_estado
    if notas_tecnico is not None:
        partes.append("notas_tecnico = :n")
        valores[":n"] = notas_tecnico
    if resuelto_por_usuario is not None:
        partes.append("resuelto_por_usuario = :rpu")
        valores[":rpu"] = resuelto_por_usuario
    for i, (campo, valor) in enumerate(extra.items()):
        nombres[f"#x{i}"] = campo
        valores[f":x{i}"] = valor
        partes.append(f"#x{i} = :x{i}")

    expresion = "SET " + ", ".join(partes)
    if quitar_campos:
        for i, campo in enumerate(quitar_campos):
            nombres[f"#q{i}"] = campo
        expresion += " REMOVE " + ", ".join(f"#q{i}" for i in range(len(quitar_campos)))

    condicion = "attribute_exists(id)"
    if solo_si_activo:
        nombres["#estc"] = "estado"
        valores[":resc"] = "resuelto"
        condicion += " AND #estc <> :resc"
    if solo_si_autoservicio:
        valores[":critc"] = "critica"
        condicion += " AND prioridad <> :critc AND attribute_not_exists(incidente_masivo)"
    if exigir_estado is not None:
        nombres["#este"] = "estado"
        valores[":este"] = exigir_estado
        condicion += " AND #este = :este"
    if exigir_sin_atributo:
        nombres["#sina"] = exigir_sin_atributo
        condicion += " AND attribute_not_exists(#sina)"

    kwargs: Dict[str, Any] = {
        "Key": {"id": ticket_id},
        "UpdateExpression": expresion,
        "ConditionExpression": condicion,
        "ExpressionAttributeValues": valores,
        "ReturnValues": "ALL_NEW",
    }
    if nombres:
        kwargs["ExpressionAttributeNames"] = nombres

    try:
        res = tabla.update_item(**kwargs)
        return res.get("Attributes")
    except ClientError as err:
        if err.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
            return None
        raise


def resolver_incidente_masivo(
    incidente_id: str,
    nota_resolucion: str = "",
    dynamodb_resource: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """Resuelve en bloque todos los tickets abiertos/en curso pertenecientes a un incidente masivo."""
    tickets = listar_tickets(dynamodb_resource=dynamodb_resource)
    afectados = [
        t
        for t in tickets
        if isinstance(t.get("incidente_masivo"), dict)
        and t["incidente_masivo"].get("id") == incidente_id
        and t.get("estado") != "resuelto"
    ]
    resueltos: List[Dict[str, Any]] = []
    nota = nota_resolucion.strip() or f"Resuelto en bloque al cerrar incidente masivo {incidente_id}."
    for t in afectados:
        # Se AÑADE la nota de cierre: las notas que el técnico ya tenía en cada ticket se conservan.
        previa = str(t.get("notas_tecnico") or "").strip()
        nota_final = f"{previa}\n\n{nota}" if previa else nota
        if len(nota_final) > 2000:  # mismo límite que el PATCH; se conserva lo más reciente
            nota_final = "…" + nota_final[-1999:]
        actualizado = actualizar_ticket(
            t["id"],
            nuevo_estado="resuelto",
            notas_tecnico=nota_final,
            dynamodb_resource=dynamodb_resource,
            solo_si_activo=True,  # si otro técnico lo cerró a la vez, no se repite ni el cierre ni el correo
        )
        if actualizado:
            resueltos.append(actualizado)
            nivel_pro.metricas_resolucion(actualizado, "incidente-masivo")
            if actualizado.get("correo_solicitante"):
                enviar_correo_usuario_ses(actualizado, evento="actualizado")
    return resueltos


def actualizar_estado_ticket(
    ticket_id: str,
    nuevo_estado: str,
    dynamodb_resource: Optional[Any] = None,
) -> Optional[Dict[str, Any]]:
    return actualizar_ticket(
        ticket_id,
        nuevo_estado=nuevo_estado,
        dynamodb_resource=dynamodb_resource,
    )


def unir_a_incidente(
    otro: Dict[str, Any],
    incidente: Dict[str, Any],
    dynamodb_resource: Optional[Any] = None,
) -> None:
    """
    Marca un ticket anterior como parte del incidente. Si no era CRÍTICO, lo sube y deja
    la regla y la explicación del incidente (la consola explica por qué subió).
    """
    ticket_id = otro["id"]
    datos = {k: v for k, v in incidente.items() if k != "nuevo"}
    ahora = _ahora_iso()
    regla = regla_incidente(incidente, str(otro.get("prioridad", "media")))
    if _usar_almacenamiento_local():
        with _CANDADO_DB_LOCAL:
            tickets = _leer_db_local()
            for t in tickets:
                if t.get("id") == ticket_id:
                    t["incidente_masivo"] = datos
                    t["actualizado_en"] = ahora
                    if t.get("prioridad") != "critica":
                        t["prioridad"] = "critica"
                        t["orden_prioridad"] = ORDEN_PRIORIDAD["critica"]
                        t["regla_activada"] = regla
                        t["explicacion_prioridad"] = regla["motivo"]
            _escribir_db_local(tickets)
        return

    tabla = _obtener_tabla_dynamodb(dynamodb_resource)
    try:
        try:
            tabla.update_item(
                Key={"id": ticket_id},
                UpdateExpression=(
                    "SET incidente_masivo = :i, prioridad = :p, orden_prioridad = :o, actualizado_en = :u, "
                    "regla_activada = :r, explicacion_prioridad = :e"
                ),
                ConditionExpression="attribute_exists(id) AND prioridad <> :p",
                ExpressionAttributeValues={
                    ":i": datos,
                    ":p": "critica",
                    ":o": ORDEN_PRIORIDAD["critica"],
                    ":u": ahora,
                    ":r": regla,
                    ":e": regla["motivo"],
                },
            )
        except Exception as err:
            if getattr(err, "response", {}).get("Error", {}).get("Code") != "ConditionalCheckFailedException":
                raise
            # Ya era crítico (por otra regla): solo se anota el incidente, sin tocar su regla.
            tabla.update_item(
                Key={"id": ticket_id},
                UpdateExpression="SET incidente_masivo = :i, actualizado_en = :u",
                ConditionExpression="attribute_exists(id)",
                ExpressionAttributeValues={":i": datos, ":u": ahora},
            )
    except Exception as err:  # el ticket pudo borrarse; no debe tumbar el alta del nuevo
        logger.warning("No se pudo unir %s al incidente %s: %s", ticket_id, incidente.get("id"), err)


def _reclamar_aviso_incidente(incidente_id: str, dynamodb_resource: Optional[Any] = None) -> bool:
    """
    Un incidente avisa UNA sola vez aunque dos reportes lleguen a la vez: el primero que
    crea el ítem interno __inc-<id> en DynamoDB (escritura condicional) se queda el aviso.
    """
    if _usar_almacenamiento_local():
        return True
    tabla = _obtener_tabla_dynamodb(dynamodb_resource)
    try:
        tabla.put_item(
            Item={"id": f"{PREFIJO_INTERNO}inc-{incidente_id}", "creado_en": _ahora_iso()},
            ConditionExpression="attribute_not_exists(id)",
        )
        return True
    except Exception as err:
        if getattr(err, "response", {}).get("Error", {}).get("Code") == "ConditionalCheckFailedException":
            return False
        logger.warning("No se pudo reservar el aviso del incidente %s: %s", incidente_id, err)
        return True  # ante la duda, mejor un correo de más que ninguno


# ---------------------------------------------------------------------------
# Notificaciones por correo (Amazon SNS)
# ---------------------------------------------------------------------------
def _reservar_cupo_alerta(dynamodb_resource: Optional[Any] = None) -> bool:
    """
    Cuenta las alertas SNS del día en un ítem interno de DynamoDB (suma atómica).
    Devuelve False si ya se llegó a MAX_ALERTAS_SNS_DIA: así nadie puede llenar
    el correo de guardia (ni la factura) mandando tickets "críticos" en bucle.
    """
    if MAX_ALERTAS_SNS_DIA <= 0:
        return False
    hoy = datetime.now(timezone.utc).strftime("%Y%m%d")
    tabla = _obtener_tabla_dynamodb(dynamodb_resource)
    try:
        tabla.update_item(
            Key={"id": f"{PREFIJO_INTERNO}alertas-{hoy}"},
            UpdateExpression="ADD enviadas :uno",
            ConditionExpression="attribute_not_exists(enviadas) OR enviadas < :tope",
            ExpressionAttributeValues={":uno": 1, ":tope": MAX_ALERTAS_SNS_DIA},
        )
        return True
    except Exception as err:  # botocore ClientError, sin importar botocore aquí
        codigo = getattr(err, "response", {}).get("Error", {}).get("Code")
        if codigo == "ConditionalCheckFailedException":
            return False
        raise


def _limpiar_asunto(texto: str) -> str:
    """SNS rechaza asuntos con saltos de línea/caracteres de control o de 100+ caracteres."""
    limpio = re.sub(r"[\x00-\x1f\x7f]+", " ", texto)
    limpio = re.sub(r"\s{2,}", " ", limpio).strip()
    return limpio[:99]


def enviar_alerta_critica_sns(
    ticket: Dict[str, Any],
    sns_client: Optional[Any] = None,
    dynamodb_resource: Optional[Any] = None,
) -> Tuple[bool, str]:
    """
    Publica un aviso inmediato en Amazon SNS para el técnico de guardia
    cuando el ticket tiene prioridad CRÍTICA.
    """
    topic_arn = os.environ.get("SNS_TOPIC_ARN", SNS_TOPIC_ARN).strip()
    if not topic_arn or _usar_almacenamiento_local():
        motivo = "simulado-local" if _usar_almacenamiento_local() else "sns-no-configurado"
        logger.info("Alerta SNS omitida (%s) para ticket crítico %s", motivo, ticket["id"])
        return (False, motivo)

    try:
        if not _reservar_cupo_alerta(dynamodb_resource):
            logger.warning("Tope diario de alertas SNS alcanzado; ticket %s sin correo", ticket["id"])
            return (False, "tope-diario-alcanzado")

        if sns_client is None:
            import boto3

            sns_client = boto3.client("sns", region_name=AWS_REGION)

        regla = ticket.get("regla_activada")
        linea_regla = (
            f"Regla Determinista Actuada: [{regla['id']}] {regla['nombre']}\nMotivo Regla: {regla['motivo']}"
            if regla
            else "Origen Prioridad: Evaluación directa de Amazon Bedrock"
        )

        asunto = _limpiar_asunto(
            f"[CRÍTICO] TriageTI #{ticket['id']} - {ticket['categoria'].upper()}: {ticket['titulo_resumen']}"
        )

        avisos_extra = []
        incidente = ticket.get("incidente_masivo")
        if incidente:
            avisos_extra.append(
                f"INCIDENTE MASIVO {incidente['id']}: {incidente['usuarios']} usuarios, "
                f"tickets {', '.join(incidente['tickets'])}"
            )
        guard = ticket.get("guardrail") or {}
        if guard.get("datos_ocultos"):
            avisos_extra.append(f"Datos sensibles ocultados: {', '.join(guard['datos_ocultos'])}")
        if guard.get("ataque_prompt"):
            avisos_extra.append("Posible inyección de prompt: no se usó la IA en este ticket.")
        linea_avisos = ("\n".join(avisos_extra) + "\n\n") if avisos_extra else ""

        pasos_txt = "\n".join(f"  {i+1}. {p}" for i, p in enumerate(ticket.get("pasos_tecnico", [])))
        cmds_txt = "\n".join(
            f"  - {c['descripcion']}:\n    $ {c['comando']}"
            for c in ticket.get("comandos_sugeridos", [])
        )

        mensaje = (
            f"ALERTA DE INCIDENTE CRÍTICO — TriageTI\n"
            f"==================================================\n"
            f"ID Ticket:       {ticket['id']}\n"
            f"Fecha (UTC):     {ticket['creado_en']}\n"
            f"Solicitante:     {ticket['solicitante']}\n"
            f"Categoría:       {ticket['categoria'].upper()}\n"
            f"Prioridad Final: CRÍTICA (Prioridad IA inicial: {ticket['prioridad_ia'].upper()})\n"
            f"Tiempo Estimado: {ticket['tiempo_estimado']}\n\n"
            f"{linea_regla}\n\n"
            f"{linea_avisos}"
            f"DESCRIPCIÓN DEL USUARIO:\n"
            f"\"{ticket['descripcion']}\"\n\n"
            f"EXPLICACIÓN:\n"
            f"{ticket['explicacion_prioridad']}\n\n"
            f"PASOS SUGERIDOS PARA EL TÉCNICO DE GUARDIA:\n"
            f"{pasos_txt}\n\n"
            f"COMANDOS DE DIAGNÓSTICO / CONTENCIÓN:\n"
            f"{cmds_txt}\n"
            f"==================================================\n"
            f"Atiende y actualiza el estado del ticket en la consola web de TriageTI."
        )

        sns_client.publish(
            TopicArn=topic_arn,
            Subject=asunto,
            Message=mensaje,
        )
        logger.info("Alerta SNS enviada con éxito para ticket crítico %s", ticket["id"])
        return (True, "enviada")
    except Exception as exc:
        logger.error("Error enviando alerta SNS para ticket %s: %s", ticket["id"], str(exc))
        return (False, f"error: {str(exc)}")


# ---------------------------------------------------------------------------
# Correo de confirmación y seguimiento al usuario (Amazon SES)
# ---------------------------------------------------------------------------
def _normalizar_correo(valor: Any) -> str:
    if not isinstance(valor, str):
        return ""
    return re.sub(r"[\x00-\x1f\x7f\s]+", "", valor).lower()[:120]


def _es_correo_valido(correo: str) -> bool:
    return bool(correo) and len(correo) <= 120 and bool(_REGEX_CORREO.match(correo))


def _serializar_ticket_publico(encontrado: Dict[str, Any]) -> Dict[str, Any]:
    """Devuelve únicamente campos seguros para el usuario final (sin datos internos de TI)."""
    inc = encontrado.get("incidente_masivo")
    inc_publico = (
        {
            "id": inc.get("id"),
            "usuarios": inc.get("usuarios"),
            "tickets_count": len(inc.get("tickets") or []),
        }
        if isinstance(inc, dict)
        else None
    )
    return {
        "id": encontrado.get("id"),
        "titulo_resumen": encontrado.get("titulo_resumen"),
        "categoria": encontrado.get("categoria"),
        "prioridad": encontrado.get("prioridad"),
        "estado": encontrado.get("estado"),
        "tiempo_estimado": encontrado.get("tiempo_estimado"),
        "creado_en": encontrado.get("creado_en"),
        "actualizado_en": encontrado.get("actualizado_en"),
        "explicacion_prioridad": encontrado.get("explicacion_prioridad"),
        "mensaje_usuario": encontrado.get("mensaje_usuario"),
        "pasos_usuario": encontrado.get("pasos_usuario") or [],
        "resuelto_por_usuario": bool(encontrado.get("resuelto_por_usuario")),
        "valorado": isinstance(encontrado.get("valoracion"), dict),
        "incidente_masivo": inc_publico,
    }


def enviar_correo_usuario_ses(
    ticket: Dict[str, Any],
    evento: str = "creado",
    ses_client: Optional[Any] = None,
) -> Tuple[bool, str]:
    """
    Envía al usuario un correo vía Amazon SES con su folio, estado y pasos de autoservicio.
    Nunca interrumpe el alta ni la actualización si SES no está configurado o falla.
    """
    destino = _normalizar_correo(ticket.get("correo_solicitante"))
    if not _es_correo_valido(destino):
        return (False, "sin-correo")

    remitente = os.environ.get("SES_FROM_EMAIL", SES_FROM_EMAIL).strip()
    if not remitente or (_usar_almacenamiento_local() and ses_client is None):
        motivo = "simulado-local" if _usar_almacenamiento_local() else "ses-no-configurado"
        logger.info("Correo SES a usuario omitido (%s) para ticket %s", motivo, ticket["id"])
        return (False, motivo)

    portal = os.environ.get("PORTAL_URL", PORTAL_URL).strip() or "https://triageti-amwk85.amplify.app"
    estado_txt = str(ticket.get("estado", "abierto")).upper()
    prioridad_txt = str(ticket.get("prioridad", "media")).upper()
    categoria_txt = str(ticket.get("categoria", "equipos")).upper()
    folio = str(ticket.get("id", ""))
    resumen = re.sub(r"[\r\n\t]+", " ", str(ticket.get("titulo_resumen", ""))).strip()

    if evento == "actualizado":
        asunto = f"[TriageTI] Actualización de tu ticket {folio}: {estado_txt}"[:100]
        intro = f"El estado de tu solicitud de soporte TI cambió a {estado_txt}."
    else:
        asunto = f"[TriageTI] Recibimos tu solicitud — Folio {folio}"[:100]
        intro = "Hemos registrado tu solicitud en Soporte TI y ya está asignada en nuestra cola."

    # Encuesta de satisfacción: solo al resolverse, si el ticket tiene clave y aún no se valoró.
    # El enlace lleva la clave en el fragmento (#): el navegador no lo envía a ningún servidor,
    # y la página pide confirmar con un clic (los antivirus de correo abren los enlaces solos).
    encuesta = (
        evento == "actualizado"
        and str(ticket.get("estado")) == "resuelto"
        and bool(ticket.get("clave_autoservicio"))
        and not ticket.get("valoracion")
    )
    base_encuesta = (
        f"{portal.rstrip('/')}/#valorar={folio}&clave={ticket.get('clave_autoservicio', '')}"
        if encuesta
        else ""
    )

    pasos = ticket.get("pasos_usuario") or []
    pasos_texto = "\n".join(f"  {i + 1}. {p}" for i, p in enumerate(pasos))
    pasos_html = "".join(f"<li style='margin-bottom:6px'>{html.escape(str(p))}</li>" for p in pasos)

    cuerpo_texto = (
        f"Hola {ticket.get('solicitante', 'Usuario')},\n\n"
        f"{intro}\n\n"
        f"Folio:           {folio}\n"
        f"Asunto:          {resumen}\n"
        f"Estado actual:   {estado_txt}\n"
        f"Categoría:       {categoria_txt}\n"
        f"Prioridad:       {prioridad_txt}\n"
        f"Tiempo estimado: {ticket.get('tiempo_estimado', 'Por confirmar')}\n\n"
        f"Pasos que puedes probar mientras te atendemos:\n{pasos_texto}\n\n"
        f"Puedes consultar el avance en cualquier momento ingresando tu correo en:\n{portal}\n"
        + (
            f"\n¿Te ayudamos? Valora la atención (1 clic):\n"
            f"  Sí: {base_encuesta}&v=si\n  No: {base_encuesta}&v=no\n"
            if encuesta
            else ""
        )
    )

    cuerpo_html = (
        "<div style='font-family:Segoe UI,Arial,sans-serif;max-width:560px;margin:0 auto;color:#0f172a'>"
        "<div style='background:#4f46e5;color:#fff;padding:18px 24px;border-radius:10px 10px 0 0'>"
        f"<h2 style='margin:0;font-size:18px'>TriageTI — Folio {html.escape(folio)}</h2>"
        "</div>"
        "<div style='border:1px solid #e2e8f0;border-top:none;padding:22px 24px;border-radius:0 0 10px 10px'>"
        f"<p style='margin-top:0'>Hola <strong>{html.escape(str(ticket.get('solicitante', 'Usuario')))}</strong>,</p>"
        f"<p>{html.escape(intro)}</p>"
        "<table style='width:100%;border-collapse:collapse;margin:16px 0;font-size:14px'>"
        f"<tr><td style='padding:6px 0;color:#475569'>Folio</td><td style='padding:6px 0;font-weight:700'>{html.escape(folio)}</td></tr>"
        f"<tr><td style='padding:6px 0;color:#475569'>Resumen</td><td style='padding:6px 0'>{html.escape(resumen)}</td></tr>"
        f"<tr><td style='padding:6px 0;color:#475569'>Estado</td><td style='padding:6px 0;font-weight:700;color:#4f46e5'>{html.escape(estado_txt)}</td></tr>"
        f"<tr><td style='padding:6px 0;color:#475569'>Categoría / Prioridad</td><td style='padding:6px 0'>{html.escape(categoria_txt)} · {html.escape(prioridad_txt)}</td></tr>"
        f"<tr><td style='padding:6px 0;color:#475569'>Tiempo estimado</td><td style='padding:6px 0'>{html.escape(str(ticket.get('tiempo_estimado', '')))}</td></tr>"
        "</table>"
        + (
            f"<h3 style='font-size:14px;margin:16px 0 8px'>Pasos que puedes probar ahora:</h3><ol style='padding-left:20px;font-size:14px'>{pasos_html}</ol>"
            if pasos_html
            else ""
        )
        + (
            "<div style='margin:20px 0;padding:16px;border:1px solid #e2e8f0;border-radius:10px;text-align:center'>"
            "<p style='margin:0 0 12px;font-weight:700'>¿Te ayudamos a resolverlo?</p>"
            f"<a href='{html.escape(base_encuesta)}&amp;v=si' style='display:inline-block;margin:0 6px;padding:10px 18px;background:#16a34a;color:#fff;border-radius:8px;text-decoration:none;font-weight:700'>👍 Sí</a>"
            f"<a href='{html.escape(base_encuesta)}&amp;v=no' style='display:inline-block;margin:0 6px;padding:10px 18px;background:#dc2626;color:#fff;border-radius:8px;text-decoration:none;font-weight:700'>👎 No</a>"
            "</div>"
            if encuesta
            else ""
        )
        + f"<p style='margin-top:20px;font-size:13px;color:#475569'>Consulta el estatus con tu correo en <a href='{html.escape(portal)}'>{html.escape(portal)}</a>.</p>"
        "</div></div>"
    )

    try:
        if ses_client is None:
            import boto3

            ses_client = boto3.client("ses", region_name=AWS_REGION)

        ses_client.send_email(
            Source=remitente,
            Destination={"ToAddresses": [destino]},
            Message={
                "Subject": {"Data": asunto, "Charset": "UTF-8"},
                "Body": {
                    "Text": {"Data": cuerpo_texto, "Charset": "UTF-8"},
                    "Html": {"Data": cuerpo_html, "Charset": "UTF-8"},
                },
            },
        )
        logger.info("Correo SES (%s) enviado a usuario para ticket %s", evento, folio)
        return (True, "enviado")
    except Exception as exc:
        logger.warning("No se pudo enviar correo SES para ticket %s: %s", folio, str(exc))
        return (False, f"error: {str(exc)}")


# ---------------------------------------------------------------------------
# Lógica de negocio de los endpoints
# ---------------------------------------------------------------------------
def aplicar_regla_inyeccion(resultado_reglas: Dict[str, Any], prioridad_ia: str) -> Dict[str, Any]:
    """Sube a ALTA (si estaba por debajo) y marca la regla SEC-INYECCION-PROMPT."""
    resultado = dict(resultado_reglas)
    coincidentes = list(resultado.get("reglas_coincidentes", [])) + ["SEC-INYECCION-PROMPT"]
    resultado["reglas_coincidentes"] = coincidentes
    actual = resultado["prioridad_final"]
    previa = resultado.get("regla_activada")
    if previa and ORDEN_PRIORIDAD[previa["prioridad_minima"]] >= ORDEN_PRIORIDAD["alta"]:
        return resultado  # ya hay una regla igual o más fuerte (p. ej. ransomware)
    if ORDEN_PRIORIDAD[actual] < ORDEN_PRIORIDAD["alta"]:
        resultado["prioridad_final"] = "alta"
    resultado["categoria_final"] = "seguridad"
    resultado["regla_activada"] = {
        "id": "SEC-INYECCION-PROMPT",
        "nombre": "Intento de inyección de prompt",
        "prioridad_minima": "alta",
        "motivo": (
            "El reporte intentaba dar órdenes al asistente de IA. No se envió al modelo y se "
            "garantiza prioridad mínima ALTA para que Seguridad lo revise."
        ),
        "modifico_prioridad": ORDEN_PRIORIDAD[actual] < ORDEN_PRIORIDAD["alta"],
        "prioridad_ia_original": prioridad_ia,
    }
    return resultado


def procesar_nuevo_ticket(
    payload: Dict[str, Any],
    bedrock_client: Optional[Any] = None,
    dynamodb_resource: Optional[Any] = None,
    sns_client: Optional[Any] = None,
    ses_client: Optional[Any] = None,
) -> Tuple[int, Dict[str, Any]]:
    inicio_alta = time.perf_counter()
    descripcion_raw = payload.get("descripcion")
    if descripcion_raw is not None and not isinstance(descripcion_raw, str):
        return (400, {"error": "El campo 'descripcion' debe ser texto."})
    descripcion = (descripcion_raw or "").strip()
    solicitante_raw = payload.get("solicitante")
    if not isinstance(solicitante_raw, str):
        solicitante_raw = ""
    solicitante = re.sub(r"[\x00-\x1f\x7f]+", " ", solicitante_raw).strip()[:80]
    if not solicitante:
        solicitante = "Usuario Corporativo"

    correo_raw = payload.get("correo_solicitante")
    if correo_raw is not None and not isinstance(correo_raw, str):
        return (400, {"error": "El campo 'correo_solicitante' debe ser texto."})
    correo_solicitante = _normalizar_correo(correo_raw)
    if correo_solicitante and not _es_correo_valido(correo_solicitante):
        return (400, {"error": "Ingresa un correo electrónico válido."})

    if len(descripcion) < 8:
        return (
            400,
            {
                "error": "Por favor describe tu problema de TI con un poco más de detalle (mínimo 8 caracteres)."
            },
        )
    if len(descripcion) > 3000:
        return (
            400,
            {"error": "La descripción excede el límite permitido de 3000 caracteres."},
        )

    # 0. Amazon Bedrock Guardrails (o filtro local): oculta datos sensibles y detecta
    #    inyección de prompt. A partir de aquí solo se guarda y se envía "texto_seguro".
    proteccion = proteger_texto(descripcion, bedrock_client=bedrock_client)
    texto_seguro = proteccion["texto"]

    # 1. Análisis con IA (Amazon Bedrock). Si el texto parece un ataque al modelo,
    #    no se le pasa: se clasifica con el motor de respaldo y las reglas.
    if proteccion["ataque_prompt"]:
        resultado_ia = generar_diagnostico_respaldo(texto_seguro, motivo_fallback="guardrail-bloqueo")
        # El título no repite el texto del atacante (también iría en el asunto del correo)
        resultado_ia["titulo_resumen"] = "Posible intento de inyección de prompt"
    else:
        resultado_ia = analizar_ticket_con_ia(texto_seguro, bedrock_client=bedrock_client)

    # 2. Guardrails: Motor de reglas deterministas (tiene la última palabra en incidentes críticos).
    #    Evalúa el texto original en memoria: ocultar una contraseña no le quita información.
    resultado_reglas = evaluar_reglas(
        descripcion=descripcion,
        prioridad_ia=resultado_ia["prioridad_ia"],
        categoria_ia=resultado_ia["categoria"],
    )

    # Un intento de manipular al asistente es en sí un evento de seguridad: mínimo ALTA.
    if proteccion["ataque_prompt"]:
        resultado_reglas = aplicar_regla_inyeccion(resultado_reglas, resultado_ia["prioridad_ia"])

    prioridad_final = resultado_reglas["prioridad_final"]
    categoria_final = resultado_reglas["categoria_final"]
    regla_activada = resultado_reglas["regla_activada"]

    explicacion_final = resultado_ia["explicacion_prioridad"]
    if regla_activada and regla_activada["modifico_prioridad"]:
        explicacion_final = (
            f"{regla_activada['motivo']} "
            f"(Nota: el modelo sugirió '{resultado_ia['prioridad_ia']}', "
            f"pero la regla {regla_activada['id']} elevó la prioridad a '{prioridad_final.upper()}')."
        )

    ahora = _ahora_iso()
    ticket_id = f"TI-{uuid.uuid4().hex[:8].upper()}"
    # Clave que solo recibe quien crea el ticket: sin ella nadie puede cerrarlo por autoservicio.
    clave_autoservicio = secrets.token_urlsafe(18)

    ticket: Dict[str, Any] = {
        "id": ticket_id,
        "creado_en": ahora,
        "actualizado_en": ahora,
        "solicitante": solicitante,
        "correo_solicitante": correo_solicitante,
        "clave_autoservicio": clave_autoservicio,
        "descripcion": texto_seguro,
        "titulo_resumen": resultado_ia["titulo_resumen"],
        "categoria": categoria_final,
        "prioridad": prioridad_final,
        "prioridad_ia": resultado_ia["prioridad_ia"],
        "orden_prioridad": ORDEN_PRIORIDAD[prioridad_final],
        "estado": "abierto",
        "explicacion_prioridad": explicacion_final,
        "mensaje_usuario": resultado_ia["mensaje_usuario"],
        "pasos_usuario": resultado_ia["pasos_usuario"],
        "pasos_tecnico": resultado_ia["pasos_tecnico"],
        "comandos_sugeridos": resultado_ia["comandos_sugeridos"],
        "tiempo_estimado": resultado_ia["tiempo_estimado"],
        "regla_activada": regla_activada,
        "reglas_coincidentes": resultado_reglas["reglas_coincidentes"],
        "fuente_ia": resultado_ia["fuente_ia"],
        "modelo_ia": resultado_ia["modelo_ia"],
        "alerta_sns_enviada": False,
        "estado_alerta_sns": "no-aplica",
        "correo_usuario_enviado": False,
        "estado_correo_usuario": "sin-correo",
        "guardrail": {
            "fuente": proteccion["fuente"],
            "datos_ocultos": proteccion["datos_ocultos"],
            "ataque_prompt": proteccion["ataque_prompt"],
        },
    }

    # 2b. Incidente masivo: varios usuarios con el mismo problema en pocos minutos
    incidente = None
    existentes: List[Dict[str, Any]] = []
    try:
        existentes = listar_tickets(dynamodb_resource=dynamodb_resource)
        incidente = detectar_incidente(ticket, existentes, texto_original=descripcion)
    except Exception as exc:  # la agrupación nunca debe impedir crear el ticket
        logger.warning("No se pudo evaluar la agrupación de incidentes: %s", exc)
    if incidente:
        ticket["incidente_masivo"] = {k: v for k, v in incidente.items() if k != "nuevo"}
        regla_actual = ticket["regla_activada"]
        if not regla_actual or ORDEN_PRIORIDAD[regla_actual["prioridad_minima"]] < ORDEN_PRIORIDAD["critica"]:
            ticket["regla_activada"] = regla_incidente(incidente, ticket["prioridad"])
            ticket["explicacion_prioridad"] = ticket["regla_activada"]["motivo"]
        ticket["reglas_coincidentes"] = list(ticket["reglas_coincidentes"]) + [ID_REGLA_INCIDENTE]
        ticket["prioridad"] = "critica"
        ticket["orden_prioridad"] = ORDEN_PRIORIDAD["critica"]
        prioridad_final = "critica"
        regla_activada = ticket["regla_activada"]

    # 3. Aviso por correo si es CRÍTICA (Amazon SNS). Un incidente masivo avisa una sola vez:
    #    cuando se forma; los tickets que se suman después no mandan más correos, salvo que
    #    tengan su propia regla crítica (p. ej. "sin internet y además ransomware").
    critico_solo_por_incidente = bool(incidente) and ticket["regla_activada"]["id"] == ID_REGLA_INCIDENTE
    if critico_solo_por_incidente and (
        not incidente["nuevo"] or not _reclamar_aviso_incidente(incidente["id"], dynamodb_resource)
    ):
        ticket["estado_alerta_sns"] = f"agrupado-en-{incidente['id']}"
    elif prioridad_final == "critica":
        enviada, detalle_sns = enviar_alerta_critica_sns(
            ticket, sns_client=sns_client, dynamodb_resource=dynamodb_resource
        )
        ticket["alerta_sns_enviada"] = enviada
        ticket["estado_alerta_sns"] = detalle_sns

    # 3c. Embedding del texto YA protegido por Guardrails (Bedrock Titan Text Embeddings V2):
    #     sirve para encontrar tickets parecidos ya resueltos («soluciones pasadas»).
    embedding = nivel_pro.calcular_embedding(
        nivel_pro.texto_para_similitud(ticket), bedrock_client=None, region=AWS_REGION
    )
    if embedding:
        ticket["embedding"] = embedding

    # 4. Guardar en cola (Amazon DynamoDB)
    guardar_ticket(ticket, dynamodb_resource=dynamodb_resource)

    # 4b. Correo de confirmación al usuario (Amazon SES), DESPUÉS de guardar:
    # así nunca llega un folio que no existe si el guardado falla.
    if correo_solicitante:
        enviado_usr, detalle_ses = enviar_correo_usuario_ses(
            ticket, evento="creado", ses_client=ses_client
        )
        ticket["correo_usuario_enviado"] = enviado_usr
        ticket["estado_correo_usuario"] = detalle_ses
        try:
            actualizar_ticket(
                ticket_id,
                dynamodb_resource=dynamodb_resource,
                campos_extra={
                    "correo_usuario_enviado": enviado_usr,
                    "estado_correo_usuario": detalle_ses,
                },
            )
        except Exception as exc:  # el ticket ya está guardado; solo falla la marca del correo
            logger.warning("No se pudo guardar el estado del correo de %s: %s", ticket_id, exc)
    if incidente:
        por_id = {t.get("id"): t for t in existentes}
        for otro_id in incidente["tickets"]:
            if otro_id != ticket_id and otro_id in por_id:
                unir_a_incidente(por_id[otro_id], incidente, dynamodb_resource=dynamodb_resource)

    # 5. Log estructurado para Amazon CloudWatch
    logger.info(
        json.dumps(
            {
                "evento": "TICKET_CREADO",
                "ticket_id": ticket_id,
                "categoria": categoria_final,
                "prioridad_ia": resultado_ia["prioridad_ia"],
                "prioridad_final": prioridad_final,
                "regla_activada": regla_activada["id"] if regla_activada else None,
                "modifico_prioridad": regla_activada["modifico_prioridad"] if regla_activada else False,
                "alerta_sns_enviada": ticket["alerta_sns_enviada"],
                "modelo_ia": resultado_ia["modelo_ia"],
                "guardrail_fuente": proteccion["fuente"],
                "datos_ocultos": proteccion["datos_ocultos"],
                "ataque_prompt": proteccion["ataque_prompt"],
                "incidente_masivo": incidente["id"] if incidente else None,
            },
            ensure_ascii=False,
        )
    )

    nivel_pro.metricas_alta(ticket, (time.perf_counter() - inicio_alta) * 1000)
    # El creador recibe su clave_autoservicio; el embedding no sale nunca de la API.
    return (201, {"ticket": {k: v for k, v in ticket.items() if k != "embedding"}})


def _extraer_metodo_y_ruta(event: Dict[str, Any]) -> Tuple[str, str]:
    """Soporta eventos de API Gateway REST API (v1) y HTTP API (v2)."""
    metodo = (
        event.get("httpMethod")
        or ((event.get("requestContext") or {}).get("http") or {}).get("method")
        or "GET"
    ).upper()

    ruta = event.get("path") or event.get("rawPath") or "/"
    # HTTP API con stage con nombre (ej. /prod/tickets): se quita SOLO el stage.
    # Antes se buscaba "/tickets" en cualquier parte y /loquesea/tickets funcionaba.
    stage = str((event.get("requestContext") or {}).get("stage") or "")
    if stage and stage != "$default" and (ruta == f"/{stage}" or ruta.startswith(f"/{stage}/")):
        ruta = ruta[len(stage) + 1 :] or "/"
    return (metodo, ruta.rstrip("/") or "/")


def _leer_cuerpo_objeto(event: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Devuelve el cuerpo como dict, o None si no es un objeto JSON (lista, número, null...)."""
    cuerpo_raw = event.get("body") or "{}"
    if event.get("isBase64Encoded") and isinstance(cuerpo_raw, str):
        import base64

        cuerpo_raw = base64.b64decode(cuerpo_raw).decode("utf-8")
    payload = json.loads(cuerpo_raw) if isinstance(cuerpo_raw, str) else cuerpo_raw
    return payload if isinstance(payload, dict) else None


def _respuesta_cuerpo_invalido() -> Dict[str, Any]:
    return _respuesta_http(400, {"error": "El cuerpo de la petición debe ser un objeto JSON."})


# ---------------------------------------------------------------------------
# Nivel pro: SLA vencido (EventBridge Scheduler), valoración y resumen ampliado
# ---------------------------------------------------------------------------
def revisar_sla(
    dynamodb_resource: Optional[Any] = None,
    sns_client: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    La invoca Amazon EventBridge Scheduler cada 5 minutos. Marca como escalados los tickets
    críticos/altos que siguen ABIERTOS fuera de SLA y manda UN aviso SNS con todos ellos.
    La marca es atómica (solo si sigue abierto y sin escalar): dos ejecuciones a la vez no
    duplican el aviso, y un ticket escalado no vuelve a avisar.
    """
    candidatos = nivel_pro.tickets_con_sla_vencido(listar_tickets(dynamodb_resource=dynamodb_resource))
    escalados: List[Dict[str, Any]] = []
    ahora = _ahora_iso()
    for t in candidatos:
        marcado = actualizar_ticket(
            t["id"],
            dynamodb_resource=dynamodb_resource,
            campos_extra={"sla_escalado": True, "sla_escalado_en": ahora},
            exigir_estado="abierto",
            exigir_sin_atributo="sla_escalado",
        )
        if marcado:
            escalados.append({**marcado, "_minutos_abierto": t["_minutos_abierto"]})

    aviso = "sin-vencidos"
    if escalados:
        asunto, cuerpo = nivel_pro.mensaje_sla(escalados, os.environ.get("PORTAL_URL", PORTAL_URL))
        topic_arn = os.environ.get("SNS_TOPIC_ARN", SNS_TOPIC_ARN).strip()
        if _usar_almacenamiento_local():
            aviso = "simulado-local"
        elif not topic_arn:
            aviso = "sns-no-configurado"
        else:
            try:
                if not _reservar_cupo_alerta(dynamodb_resource):
                    aviso = "tope-diario-alcanzado"
                else:
                    if sns_client is None:
                        import boto3

                        sns_client = boto3.client("sns", region_name=AWS_REGION)
                    sns_client.publish(TopicArn=topic_arn, Subject=_limpiar_asunto(asunto), Message=cuerpo)
                    aviso = "enviado"
            except Exception as exc:
                logger.warning("No se pudo enviar el aviso de SLA: %s", exc)
                aviso = "error"
        if aviso in ("sns-no-configurado", "tope-diario-alcanzado", "error"):
            # Nadie recibió el aviso: se quita la marca para reintentarlo en la próxima pasada.
            for t in escalados:
                try:
                    actualizar_ticket(
                        t["id"],
                        dynamodb_resource=dynamodb_resource,
                        quitar_campos=["sla_escalado", "sla_escalado_en"],
                    )
                except Exception as exc:
                    logger.warning("No se pudo deshacer la marca de SLA de %s: %s", t["id"], exc)
            escalados = []
        else:
            nivel_pro.emitir_metricas({"SlaVencidos": (len(escalados), "Count")})

    logger.info(
        json.dumps(
            {"evento": "REVISION_SLA", "escalados": [t["id"] for t in escalados], "aviso_sns": aviso}
        )
    )
    return {"escalados": [t["id"] for t in escalados], "aviso_sns": aviso}


def valorar_ticket(ticket_id: str, payload: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    """Encuesta de satisfacción: un voto por ticket, solo resuelto y solo con la clave del creador."""
    util = payload.get("util")
    if not isinstance(util, bool):
        return (400, {"error": "Indica si la atención te ayudó (util: true/false)."})
    comentario_raw = payload.get("comentario") or ""
    if not isinstance(comentario_raw, str):
        return (400, {"error": "El comentario debe ser texto."})
    comentario = re.sub(r"[\x00-\x1f\x7f]+", " ", comentario_raw).strip()[:500]

    encontrado = obtener_ticket_por_id(ticket_id)
    if not encontrado or not _comparar_secreto(
        payload.get("clave"), str(encontrado.get("clave_autoservicio") or "")
    ):
        return (404, {"error": f"No se encontró el ticket {ticket_id}."})
    if encontrado.get("estado") != "resuelto":
        return (409, {"error": "Podrás valorar la atención cuando tu solicitud esté resuelta."})

    valoracion = {"util": util, "comentario": comentario, "en": _ahora_iso()}
    actualizado = actualizar_ticket(
        ticket_id,
        campos_extra={"valoracion": valoracion},
        exigir_estado="resuelto",
        exigir_sin_atributo="valoracion",
    )
    if not actualizado:
        return (409, {"error": "Esta solicitud ya fue valorada. ¡Gracias!"})
    nivel_pro.emitir_metricas(
        {"ValoracionPositiva": (1 if util else 0, "Count"), "ValoracionNegativa": (0 if util else 1, "Count")}
    )
    logger.info(json.dumps({"evento": "TICKET_VALORADO", "ticket_id": ticket_id, "util": util}))
    return (200, {"ok": True, "ticket_id": ticket_id, "util": util})


def resumen_nivel_pro(tickets: List[Dict[str, Any]]) -> Dict[str, Any]:
    valorados = [t["valoracion"] for t in tickets if isinstance(t.get("valoracion"), dict)]
    positivas = sum(1 for v in valorados if v.get("util") is True)
    comentarios = sorted(
        (
            {"ticket_id": t["id"], "util": t["valoracion"].get("util"), "comentario": t["valoracion"].get("comentario"), "en": t["valoracion"].get("en")}
            for t in tickets
            if isinstance(t.get("valoracion"), dict) and t["valoracion"].get("comentario")
        ),
        key=lambda c: str(c.get("en") or ""),
        reverse=True,
    )[:5]
    return {
        "satisfaccion": {
            "valoraciones": len(valorados),
            "positivas": positivas,
            "negativas": len(valorados) - positivas,
            "porcentaje": round(positivas * 100 / len(valorados)) if valorados else None,
            "comentarios_recientes": comentarios,
        },
        "sla_escalados_activos": sum(
            1 for t in tickets if t.get("sla_escalado") and t.get("estado") != "resuelto"
        ),
    }


def _es_evento_programado(event: Dict[str, Any]) -> bool:
    """EventBridge Scheduler manda {"accion": "revisar_sla"}; API Gateway nunca manda ese campo arriba."""
    return (
        isinstance(event, dict)
        and event.get("accion") == "revisar_sla"
        and "requestContext" not in event
        and "httpMethod" not in event
        and "routeKey" not in event
    )


def lambda_handler(event: Dict[str, Any], context: Any = None) -> Dict[str, Any]:
    """Punto de entrada oficial para AWS Lambda."""
    if _es_evento_programado(event):
        return revisar_sla()

    metodo, ruta = _extraer_metodo_y_ruta(event)

    if metodo == "OPTIONS":
        return _respuesta_http(200, {"ok": True})

    try:
        if metodo == "GET" and ruta == "/health":
            return _respuesta_http(
                200,
                {
                    "status": "ok",
                    "servicio": "TriageTI API",
                    "region": AWS_REGION,
                    "modo_almacenamiento": "local" if _usar_almacenamiento_local() else "dynamodb",
                    "admin_protegido": _admin_protegido(),
                },
            )

        if metodo == "POST" and ruta == "/admin/verify":
            payload_verify = _leer_cuerpo_objeto(event)
            if not _admin_protegido():
                return _respuesta_http(
                    409,
                    {"error": "La consola admin no tiene clave: configura ADMIN_TOKEN en la Lambda."},
                )
            if not _es_admin_autorizado(event, payload_verify):
                return _respuesta_no_autorizado()
            return _respuesta_http(200, {"ok": True})

        if metodo == "GET" and ruta == "/rules":
            return _respuesta_http(200, {"reglas": listar_catalogo_reglas()})

        if metodo == "GET" and ruta == "/tickets":
            if not _es_admin_autorizado(event):
                return _respuesta_no_autorizado()
            params = event.get("queryStringParameters") or {}
            estado = (params.get("estado") or "").lower().strip() or None
            try:
                limite = int(params.get("limite") or LIMITE_LISTADO_DEFECTO)
            except ValueError:
                limite = LIMITE_LISTADO_DEFECTO
            limite = max(1, min(limite, LIMITE_LISTADO_MAX))
            tickets = listar_tickets(estado_filtro=estado)
            resumen = {
                "total": len(tickets),
                "criticos_activos": sum(
                    1
                    for t in tickets
                    if t.get("prioridad") == "critica" and t.get("estado") != "resuelto"
                ),
                "abiertos": sum(1 for t in tickets if t.get("estado") == "abierto"),
                "en_curso": sum(1 for t in tickets if t.get("estado") == "en curso"),
                "resueltos": sum(1 for t in tickets if t.get("estado") == "resuelto"),
                "mostrados": min(len(tickets), limite),
                **resumen_nivel_pro(tickets),
            }
            # Sin tope, con unos cientos de tickets largos la respuesta pasaba de los
            # 6 MB que admite Lambda y la cola dejaba de cargar.
            return _respuesta_http(200, {"tickets": [_sin_clave(t) for t in tickets[:limite]], "resumen": resumen})

        if metodo == "POST" and ruta == "/tickets":
            payload = _leer_cuerpo_objeto(event)
            if payload is None:
                return _respuesta_cuerpo_invalido()
            codigo, respuesta = procesar_nuevo_ticket(payload)
            return _respuesta_http(codigo, respuesta)

        # GET /tickets/por-correo?correo=usuario@empresa.com — Consulta pública por correo
        if metodo == "GET" and ruta == "/tickets/por-correo":
            params = event.get("queryStringParameters") or {}
            correo_buscado = _normalizar_correo(params.get("correo"))
            if not _es_correo_valido(correo_buscado):
                return _respuesta_http(
                    400,
                    {"error": "Ingresa un correo electrónico válido para consultar tus solicitudes."},
                )
            todos = listar_tickets()
            propios = [
                _serializar_ticket_publico(t)
                for t in todos
                if _normalizar_correo(t.get("correo_solicitante")) == correo_buscado
            ]
            propios.sort(key=lambda item: str(item.get("creado_en") or ""), reverse=True)
            return _respuesta_http(
                200,
                {"correo": correo_buscado, "tickets": propios[:50]},
            )

        # GET /tickets/{id}/estado — Consulta pública acotada para seguimiento del usuario
        coincidencia_estado = re.match(r"^/tickets/([A-Za-z0-9_-]+)/estado$", ruta)
        if metodo == "GET" and coincidencia_estado:
            ticket_id = coincidencia_estado.group(1)
            encontrado = obtener_ticket_por_id(ticket_id)
            if not encontrado:
                return _respuesta_http(404, {"error": f"No se encontró el ticket {ticket_id}."})
            return _respuesta_http(200, {"ticket": _serializar_ticket_publico(encontrado)})

        # GET /tickets/{id}/similares — Soluciones pasadas (solo Admin)
        coincidencia_sim = re.match(r"^/tickets/([A-Za-z0-9_-]+)/similares$", ruta)
        if metodo == "GET" and coincidencia_sim:
            if not _es_admin_autorizado(event):
                return _respuesta_no_autorizado()
            ticket_id = coincidencia_sim.group(1)
            todos = listar_tickets()
            propio = next((t for t in todos if t.get("id") == ticket_id), None)
            if not propio:
                return _respuesta_http(404, {"error": f"No se encontró el ticket {ticket_id}."})
            similares = nivel_pro.buscar_soluciones_similares(propio, todos)
            return _respuesta_http(
                200,
                {
                    "ticket_id": ticket_id,
                    "metodo": "bedrock-titan" if propio.get("embedding") else "palabras-clave",
                    "similares": similares,
                },
            )

        # POST /tickets/{id}/valoracion — Encuesta de satisfacción del usuario
        coincidencia_val = re.match(r"^/tickets/([A-Za-z0-9_-]+)/valoracion$", ruta)
        if metodo == "POST" and coincidencia_val:
            payload_val = _leer_cuerpo_objeto(event)
            if payload_val is None:
                return _respuesta_cuerpo_invalido()
            codigo, respuesta = valorar_ticket(coincidencia_val.group(1), payload_val)
            return _respuesta_http(codigo, respuesta)

        # POST /tickets/{id}/autoservicio — Permite al usuario cerrar su ticket si los pasos le funcionaron
        coincidencia_auto = re.match(r"^/tickets/([A-Za-z0-9_-]+)/autoservicio$", ruta)
        if metodo == "POST" and coincidencia_auto:
            ticket_id = coincidencia_auto.group(1)
            payload_auto = _leer_cuerpo_objeto(event)
            if payload_auto is None:
                return _respuesta_cuerpo_invalido()
            clave_recibida = payload_auto.get("clave_autoservicio")
            encontrado = obtener_ticket_por_id(ticket_id)
            clave_guardada = str((encontrado or {}).get("clave_autoservicio") or "")
            # Mismo 404 si no existe o si la clave no cuadra: no se revela qué folios existen.
            if (
                not encontrado
                or not clave_guardada
                or not _comparar_secreto(clave_recibida, clave_guardada)
            ):
                return _respuesta_http(404, {"error": f"No se encontró el ticket {ticket_id}."})
            if encontrado.get("estado") == "resuelto":
                return _respuesta_http(409, {"error": "La solicitud ya estaba cerrada."})
            if encontrado.get("prioridad") == "critica" or isinstance(
                encontrado.get("incidente_masivo"), dict
            ):
                return _respuesta_http(
                    409,
                    {
                        "error": "Las solicitudes críticas o de un incidente masivo las cierra "
                        "Soporte TI tras revisarlas."
                    },
                )
            nota_actual = str(encontrado.get("notas_tecnico") or "").strip()
            nota_auto = (
                nota_actual
                if nota_actual
                else "Cerrado automáticamente: el usuario confirmó que los pasos de autoservicio resolvieron el problema."
            )
            actualizado = actualizar_ticket(
                ticket_id,
                nuevo_estado="resuelto",
                notas_tecnico=nota_auto,
                resuelto_por_usuario=True,
                solo_si_autoservicio=True,  # atómico: otro proceso pudo cerrarlo o volverlo crítico
            )
            if not actualizado:
                return _respuesta_http(
                    409, {"error": "La solicitud ya no se puede cerrar por autoservicio."}
                )
            nivel_pro.metricas_resolucion(actualizado, "autoservicio")
            logger.info(
                json.dumps(
                    {
                        "evento": "TICKET_RESUELTO_AUTOSERVICIO",
                        "ticket_id": ticket_id,
                    }
                )
            )
            return _respuesta_http(
                200,
                {
                    "ticket": {
                        "id": actualizado.get("id"),
                        "estado": actualizado.get("estado"),
                        "resuelto_por_usuario": True,
                        "actualizado_en": actualizado.get("actualizado_en"),
                    }
                },
            )

        # POST /incidentes/{id}/resolver — Resolución masiva en 1 clic (solo Admin)
        coincidencia_inc = re.match(r"^/incidentes/([A-Za-z0-9_-]+)/resolver$", ruta)
        if metodo == "POST" and coincidencia_inc:
            if not _es_admin_autorizado(event):
                return _respuesta_no_autorizado()
            incidente_id = coincidencia_inc.group(1)
            payload = _leer_cuerpo_objeto(event)
            if payload is None:
                return _respuesta_cuerpo_invalido()
            nota_raw = payload.get("nota_resolucion") or ""
            if not isinstance(nota_raw, str) or len(nota_raw) > 2000:
                return _respuesta_http(400, {"error": "La nota de resolución es inválida."})
            resueltos = resolver_incidente_masivo(incidente_id, nota_resolucion=nota_raw)
            if not resueltos:
                return _respuesta_http(
                    404,
                    {"error": f"No hay tickets activos para el incidente {incidente_id}."},
                )
            logger.info(
                json.dumps(
                    {
                        "evento": "INCIDENTE_RESUELTO_EN_BLOQUE",
                        "incidente_id": incidente_id,
                        "cantidad": len(resueltos),
                    }
                )
            )
            return _respuesta_http(
                200,
                {
                    "incidente_id": incidente_id,
                    "resueltos": len(resueltos),
                    "tickets": [_sin_clave(t) for t in resueltos],
                },
            )

        # GET, PATCH o PUT /tickets/{id} (solo administrador si ADMIN_TOKEN está configurado)
        coincidencia = re.match(r"^/tickets/([A-Za-z0-9_-]+)$", ruta)
        if metodo == "GET" and coincidencia:
            if not _es_admin_autorizado(event):
                return _respuesta_no_autorizado()
            ticket_id = coincidencia.group(1)
            encontrado = obtener_ticket_por_id(ticket_id)
            if not encontrado:
                return _respuesta_http(404, {"error": f"No se encontró el ticket {ticket_id}."})
            return _respuesta_http(200, {"ticket": _sin_clave(encontrado)})

        if metodo in ("PATCH", "PUT") and coincidencia:
            if not _es_admin_autorizado(event):
                return _respuesta_no_autorizado()
            ticket_id = coincidencia.group(1)
            payload = _leer_cuerpo_objeto(event)
            if payload is None:
                return _respuesta_cuerpo_invalido()

            tiene_estado = "estado" in payload
            tiene_notas = "notas_tecnico" in payload
            if not tiene_estado and not tiene_notas:
                return _respuesta_http(
                    400,
                    {"error": "Debes enviar 'estado' o 'notas_tecnico' para actualizar."},
                )

            nuevo_estado: Optional[str] = None
            if tiene_estado:
                estado_raw = payload.get("estado")
                cand = estado_raw.lower().strip() if isinstance(estado_raw, str) else ""
                if cand not in ESTADOS_VALIDOS:
                    return _respuesta_http(
                        400,
                        {
                            "error": f"Estado inválido. Valores permitidos: {', '.join(sorted(ESTADOS_VALIDOS))}."
                        },
                    )
                nuevo_estado = cand

            notas_tecnico: Optional[str] = None
            if tiene_notas:
                notas_raw = payload.get("notas_tecnico")
                if not isinstance(notas_raw, str):
                    return _respuesta_http(400, {"error": "Las notas del técnico deben ser texto."})
                notas_limpias = notas_raw.strip()
                if len(notas_limpias) > 2000:
                    return _respuesta_http(
                        400,
                        {"error": "Las notas del técnico no pueden superar los 2000 caracteres."},
                    )
                notas_tecnico = notas_limpias

            previo = obtener_ticket_por_id(ticket_id)
            estado_previo = (previo or {}).get("estado")
            actualizado = actualizar_ticket(
                ticket_id,
                nuevo_estado=nuevo_estado,
                notas_tecnico=notas_tecnico,
            )
            if not actualizado:
                return _respuesta_http(404, {"error": f"No se encontró el ticket {ticket_id}."})

            if (
                nuevo_estado is not None
                and nuevo_estado != estado_previo
                and actualizado.get("correo_solicitante")
            ):
                enviar_correo_usuario_ses(actualizado, evento="actualizado")
            if nuevo_estado == "resuelto" and estado_previo != "resuelto":
                nivel_pro.metricas_resolucion(actualizado, "tecnico")

            logger.info(
                json.dumps(
                    {
                        "evento": "TICKET_ACTUALIZADO",
                        "ticket_id": ticket_id,
                        "nuevo_estado": nuevo_estado,
                        "notas_actualizadas": notas_tecnico is not None,
                    }
                )
            )
            return _respuesta_http(200, {"ticket": _sin_clave(actualizado)})

        return _respuesta_http(404, {"error": f"Ruta no encontrada: {metodo} {ruta}"})

    except (json.JSONDecodeError, UnicodeDecodeError, binascii.Error):
        return _respuesta_http(400, {"error": "El cuerpo de la petición no es un JSON válido."})
    except Exception as exc:
        logger.exception("Error inesperado procesando %s %s", metodo, ruta)
        return _respuesta_http(
            500,
            # El detalle va solo a CloudWatch: no se enseña el error interno al cliente.
            {"error": "Error interno procesando la solicitud."},
        )
