"""
Servidor de desarrollo local para TriageTI (sin dependencias externas).

Sirve simultáneamente:
- El frontend web (`../frontend`) en http://localhost:8000
- Los endpoints de la API (`/tickets`, `/tickets/{id}`, `/rules`, `/health`)
  invocando exactamente el mismo `lambda_handler` que corre en AWS Lambda.

Uso:
    python backend/local_server.py
"""

import mimetypes
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

# Asegurar que el directorio backend esté en sys.path
BACKEND_DIR = Path(__file__).resolve().parent
FRONTEND_DIST = BACKEND_DIR.parent / "frontend" / "dist"
FRONTEND_DIR = FRONTEND_DIST if FRONTEND_DIST.is_dir() else (BACKEND_DIR.parent / "frontend")
sys.path.insert(0, str(BACKEND_DIR))

# Activar almacenamiento local por defecto si el usuario aún no configura AWS
os.environ.setdefault("USE_LOCAL_STORAGE", "true")
os.environ.setdefault("USE_LOCAL_AI", "true")

from lambda_function import lambda_handler  # noqa: E402


MAX_CUERPO_BYTES = 64 * 1024


class TriageLocalHandler(BaseHTTPRequestHandler):
    # Si un cliente anuncia más bytes de los que manda, el hilo ya no se queda colgado para siempre.
    timeout = 15

    def _error_simple(self, codigo: int, mensaje: str) -> None:
        cuerpo = ('{"error": "%s"}' % mensaje).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def _es_ruta_api(self, ruta: str) -> bool:
        return (
            ruta in ("/health", "/rules", "/tickets", "/admin/verify")
            or ruta.startswith("/tickets/")
            or ruta.startswith("/incidentes/")
            or ruta.startswith("/api/")
        )

    def _despachar_a_lambda(self) -> None:
        parsed = urlparse(self.path)
        ruta = parsed.path
        if ruta.startswith("/api/"):
            ruta = ruta[4:]

        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            self._error_simple(400, "Content-Length no valido")
            return
        if length < 0:
            self._error_simple(400, "Content-Length no valido")
            return
        if length > MAX_CUERPO_BYTES:
            self._error_simple(413, "Cuerpo demasiado grande")
            return
        try:
            cuerpo = self.rfile.read(length).decode("utf-8") if length > 0 else ""
        except UnicodeDecodeError:
            self._error_simple(400, "El cuerpo no es UTF-8 valido")
            return

        query_raw = parse_qs(parsed.query)
        query_params = {k: v[0] for k, v in query_raw.items() if v}

        evento_apigw = {
            "httpMethod": self.command,
            "path": ruta,
            "queryStringParameters": query_params or None,
            "headers": dict(self.headers),
            "body": cuerpo or None,
        }

        respuesta = lambda_handler(evento_apigw, None)
        codigo = int(respuesta.get("statusCode", 200))
        headers = respuesta.get("headers", {})
        body_bytes = str(respuesta.get("body", "")).encode("utf-8")

        try:
            self.send_response(codigo)
            for clave, valor in headers.items():
                self.send_header(clave, valor)
            self.send_header("Content-Length", str(len(body_bytes)))
            self.end_headers()
            self.wfile.write(body_bytes)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def _servir_estatico(self) -> None:
        parsed = urlparse(self.path)
        rel_path = parsed.path.lstrip("/") or "index.html"
        archivo = (FRONTEND_DIR / rel_path).resolve()

        # is_relative_to compara carpetas, no texto: con startswith, /../frontend-expert/x
        # pasaba porque "frontend-expert" empieza por "frontend".
        if not archivo.is_relative_to(FRONTEND_DIR.resolve()) or not archivo.is_file():
            archivo = (FRONTEND_DIR / "index.html").resolve()

        if not archivo.is_file():
            msg = b"Frontend aun no encontrado en /frontend"
            self.send_response(404)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(msg)))
            self.end_headers()
            self.wfile.write(msg)
            return

        tipo_mime, _ = mimetypes.guess_type(str(archivo))
        contenido = archivo.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", tipo_mime or "application/octet-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Length", str(len(contenido)))
        self.end_headers()
        self.wfile.write(contenido)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self._despachar_a_lambda()

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if self._es_ruta_api(parsed.path):
            self._despachar_a_lambda()
        else:
            self._servir_estatico()

    def do_POST(self) -> None:  # noqa: N802
        self._despachar_a_lambda()

    def do_PATCH(self) -> None:  # noqa: N802
        self._despachar_a_lambda()

    def do_PUT(self) -> None:  # noqa: N802
        self._despachar_a_lambda()


def main() -> None:
    puerto = int(os.environ.get("PORT", "8000"))
    servidor = ThreadingHTTPServer(("127.0.0.1", puerto), TriageLocalHandler)
    print(f"\n=======================================================")
    print(f"  TriageTI ejecutandose en modo local")
    print(f"  Web + API: http://localhost:{puerto}")
    print(f"  Modo IA:   {'Local (Heuristico)' if os.environ.get('USE_LOCAL_AI') == 'true' else 'Amazon Bedrock'}")
    print(f"  Presiona Ctrl+C para detener el servidor")
    print(f"=======================================================\n")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor detenido.")
        servidor.server_close()


if __name__ == "__main__":
    main()
