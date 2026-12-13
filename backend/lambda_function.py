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

import json
import logging
import os
import re
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from bedrock_client import analizar_ticket_con_ia
from rules_engine import ORDEN_PRIORIDAD, evaluar_reglas, listar_catalogo_reglas

logger = logging.getLogger("TriageTI")
logger.setLevel(logging.INFO)

ESTADOS_VALIDOS = {"abierto", "en curso", "resuelto"}

AWS_REGION = os.environ.get("AWS_REGION", os.environ.get("AWS_DEFAULT_REGION", "us-east-1"))
TICKETS_TABLE = os.environ.get("TICKETS_TABLE", "TriageTI-Tickets")
SNS_TOPIC_ARN = os.environ.get("SNS_TOPIC_ARN", "")
LOCAL_DB_PATH = Path(
    os.environ.get(
        "LOCAL_DB_PATH",
        str(Path(__file__).resolve().parent / ".local_tickets.json"),
    )
)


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


def _respuesta_http(status_code: int, body: Any) -> Dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json; charset=utf-8",
            "Access-Control-Allow-Origin": os.environ.get("CORS_ALLOW_ORIGIN", "*"),
            "Access-Control-Allow-Headers": "Content-Type,Authorization,X-Requested-With",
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
        return json.loads(LOCAL_DB_PATH.read_text(encoding="utf-8"))
    except Exception:
        return []


def _escribir_db_local(tickets: List[Dict[str, Any]]) -> None:
    LOCAL_DB_PATH.write_text(
        json.dumps(tickets, ensure_ascii=False, indent=2, cls=DecimalEncoder),
        encoding="utf-8",
    )


def _obtener_tabla_dynamodb(dynamodb_resource: Optional[Any] = None) -> Any:
    if dynamodb_resource is None:
        import boto3

        dynamodb_resource = boto3.resource("dynamodb", region_name=AWS_REGION)
    return dynamodb_resource.Table(TICKETS_TABLE)


def guardar_ticket(ticket: Dict[str, Any], dynamodb_resource: Optional[Any] = None) -> None:
    if _usar_almacenamiento_local():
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
    if _usar_almacenamiento_local():
        for t in _leer_db_local():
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
        items = _leer_db_local()
    else:
        tabla = _obtener_tabla_dynamodb(dynamodb_resource)
        respuesta = tabla.scan()
        items = respuesta.get("Items", [])
        while "LastEvaluatedKey" in respuesta:
            respuesta = tabla.scan(ExclusiveStartKey=respuesta["LastEvaluatedKey"])
            items.extend(respuesta.get("Items", []))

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


def actualizar_estado_ticket(
    ticket_id: str,
    nuevo_estado: str,
    dynamodb_resource: Optional[Any] = None,
) -> Optional[Dict[str, Any]]:
    ahora = _ahora_iso()

    if _usar_almacenamiento_local():
        tickets = _leer_db_local()
        for t in tickets:
            if t.get("id") == ticket_id:
                t["estado"] = nuevo_estado
                t["actualizado_en"] = ahora
                _escribir_db_local(tickets)
                return t
        return None

    tabla = _obtener_tabla_dynamodb(dynamodb_resource)
    from botocore.exceptions import ClientError

    try:
        res = tabla.update_item(
            Key={"id": ticket_id},
            UpdateExpression="SET #est = :e, actualizado_en = :u",
            ConditionExpression="attribute_exists(id)",
            ExpressionAttributeNames={"#est": "estado"},
            ExpressionAttributeValues={":e": nuevo_estado, ":u": ahora},
            ReturnValues="ALL_NEW",
        )
        return res.get("Attributes")
    except ClientError as err:
        if err.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
            return None
        raise


# ---------------------------------------------------------------------------
# Notificaciones por correo (Amazon SNS)
# ---------------------------------------------------------------------------
def enviar_alerta_critica_sns(
    ticket: Dict[str, Any],
    sns_client: Optional[Any] = None,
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
        if sns_client is None:
            import boto3

            sns_client = boto3.client("sns", region_name=AWS_REGION)

        regla = ticket.get("regla_activada")
        linea_regla = (
            f"Regla Determinista Actuada: [{regla['id']}] {regla['nombre']}\nMotivo Regla: {regla['motivo']}"
            if regla
            else "Origen Prioridad: Evaluación directa de Amazon Bedrock"
        )

        asunto = f"[CRÍTICO] TriageTI #{ticket['id']} - {ticket['categoria'].upper()}: {ticket['titulo_resumen']}"[
            :100
        ]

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
# Lógica de negocio de los endpoints
# ---------------------------------------------------------------------------
def procesar_nuevo_ticket(
    payload: Dict[str, Any],
    bedrock_client: Optional[Any] = None,
    dynamodb_resource: Optional[Any] = None,
    sns_client: Optional[Any] = None,
) -> Tuple[int, Dict[str, Any]]:
    descripcion = str(payload.get("descripcion") or "").strip()
    solicitante = str(payload.get("solicitante") or "Usuario Corporativo").strip()[:80]
    if not solicitante:
        solicitante = "Usuario Corporativo"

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

    # 1. Análisis con IA (Amazon Bedrock)
    resultado_ia = analizar_ticket_con_ia(descripcion, bedrock_client=bedrock_client)

    # 2. Guardrails: Motor de reglas deterministas (tiene la última palabra en incidentes críticos)
    resultado_reglas = evaluar_reglas(
        descripcion=descripcion,
        prioridad_ia=resultado_ia["prioridad_ia"],
        categoria_ia=resultado_ia["categoria"],
    )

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

    ticket: Dict[str, Any] = {
        "id": ticket_id,
        "creado_en": ahora,
        "actualizado_en": ahora,
        "solicitante": solicitante,
        "descripcion": descripcion,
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
    }

    # 3. Aviso por correo si es CRÍTICA (Amazon SNS)
    if prioridad_final == "critica":
        enviada, detalle_sns = enviar_alerta_critica_sns(ticket, sns_client=sns_client)
        ticket["alerta_sns_enviada"] = enviada
        ticket["estado_alerta_sns"] = detalle_sns

    # 4. Guardar en cola (Amazon DynamoDB)
    guardar_ticket(ticket, dynamodb_resource=dynamodb_resource)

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
            },
            ensure_ascii=False,
        )
    )

    return (201, {"ticket": ticket})


