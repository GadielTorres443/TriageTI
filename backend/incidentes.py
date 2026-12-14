"""
Detección de incidentes masivos por agrupación de reportes.

Un usuario no sabe que su problema es de toda la oficina; el sistema sí: si en
pocos minutos llegan reportes parecidos de varias personas distintas, se agrupan
en un incidente y todos pasan a prioridad CRÍTICA.

"Parecidos" = abiertos, dentro de la ventana de tiempo, con la misma categoría o
con al menos dos palabras significativas en común, y al menos una en común siempre.
"""

import os
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set

from rules_engine import normalizar_texto

ID_REGLA = "INF-REPORTES-MULTIPLES"

# Palabras que no dicen nada del problema (normalizadas: sin tildes)
_VACIAS: Set[str] = {
    "tengo", "tiene", "tienen", "tenemos", "estoy", "esta", "estan", "estamos", "hace", "desde",
    "hoy", "ayer", "manana", "tarde", "rato", "minutos", "horas", "ahora", "todo", "toda", "todos",
    "todas", "nada", "algo", "porque", "pero", "como", "cuando", "donde", "para", "por", "con",
    "sin", "sobre", "entre", "este", "esta", "esto", "estos", "estas", "otra", "otro", "otros",
    "mismo", "misma", "puedo", "puede", "pueden", "podemos", "funciona", "funcionan", "anda",
    "problema", "problemas", "error", "ayuda", "favor", "urgente", "gracias", "hola", "buenas",
    "buenos", "dias", "equipo", "computadora", "ordenador", "laptop", "portatil", "pantalla",
    "aparece", "sale", "salio", "dice", "decir", "veces", "cada", "vez", "sigue", "siguen",
    "solo", "tambien", "nadie", "alguien", "mucho", "muy", "poco", "bien", "mal", "nuevo",
    "nueva", "carga", "cargar", "abre", "abrir", "entrar", "conectar", "conecta", "conectarme",
    "persona", "usuario", "usuarios", "oficina", "piso", "area", "planta", "cayo", "caido", "caida",
    "deja", "dejan", "dejar", "necesito", "necesita", "necesitamos", "acceso", "lento", "lenta",
    "consigo", "logro", "intento", "intentar", "trabajar", "hacer", "estar", "tener", "parece",
}

# Siglas cortas que sí identifican el problema ("la VPN", "SAP no abre")
_SIGLAS: Set[str] = {
    "vpn", "red", "sap", "erp", "crm", "dns", "sso", "lan", "wan", "web", "sql", "api", "ftp", "mfa",
}


def palabras_clave(texto: str) -> Set[str]:
    palabras = re.findall(r"[a-z0-9]{3,}", normalizar_texto(texto))
    return {p for p in palabras if (len(p) >= 4 or p in _SIGLAS) and p not in _VACIAS}


def _quien(ticket: Dict[str, Any]) -> str:
    return str(ticket.get("solicitante", "")).strip().lower()


def _parecidos(nuevo: Dict[str, Any], otro: Dict[str, Any], claves_nuevo: Set[str]) -> bool:
    comunes = claves_nuevo & palabras_clave(str(otro.get("descripcion", "")))
    if not comunes:
        return False
    return otro.get("categoria") == nuevo.get("categoria") or len(comunes) >= 2


def detectar_incidente(
    nuevo: Dict[str, Any],
    existentes: List[Dict[str, Any]],
    ahora: Optional[datetime] = None,
    texto_original: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Devuelve el incidente si, contando el ticket nuevo, hay al menos UMBRAL usuarios
    distintos con reportes parecidos dentro de la ventana; si no, None.
    {"id", "tickets": [...ids, incluido el nuevo], "usuarios": n, "solicitantes": [...], "nuevo": bool}
    "nuevo" indica que el incidente se forma ahora (para avisar a guardia una sola vez).
    """
    umbral = int(os.environ.get("MASIVO_UMBRAL", "3"))
    ventana = int(os.environ.get("MASIVO_VENTANA_MIN", "15"))
    if umbral < 2:
        return None

    ahora = ahora or datetime.now(timezone.utc)
    desde = (ahora - timedelta(minutes=ventana)).strftime("%Y-%m-%dT%H:%M:%SZ")
    claves = palabras_clave(texto_original if texto_original is not None else str(nuevo.get("descripcion", "")))
    if not claves:
        return None

    similares = [
        t
        for t in existentes
        if t.get("id") != nuevo.get("id")
        and t.get("estado") != "resuelto"
        and str(t.get("creado_en", "")) >= desde
        and _parecidos(nuevo, t, claves)
    ]
    usuarios = {_quien(t) for t in similares}
    usuarios.add(_quien(nuevo))
    if len(usuarios) < umbral:
        return None

    previos = [t["incidente_masivo"] for t in similares if isinstance(t.get("incidente_masivo"), dict)]
    if previos:
        # Se suma al incidente ya abierto sin perder los tickets ni las personas que ya
        # tenía, aunque algunos hayan salido de la ventana de tiempo.
        base = max(previos, key=lambda i: len(i.get("tickets", [])))
        ids = list(dict.fromkeys(list(base.get("tickets", [])) + [t["id"] for t in similares] + [nuevo["id"]]))
        todos = set(base.get("solicitantes", [])) | usuarios
        return {
            "id": base["id"],
            "tickets": ids,
            "usuarios": max(len(todos), int(base.get("usuarios", 0))),
            "solicitantes": sorted(todos),
            "nuevo": False,
        }

    primero = min(similares, key=lambda t: str(t.get("creado_en", "")))
    ids = [t["id"] for t in sorted(similares, key=lambda t: str(t.get("creado_en", "")))] + [nuevo["id"]]
    return {
        "id": "INC-" + str(primero["id"]).split("-")[-1],
        "tickets": ids,
        "usuarios": len(usuarios),
        "solicitantes": sorted(usuarios),
        "nuevo": True,
    }


def regla_incidente(incidente: Dict[str, Any], prioridad_previa: str) -> Dict[str, Any]:
    ventana = int(os.environ.get("MASIVO_VENTANA_MIN", "15"))
    return {
        "id": ID_REGLA,
        "nombre": "Incidente masivo detectado por agrupación",
        "prioridad_minima": "critica",
        "motivo": (
            f"{incidente['usuarios']} usuarios distintos reportaron un problema parecido en menos de "
            f"{ventana} minutos ({incidente['id']}). Se eleva a CRÍTICA como posible incidente masivo."
        ),
        "modifico_prioridad": prioridad_previa != "critica",
        "prioridad_ia_original": prioridad_previa,
    }
