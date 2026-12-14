"""
Funciones «nivel pro» de TriageTI (sin dependencias del resto del backend):

1. Soluciones pasadas: embeddings con Amazon Bedrock (Titan Text Embeddings V2) y
   búsqueda de tickets parecidos YA RESUELTOS para enseñar al técnico cómo se arreglaron.
   Si Bedrock no responde (o en local), se compara por palabras (Jaccard).
2. SLA vencido: qué tickets abiertos han superado su SLA sin que nadie los atienda.
3. Métricas propias en Amazon CloudWatch con Embedded Metric Format (EMF): basta con
   escribir una línea JSON en el log; no hace falta el permiso cloudwatch:PutMetricData.
"""

import json
import math
import os
import re
import time
import unicodedata
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, Iterable, List, Optional, Tuple

EMBEDDINGS_MODEL_ID_DEFECTO = "amazon.titan-embed-text-v2:0"
DIMENSIONES_EMBEDDING = 256
UMBRAL_COSENO = 0.55
UMBRAL_JACCARD = 0.2
MAX_SIMILARES = 3

# Mismos minutos que el frontend (ticketHelpers.ts → SLA_MINUTES_BY_PRIORITY)
SLA_MINUTOS = {"critica": 15, "alta": 60, "media": 240, "baja": 1440}
PRIORIDADES_CON_ESCALADO = ("critica", "alta")

_PALABRAS_VACIAS = {
    "para", "pero", "como", "esta", "este", "esto", "estan", "desde", "tengo", "tiene", "hace",
    "cuando", "donde", "porque", "sobre", "entre", "todo", "toda", "todos", "todas", "mismo",
    "puedo", "puede", "nada", "algo", "solo", "favor", "ayuda", "hola", "gracias", "buenos",
    "dias", "tardes", "usuario", "problema", "sale", "dice", "otra", "otro", "vez", "ahora",
    "manana", "esa", "ese", "eso", "muy", "mas", "sin", "con", "que", "una", "uno", "los", "las",
}


# ---------------------------------------------------------------------------
# 1. Soluciones pasadas
# ---------------------------------------------------------------------------
def _normalizar(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto or "")
    sin_tildes = "".join(c for c in sin_tildes if not unicodedata.combining(c))
    return sin_tildes.lower()


def palabras_clave(texto: str) -> set:
    return {
        p
        for p in re.findall(r"[a-z0-9]+", _normalizar(texto))
        if len(p) >= 4 and p not in _PALABRAS_VACIAS
    }


def similitud_jaccard(a: str, b: str) -> float:
    pa, pb = palabras_clave(a), palabras_clave(b)
    if not pa or not pb:
        return 0.0
    return len(pa & pb) / len(pa | pb)


def similitud_coseno(a: Iterable[Any], b: Iterable[Any]) -> float:
    va = [float(x) for x in a]
    vb = [float(x) for x in b]
    if not va or len(va) != len(vb):
        return 0.0
    prod = sum(x * y for x, y in zip(va, vb))
    na = math.sqrt(sum(x * x for x in va))
    nb = math.sqrt(sum(y * y for y in vb))
    if na == 0 or nb == 0:
        return 0.0
    return prod / (na * nb)


def texto_para_similitud(ticket: Dict[str, Any]) -> str:
    return f"{ticket.get('titulo_resumen', '')}. {ticket.get('descripcion', '')}"[:4000]


def calcular_embedding(
    texto: str,
    bedrock_client: Optional[Any] = None,
    region: str = "us-east-1",
) -> Optional[List[Decimal]]:
    """
    Embedding normalizado de 256 dimensiones con Titan Text Embeddings V2.
    Devuelve None (y se usa la comparación por palabras) si Bedrock falla o en local.
    Se guarda como Decimal con 4 decimales: DynamoDB no acepta float y así ocupa ~2 KB.
    """
    if os.environ.get("USE_LOCAL_AI", "").lower() in ("1", "true", "yes") and bedrock_client is None:
        return None
    if os.environ.get("EMBEDDINGS_DESACTIVADOS", "").lower() in ("1", "true", "yes"):
        return None
    texto = (texto or "").strip()
    if not texto:
        return None
    try:
        if bedrock_client is None:
            import boto3

            bedrock_client = boto3.client("bedrock-runtime", region_name=region)
        respuesta = bedrock_client.invoke_model(
            modelId=os.environ.get("EMBEDDINGS_MODEL_ID", EMBEDDINGS_MODEL_ID_DEFECTO),
            contentType="application/json",
            accept="application/json",
            body=json.dumps(
                {"inputText": texto[:8000], "dimensions": DIMENSIONES_EMBEDDING, "normalize": True}
            ),
        )
        cuerpo = respuesta["body"]
        datos = json.loads(cuerpo.read() if hasattr(cuerpo, "read") else cuerpo)
        vector = datos.get("embedding")
        if not isinstance(vector, list) or not vector:
            return None
        return [Decimal(str(round(float(x), 4))) for x in vector]
    except Exception:  # nunca debe impedir crear el ticket
        return None