def _extraer_metodo_y_ruta(event: Dict[str, Any]) -> Tuple[str, str]:
    """Soporta eventos de API Gateway REST API (v1) y HTTP API (v2)."""
    metodo = (
        event.get("httpMethod")
        or event.get("requestContext", {}).get("http", {}).get("method")
        or "GET"
    ).upper()

    ruta = event.get("path") or event.get("rawPath") or "/"
    # Si API Gateway incluye el nombre del stage (ej. /prod/tickets), normalizamos desde /tickets o /rules
    for prefijo in ("/tickets", "/rules", "/health"):
        idx = ruta.find(prefijo)
        if idx != -1:
            ruta = ruta[idx:]
            break
    return (metodo, ruta.rstrip("/") or "/")


def lambda_handler(event: Dict[str, Any], context: Any = None) -> Dict[str, Any]:
    """Punto de entrada oficial para AWS Lambda."""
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
                },
            )

        if metodo == "GET" and ruta == "/rules":
            return _respuesta_http(200, {"reglas": listar_catalogo_reglas()})

        if metodo == "GET" and ruta == "/tickets":
            params = event.get("queryStringParameters") or {}
            estado = (params.get("estado") or "").lower().strip() or None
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
            }
            return _respuesta_http(200, {"tickets": tickets, "resumen": resumen})

        if metodo == "POST" and ruta == "/tickets":
            cuerpo_raw = event.get("body") or "{}"
            payload = json.loads(cuerpo_raw) if isinstance(cuerpo_raw, str) else cuerpo_raw
            codigo, respuesta = procesar_nuevo_ticket(payload)
            return _respuesta_http(codigo, respuesta)

        # GET, PATCH o PUT /tickets/{id}
        coincidencia = re.match(r"^/tickets/([A-Za-z0-9_-]+)$", ruta)
        if metodo == "GET" and coincidencia:
            ticket_id = coincidencia.group(1)
            encontrado = obtener_ticket_por_id(ticket_id)
            if not encontrado:
                return _respuesta_http(404, {"error": f"No se encontró el ticket {ticket_id}."})
            return _respuesta_http(200, {"ticket": encontrado})

        if metodo in ("PATCH", "PUT") and coincidencia:
            ticket_id = coincidencia.group(1)
            cuerpo_raw = event.get("body") or "{}"
            payload = json.loads(cuerpo_raw) if isinstance(cuerpo_raw, str) else cuerpo_raw
            nuevo_estado = str(payload.get("estado") or "").lower().strip()

            if nuevo_estado not in ESTADOS_VALIDOS:
                return _respuesta_http(
                    400,
                    {
                        "error": f"Estado inválido. Valores permitidos: {', '.join(sorted(ESTADOS_VALIDOS))}."
                    },
                )

            actualizado = actualizar_estado_ticket(ticket_id, nuevo_estado)
            if not actualizado:
                return _respuesta_http(404, {"error": f"No se encontró el ticket {ticket_id}."})

            logger.info(
                json.dumps(
                    {
                        "evento": "TICKET_ESTADO_ACTUALIZADO",
                        "ticket_id": ticket_id,
                        "nuevo_estado": nuevo_estado,
                    }
                )
            )
            return _respuesta_http(200, {"ticket": actualizado})

        return _respuesta_http(404, {"error": f"Ruta no encontrada: {metodo} {ruta}"})

    except json.JSONDecodeError:
        return _respuesta_http(400, {"error": "El cuerpo de la petición no es un JSON válido."})
    except Exception as exc:
        logger.exception("Error inesperado procesando %s %s", metodo, ruta)
        return _respuesta_http(
            500,
            {"error": "Error interno procesando la solicitud.", "detalle": str(exc)},
        )
