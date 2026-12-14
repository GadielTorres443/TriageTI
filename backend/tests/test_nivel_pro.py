"""Funciones «nivel pro»: soluciones pasadas, SLA vencido, encuesta y métricas EMF."""
import importlib
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

TOKEN = "clave-guardia-2026"
ADMIN = {"X-Admin-Token": TOKEN}


class BaseLocal(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["USE_LOCAL_STORAGE"] = "true"
        os.environ["USE_LOCAL_AI"] = "true"
        os.environ["LOCAL_DB_PATH"] = str(Path(self.tmp.name) / "db.json")
        os.environ["ADMIN_TOKEN"] = TOKEN
        import lambda_function
        import nivel_pro

        importlib.reload(nivel_pro)
        importlib.reload(lambda_function)
        self.lf, self.np = lambda_function, nivel_pro

    def tearDown(self):
        os.environ.pop("ADMIN_TOKEN", None)
        self.tmp.cleanup()

    def call(self, metodo, ruta, body=None, headers=None):
        r = self.lf.lambda_handler({"httpMethod": metodo, "path": ruta, "headers": headers or {},
                                    "body": json.dumps(body) if body is not None else None})
        return r["statusCode"], json.loads(r["body"])

    def crear(self, descripcion, nombre="Ana", correo=None):
        body = {"descripcion": descripcion, "solicitante": nombre}
        if correo:
            body["correo_solicitante"] = correo
        codigo, cuerpo = self.call("POST", "/tickets", body)
        self.assertEqual(codigo, 201, cuerpo)
        return cuerpo["ticket"]

    def editar_db(self, ticket_id, **campos):
        datos = self.lf._leer_db_local()
        for t in datos:
            if t["id"] == ticket_id:
                t.update(campos)
        self.lf._escribir_db_local(datos)


class TestSolucionesPasadas(BaseLocal):
    def test_encuentra_solucion_de_ticket_parecido_resuelto(self):
        viejo = self.crear("La VPN de la oficina no conecta, da error de autenticacion al conectar")
        self.call("PATCH", f"/tickets/{viejo['id']}",
                  {"estado": "resuelto", "notas_tecnico": "Certificado VPN caducado: reinstalado desde el portal"}, ADMIN)
        self.crear("La impresora del piso 2 atasca el papel", nombre="Luis")
        nuevo = self.crear("No conecta la VPN, error de autenticacion desde casa", nombre="Eva")
        codigo, cuerpo = self.call("GET", f"/tickets/{nuevo['id']}/similares", headers=ADMIN)
        self.assertEqual(codigo, 200)
        self.assertEqual(cuerpo["metodo"], "palabras-clave")
        self.assertEqual([s["id"] for s in cuerpo["similares"]], [viejo["id"]])
        self.assertIn("Certificado VPN", cuerpo["similares"][0]["solucion"])

    def test_no_sugiere_abiertos_ni_sin_nota_ni_a_si_mismo(self):
        a = self.crear("La VPN de la oficina no conecta, error de autenticacion")
        self.call("PATCH", f"/tickets/{a['id']}", {"estado": "resuelto"}, ADMIN)  # sin nota
        b = self.crear("La VPN de la oficina no conecta, error de autenticacion", nombre="B")
        _, cuerpo = self.call("GET", f"/tickets/{b['id']}/similares", headers=ADMIN)
        self.assertEqual(cuerpo["similares"], [])

    def test_similares_exige_admin(self):
        t = self.crear("La VPN de la oficina no conecta")
        self.assertEqual(self.call("GET", f"/tickets/{t['id']}/similares")[0], 401)

    def test_coseno_con_embeddings_y_orden(self):
        base = {"id": "N", "embedding": [1, 0, 0], "titulo_resumen": "x"}
        todos = [
            {"id": "A", "estado": "resuelto", "notas_tecnico": "a", "embedding": [0.9, 0.1, 0]},
            {"id": "B", "estado": "resuelto", "notas_tecnico": "b", "embedding": [0.7, 0.7, 0]},
            {"id": "C", "estado": "resuelto", "notas_tecnico": "c", "embedding": [0, 1, 0]},
        ]
        res = self.np.buscar_soluciones_similares(base, todos)
        self.assertEqual([r["id"] for r in res], ["A", "B"])
        self.assertEqual(res[0]["metodo"], "bedrock-titan")

    def test_embedding_con_bedrock_falso_y_fallo(self):
        cliente = MagicMock()
        cliente.invoke_model.return_value = {"body": io.BytesIO(json.dumps({"embedding": [0.123456, -0.5]}).encode())}
        os.environ["USE_LOCAL_AI"] = "false"
        try:
            vec = self.np.calcular_embedding("hola mundo", bedrock_client=cliente)
            args = json.loads(cliente.invoke_model.call_args.kwargs["body"])
            self.assertEqual(args["dimensions"], 256)
            self.assertEqual([str(x) for x in vec], ["0.1235", "-0.5"])
            cliente.invoke_model.side_effect = RuntimeError("AccessDenied")
            self.assertIsNone(self.np.calcular_embedding("hola", bedrock_client=cliente))
        finally:
            os.environ["USE_LOCAL_AI"] = "true"

    def test_el_embedding_no_sale_por_la_api(self):
        t = self.crear("La VPN no conecta")
        self.editar_db(t["id"], embedding=[0.1, 0.2])
        for ruta in ("/tickets", f"/tickets/{t['id']}"):
            r = self.lf.lambda_handler({"httpMethod": "GET", "path": ruta, "headers": ADMIN})
            self.assertNotIn("embedding", r["body"])


class TestSla(BaseLocal):
    def hace(self, minutos):
        return (datetime.now(timezone.utc) - timedelta(minutes=minutos)).strftime("%Y-%m-%dT%H:%M:%SZ")

    def test_escalado_una_sola_vez_y_solo_abiertos_fuera_de_sla(self):
        crit = self.crear("Mis archivos estan cifrados y piden rescate en bitcoin, ransomware")
        crit_curso = self.crear("Ransomware: archivos cifrados piden bitcoin", nombre="B")
        media = self.crear("La impresora del piso 2 atasca el papel", nombre="C")
        self.editar_db(crit["id"], creado_en=self.hace(20))
        self.editar_db(crit_curso["id"], creado_en=self.hace(20), estado="en curso")
        self.editar_db(media["id"], creado_en=self.hace(20), prioridad="media")
        r1 = self.lf.lambda_handler({"accion": "revisar_sla"})
        self.assertEqual(r1["escalados"], [crit["id"]])
        self.assertEqual(r1["aviso_sns"], "simulado-local")
        r2 = self.lf.lambda_handler({"accion": "revisar_sla"})
        self.assertEqual(r2["escalados"], [])
        _, cuerpo = self.call("GET", "/tickets", headers=ADMIN)
        self.assertEqual(cuerpo["resumen"]["sla_escalados_activos"], 1)

    def test_critico_reciente_no_se_escala(self):
        self.crear("Mis archivos estan cifrados y piden rescate en bitcoin, ransomware")
        self.assertEqual(self.lf.lambda_handler({"accion": "revisar_sla"})["escalados"], [])

    def test_peticion_http_no_dispara_la_revision(self):
        r = self.lf.lambda_handler({"accion": "revisar_sla", "httpMethod": "GET", "path": "/health"})
        self.assertEqual(r["statusCode"], 200)

    def test_un_solo_aviso_sns_para_varios(self):
        os.environ["USE_LOCAL_STORAGE"] = "true"
        vencidos = [
            {"id": "A", "estado": "abierto", "prioridad": "critica", "creado_en": self.hace(30), "titulo_resumen": "x"},
            {"id": "B", "estado": "abierto", "prioridad": "alta", "creado_en": self.hace(90), "titulo_resumen": "y\nz"},
            {"id": "C", "estado": "abierto", "prioridad": "alta", "creado_en": self.hace(10), "titulo_resumen": "w"},
        ]
        lista = self.np.tickets_con_sla_vencido(vencidos)
        self.assertEqual([t["id"] for t in lista], ["A", "B"])
        asunto, cuerpo = self.np.mensaje_sla(lista, "https://portal")
        self.assertIn("2 ticket(s)", asunto)
        self.assertIn("1 críticos", asunto)
        self.assertNotIn("y\nz", cuerpo)
        self.assertIn("https://portal/admin", cuerpo)


class TestEncuesta(BaseLocal):
    def test_flujo_completo_de_valoracion(self):
        t = self.crear("No puedo abrir Outlook, me pide clave", correo="ana@empresa.com")
        clave = t["clave_autoservicio"]
        ruta = f"/tickets/{t['id']}/valoracion"
        self.assertEqual(self.call("POST", ruta, {"clave": clave, "util": True})[0], 409)  # aún abierto
        self.call("PATCH", f"/tickets/{t['id']}", {"estado": "resuelto"}, ADMIN)
        self.assertEqual(self.call("POST", ruta, {"clave": "mala", "util": True})[0], 404)
        self.assertEqual(self.call("POST", ruta, {"clave": clave, "util": "si"})[0], 400)
        codigo, _ = self.call("POST", ruta, {"clave": clave, "util": False, "comentario": "Tardaron\nmucho"})
        self.assertEqual(codigo, 200)
        self.assertEqual(self.call("POST", ruta, {"clave": clave, "util": True})[0], 409)  # un solo voto
        _, cuerpo = self.call("GET", "/tickets", headers=ADMIN)
        sat = cuerpo["resumen"]["satisfaccion"]
        self.assertEqual((sat["valoraciones"], sat["negativas"], sat["porcentaje"]), (1, 1, 0))
        self.assertEqual(sat["comentarios_recientes"][0]["comentario"], "Tardaron mucho")
        _, pub = self.call("GET", f"/tickets/{t['id']}/estado")
        self.assertTrue(pub["ticket"]["valorado"])

    def test_correo_de_resuelto_lleva_la_encuesta(self):
        t = self.crear("No puedo abrir Outlook, me pide clave", correo="ana@empresa.com")
        guardado = {**self.lf.obtener_ticket_por_id(t["id"]), "estado": "resuelto"}
        ses = MagicMock()
        os.environ["SES_FROM_EMAIL"] = "soporte@empresa.com"
        os.environ["USE_LOCAL_STORAGE"] = "true"
        try:
            self.lf.enviar_correo_usuario_ses(guardado, evento="actualizado", ses_client=ses)
        finally:
            os.environ.pop("SES_FROM_EMAIL", None)
        msg = ses.send_email.call_args.kwargs["Message"]
        self.assertIn(f"#valorar={t['id']}&clave={t['clave_autoservicio']}&v=si", msg["Body"]["Text"]["Data"])
        self.assertIn("&amp;v=no", msg["Body"]["Html"]["Data"])
        # el correo de alta NO lleva encuesta
        ses2 = MagicMock()
        os.environ["SES_FROM_EMAIL"] = "soporte@empresa.com"
        try:
            self.lf.enviar_correo_usuario_ses(self.lf.obtener_ticket_por_id(t["id"]), evento="creado", ses_client=ses2)
        finally:
            os.environ.pop("SES_FROM_EMAIL", None)
        self.assertNotIn("valorar=", ses2.send_email.call_args.kwargs["Message"]["Body"]["Text"]["Data"])


class TestMetricasEmf(BaseLocal):
    def test_linea_emf_valida(self):
        os.environ["EMF_FORZAR"] = "1"
        salida = io.StringIO()
        try:
            with redirect_stdout(salida):
                self.crear("Mis archivos estan cifrados y piden rescate en bitcoin, ransomware")
        finally:
            os.environ.pop("EMF_FORZAR", None)
        linea = json.loads(salida.getvalue().strip().splitlines()[-1])
        meta = linea["_aws"]["CloudWatchMetrics"][0]
        self.assertEqual(meta["Namespace"], "TriageTI")
        self.assertIn(["Prioridad"], meta["Dimensions"])
        self.assertEqual(linea["Prioridad"], "critica")
        self.assertEqual(linea["TicketsCreados"], 1)
        for m in meta["Metrics"]:
            self.assertIn(m["Name"], linea)

    def test_fuente_ia_contingencia_no_cuenta_como_bedrock(self):
        os.environ["EMF_FORZAR"] = "1"
        salida = io.StringIO()
        try:
            with redirect_stdout(salida):
                self.np.metricas_alta({"fuente_ia": "heuristica-respaldo (contingencia-bedrock)"}, 10)
                self.np.metricas_alta({"fuente_ia": "amazon-bedrock"}, 10)
        finally:
            os.environ.pop("EMF_FORZAR", None)
        fuentes = [json.loads(l)["FuenteIA"] for l in salida.getvalue().strip().splitlines()]
        self.assertEqual(fuentes, ["heuristica", "bedrock"])

    def test_fuera_de_lambda_no_imprime(self):
        salida = io.StringIO()
        with redirect_stdout(salida):
            self.np.emitir_metricas({"X": (1, "Count")})
        self.assertEqual(salida.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