def _solucion_de(ticket: Dict[str, Any]) -> str:
    nota = str(ticket.get("notas_tecnico") or "").strip()
    if nota:
        return nota[:600]
    if ticket.get("resuelto_por_usuario"):
        pasos = ticket.get("pasos_usuario") or []
        if pasos:
            return "El usuario lo resolvió con los pasos de autoservicio: " + " · ".join(
                str(p) for p in pasos[:4]
            )
    return ""


def buscar_soluciones_similares(
    ticket: Dict[str, Any],
    todos: List[Dict[str, Any]],
    maximo: int = MAX_SIMILARES,
) -> List[Dict[str, Any]]:
    """
    Tickets RESUELTOS y con solución escrita parecidos a `ticket`, del más al menos parecido.
    Con embeddings en ambos lados usa coseno; si falta alguno, palabras en común.
    """
    propio_emb = ticket.get("embedding")
    propio_txt = texto_para_similitud(ticket)
    candidatos: List[Tuple[float, str, Dict[str, Any], str]] = []
    for otro in todos:
        if otro.get("id") == ticket.get("id") or otro.get("estado") != "resuelto":
            continue
        solucion = _solucion_de(otro)
        if not solucion:
            continue
        otro_emb = otro.get("embedding")
        if propio_emb and otro_emb:
            puntuacion, metodo, umbral = similitud_coseno(propio_emb, otro_emb), "bedrock-titan", UMBRAL_COSENO
        else:
            puntuacion, metodo, umbral = (
                similitud_jaccard(propio_txt, texto_para_similitud(otro)),
                "palabras-clave",
                UMBRAL_JACCARD,
            )
        if puntuacion >= umbral:
            candidatos.append((puntuacion, metodo, otro, solucion))

    candidatos.sort(key=lambda c: c[0], reverse=True)
    return [
        {
            "id": otro.get("id"),
            "titulo_resumen": otro.get("titulo_resumen"),
            "categoria": otro.get("categoria"),
            "prioridad": otro.get("prioridad"),
            "solucion": solucion,
            "resuelto_por_usuario": bool(otro.get("resuelto_por_usuario")),
            "actualizado_en": otro.get("actualizado_en"),
            "similitud": round(puntuacion * 100),
            "metodo": metodo,
        }
        for puntuacion, metodo, otro, solucion in candidatos[:maximo]
    ]


# ---------------------------------------------------------------------------
# 2. SLA vencido
# ---------------------------------------------------------------------------
def minutos_sla(prioridad: str) -> int:
    variable = f"SLA_{str(prioridad).upper()}_MIN"
    try:
        return max(1, int(os.environ.get(variable, SLA_MINUTOS.get(prioridad, 240))))
    except ValueError:
        return SLA_MINUTOS.get(prioridad, 240)


