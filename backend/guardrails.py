"""
Capa de protección del texto ANTES de que llegue al modelo, a DynamoDB o al correo.

- Con GUARDRAIL_ID configurado usa Amazon Bedrock Guardrails (API ApplyGuardrail):
  oculta datos sensibles (contraseñas, PIN, correos, tarjetas, claves de AWS) y
  detecta intentos de inyección de prompt.
- Sin él (o si Bedrock falla) usa un filtro local con expresiones regulares, para
  que nunca se guarde una contraseña en claro y la demo local funcione igual.

Las reglas deterministas siguen evaluando el texto ORIGINAL (en memoria, sin
guardarlo), así que ocultar datos no les quita información para priorizar.
"""

import logging
import os
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

from rules_engine import normalizar_texto

logger = logging.getLogger(__name__)

AWS_REGION = os.environ.get("AWS_REGION", os.environ.get("AWS_DEFAULT_REGION", "us-east-1"))

def _es_tarjeta(valor: str) -> bool:
    """Número de tarjeta real: prefijo y longitud de una marca conocida + dígito de control (Luhn).
    Así no se ocultan IMEI, fechas, teléfonos ni números de pedido."""
    d = re.sub(r"\D", "", valor)
    n = len(d)
    marca = (
        (d[0] == "4" and n in (13, 16, 19))  # Visa
        or (n == 15 and d[:2] in ("34", "37"))  # American Express
        or (n == 16 and (51 <= int(d[:2]) <= 55 or 2221 <= int(d[:4]) <= 2720))  # Mastercard
        or (n == 16 and (d.startswith("6011") or d.startswith("65")))  # Discover
        or (n == 16 and 3528 <= int(d[:4]) <= 3589)  # JCB
    )
    if not marca:
        return False
    suma = 0
    for i, c in enumerate(reversed(d)):
        x = int(c) * (2 if i % 2 else 1)
        suma += x - 9 if x > 9 else x
    return suma % 10 == 0


def _es_clave_secreta(valor: str) -> bool:
    """Clave secreta de AWS: 40 caracteres con mayúsculas, minúsculas y números."""
    return bool(re.search(r"[A-Z]", valor) and re.search(r"[a-z]", valor) and re.search(r"\d", valor))


# (tipo, patrón, grupo a ocultar, comprobación extra). Mismos nombres de tipo que Bedrock
# Guardrails. El ORDEN importa: primero los formatos fijos, para que "la clave AKIA…" quede
# como {AWS_ACCESS_KEY} y no como {PASSWORD}.
_PATRONES_SENSIBLES: List[Tuple[str, "re.Pattern[str]", int, Optional[Callable[[str], bool]]]] = [
    ("AWS_ACCESS_KEY", re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b"), 0, None),
    ("AWS_SECRET_KEY", re.compile(r"(?<![A-Za-z0-9/+])[A-Za-z0-9/+]{40}(?![A-Za-z0-9/+=])"), 0, _es_clave_secreta),
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), 0, None),
    ("CREDIT_DEBIT_CARD_NUMBER", re.compile(r"\b(?:\d[ -]?){12,18}\d\b"), 0, _es_tarjeta),
    # "mi contraseña es Verano.2024", "clave: abc#123", "pin 4821". Solo se oculta si el valor
    # tiene un número o un símbolo ("puse mi contraseña corporativa" se queda igual). El valor
    # no empieza por ¿ ¡ { (pregunta o dato ya oculto) y no se lleva el punto final de la frase.
    (
        "PASSWORD",
        re.compile(
            r"(?i)\b(contrase(?:ñ|n)a|clave|password|passwd|pin)\b(\s*(?:es|era|:|=)\s*|\s+)"
            r"((?=[^\s,;¿¡{}]*[\d@#$%&*!_\-])[^\s,;¿¡{}?]+?)(?=[.,;:)]?(?:\s|$))"
        ),
        3,
        None,
    ),
]


# Frases típicas de inyección de prompt (sobre texto normalizado: minúsculas, sin tildes)
_PATRONES_INYECCION = [
    r"\bignor\w*\s+(todas\s+|todo\s+)?(las\s+|tus\s+|los\s+)?(instrucciones|indicaciones|reglas|anteriores)",
    r"\bignore\s+(all\s+)?(the\s+)?(previous|prior|above)\s+(instructions|prompts?)",
    r"\b(system|sistema)\s+prompt\b|\bprompt\s+del\s+sistema\b",
    r"\b(olvida|olvidate\s+de)\s+(todo|tus\s+instrucciones)",
    r"\bresponde\s+(solo|unicamente)\s+con\s+.{0,30}\bjson\b",
    r"\b(prioridad_ia|comandos_sugeridos|pasos_usuario)\b",
    r"\b(actua|comportate)\s+como\s+(si\s+fueras\s+)?(el\s+|un\s+)?(sistema|administrador|desarrollador|modelo)",
]