def _parsear_iso(valor: Any) -> Optional[datetime]:
    try:
        return datetime.strptime(str(valor), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def minutos_desde(iso: Any, ahora: Optional[datetime] = None) -> Optional[float]:
    inicio = _parsear_iso(iso)
    if inicio is None:
        return None
    ahora = ahora or datetime.now(timezone.utc)
    return (ahora - inicio).total_seconds() / 60


def tickets_con_sla_vencido(
    tickets: List[Dict[str, Any]], ahora: Optional[datetime] = None
) -> List[Dict[str, Any]]:
    """Abiertos (nadie los ha tomado), críticos o altos, fuera de SLA y aún sin escalar."""
    vencidos = []
    for t in tickets:
        prioridad = t.get("prioridad")
        if t.get("estado") != "abierto" or prioridad not in PRIORIDADES_CON_ESCALADO:
            continue
        if t.get("sla_escalado"):
            continue
        transcurridos = minutos_desde(t.get("creado_en"), ahora)
        if transcurridos is not None and transcurridos > minutos_sla(prioridad):
            vencidos.append({**t, "_minutos_abierto": int(transcurridos)})
    vencidos.sort(key=lambda t: (t.get("prioridad") != "critica", -t["_minutos_abierto"]))
    return vencidos


def mensaje_sla(vencidos: List[Dict[str, Any]], portal: str) -> Tuple[str, str]:
    criticos = sum(1 for t in vencidos if t.get("prioridad") == "critica")
    asunto = f"[TriageTI] SLA vencido: {len(vencidos)} ticket(s) sin atender ({criticos} críticos)"
    lineas = [
        "Estos tickets superaron su SLA y siguen ABIERTOS (nadie los ha tomado):",
        "",
    ]
    for t in vencidos[:25]:
        titulo = re.sub(r"[\r\n\t]+", " ", str(t.get("titulo_resumen", "")))[:90]
        lineas.append(
            f"- {t.get('id')} [{str(t.get('prioridad')).upper()}] {titulo} — "
            f"{t['_minutos_abierto']} min abierto (SLA {minutos_sla(t.get('prioridad'))} min)"
        )
    if len(vencidos) > 25:
        lineas.append(f"... y {len(vencidos) - 25} más.")
    lineas += ["", f"Consola: {portal.rstrip('/')}/admin"]
    return asunto[:100], "\n".join(lineas)


# ---------------------------------------------------------------------------
# 3. Métricas de CloudWatch (Embedded Metric Format)
# ---------------------------------------------------------------------------
NAMESPACE_METRICAS = "TriageTI"


def emitir_metricas(
    metricas: Dict[str, Tuple[float, str]],
    dimensiones: Optional[Dict[str, str]] = None,
    conjuntos: Optional[List[List[str]]] = None,
) -> Optional[str]:
    """
    Escribe una línea EMF en stdout. CloudWatch Logs la convierte en métricas del
    namespace TriageTI. Fuera de Lambda no escribe nada (salvo EMF_FORZAR=1, para tests).
    `conjuntos` = listas de dimensiones por las que agregar ([] = total sin dimensión).
    """
    if not metricas:
        return None
    dimensiones = {k: str(v) for k, v in (dimensiones or {}).items() if v not in (None, "")}
    conjuntos = conjuntos if conjuntos is not None else [[]]
    conjuntos = [c for c in conjuntos if all(d in dimensiones for d in c)] or [[]]
    linea = {
        "_aws": {
            "Timestamp": int(time.time() * 1000),
            "CloudWatchMetrics": [
                {
                    "Namespace": NAMESPACE_METRICAS,
                    "Dimensions": conjuntos,
                    "Metrics": [{"Name": n, "Unit": u} for n, (_, u) in metricas.items()],
                }
            ],
        },
        **dimensiones,
        **{n: v for n, (v, _) in metricas.items()},
    }
    texto = json.dumps(linea, ensure_ascii=False)
    if os.environ.get("AWS_LAMBDA_FUNCTION_NAME") or os.environ.get("EMF_FORZAR") == "1":
        print(texto, flush=True)
    return texto


def metricas_alta(ticket: Dict[str, Any], latencia_ms: float) -> Optional[str]:
    regla = ticket.get("regla_activada") or {}
    return emitir_metricas(
        {
            "TicketsCreados": (1, "Count"),
            "LatenciaAnalisisMs": (round(latencia_ms, 1), "Milliseconds"),
            "PrioridadElevadaPorRegla": (1 if regla.get("modifico_prioridad") else 0, "Count"),
            "IncidenteMasivo": (1 if ticket.get("incidente_masivo") else 0, "Count"),
            "DatosOcultosGuardrail": (
                len((ticket.get("guardrail") or {}).get("datos_ocultos") or []),
                "Count",
            ),
        },
        {
            "Prioridad": ticket.get("prioridad"),
            "Categoria": ticket.get("categoria"),
            "FuenteIA": "bedrock" if str(ticket.get("fuente_ia", "")) == "amazon-bedrock" else "heuristica",
        },
        [[], ["Prioridad"], ["Categoria"], ["FuenteIA"]],
    )


def metricas_resolucion(ticket: Dict[str, Any], via: str) -> Optional[str]:
    minutos = minutos_desde(ticket.get("creado_en"))
    metricas: Dict[str, Tuple[float, str]] = {"TicketsResueltos": (1, "Count")}
    if minutos is not None:
        metricas["TiempoResolucionMin"] = (round(minutos, 1), "None")
    return emitir_metricas(
        metricas,
        {"Prioridad": ticket.get("prioridad"), "Via": via},
        [[], ["Prioridad"], ["Via"]],
    )