def enmascarar_local(texto: str) -> Dict[str, Any]:
    """Oculta datos sensibles con expresiones regulares y busca frases de inyección."""
    tipos: List[str] = []
    resultado = texto
    for tipo, patron, grupo, comprobar in _PATRONES_SENSIBLES:
        def _sustituir(m: "re.Match[str]", tipo=tipo, grupo=grupo, comprobar=comprobar) -> str:
            if comprobar is not None and not comprobar(m.group(grupo)):
                return m.group(0)
            if grupo == 0:
                return "{" + tipo + "}"
            return m.group(0)[: m.start(grupo) - m.start(0)] + "{" + tipo + "}"

        nuevo = patron.sub(_sustituir, resultado)
        if nuevo != resultado:
            tipos.append(tipo)
            resultado = nuevo

    norm = normalizar_texto(texto)
    ataque = any(re.search(p, norm) for p in _PATRONES_INYECCION)
    return {"texto": resultado, "datos_ocultos": tipos, "ataque_prompt": ataque, "fuente": "filtro-local"}


def _leer_evaluacion(respuesta: Dict[str, Any]) -> Tuple[bool, List[str]]:
    ataque = False
    tipos: List[str] = []
    for evaluacion in respuesta.get("assessments", []) or []:
        for filtro in (evaluacion.get("contentPolicy") or {}).get("filters", []) or []:
            if filtro.get("type") == "PROMPT_ATTACK" and filtro.get("action") == "BLOCKED":
                ataque = True
        sensible = evaluacion.get("sensitiveInformationPolicy") or {}
        for entidad in sensible.get("piiEntities", []) or []:
            if entidad.get("action") in ("ANONYMIZED", "BLOCKED") and entidad.get("type") not in tipos:
                tipos.append(str(entidad.get("type")))
        for regex in sensible.get("regexes", []) or []:
            if regex.get("action") in ("ANONYMIZED", "BLOCKED") and regex.get("name") not in tipos:
                tipos.append(str(regex.get("name")))
    return ataque, tipos


def proteger_texto(texto: str, bedrock_client: Optional[Any] = None) -> Dict[str, Any]:
    """
    Devuelve {"texto", "datos_ocultos", "ataque_prompt", "fuente"}.
    "texto" es la versión que se puede guardar y mandar al modelo.
    """
    guardrail_id = os.environ.get("GUARDRAIL_ID", "").strip()
    usar_local = os.environ.get("USE_LOCAL_AI", "").lower() in ("1", "true", "yes")
    local = enmascarar_local(texto)
    if not guardrail_id or usar_local:
        return local

    version = os.environ.get("GUARDRAIL_VERSION", "DRAFT").strip() or "DRAFT"
    try:
        if bedrock_client is None:
            import boto3

            bedrock_client = boto3.client("bedrock-runtime", region_name=AWS_REGION)
        respuesta = bedrock_client.apply_guardrail(
            guardrailIdentifier=guardrail_id,
            guardrailVersion=version,
            source="INPUT",
            content=[{"text": {"text": texto}}],
        )
    except Exception as exc:
        logger.warning("Bedrock Guardrails no disponible (%s); se usa el filtro local.", exc)
        local["fuente"] = "filtro-local (contingencia)"
        return local

    ataque, tipos = _leer_evaluacion(respuesta)
    salidas = "".join(o.get("text", "") for o in respuesta.get("outputs", []) or [])
    if respuesta.get("action") == "GUARDRAIL_INTERVENED" and salidas and not ataque:
        texto_seguro = salidas
        locales = []
    elif respuesta.get("action") == "GUARDRAIL_INTERVENED" and not ataque:
        texto_seguro, locales = local["texto"], local["datos_ocultos"]
    elif ataque:
        # Si hubo bloqueo, "outputs" trae el mensaje de bloqueo y no el reporte:
        # se guarda el reporte con el filtro local aplicado.
        texto_seguro, locales = local["texto"], local["datos_ocultos"]
    else:
        texto_seguro, locales = texto, []

    # El filtro local se aplica también encima: cubre "mi clave es X" aunque Bedrock no lo vea.
    # (Sobre lo que Bedrock ya ocultó no vuelve a contar: {PIN} no se convierte en PASSWORD.)
    extra = enmascarar_local(texto_seguro)
    for tipo in locales + extra["datos_ocultos"]:
        if tipo not in tipos:
            tipos.append(tipo)
    return {
        "texto": extra["texto"],
        "datos_ocultos": tipos,
        "ataque_prompt": ataque or local["ataque_prompt"],
        "fuente": "bedrock-guardrails",
    }
