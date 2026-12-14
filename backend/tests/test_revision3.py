"""Pruebas de la tercera revisión: autoservicio con clave, verify sin ADMIN_TOKEN,
cierre masivo que conserva notas, correo SES después de guardar y PATCH sin correos repetidos."""
import importlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

TOKEN = "clave-guardia-2026"
ADMIN = {"X-Admin-Token": TOKEN}


class TestRevision3(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["USE_LOCAL_STORAGE"] = "true"
        os.environ["USE_LOCAL_AI"] = "true"
        os.environ["LOCAL_DB_PATH"] = str(Path(self.tmp.name) / "db.json")
        os.environ["ADMIN_TOKEN"] = TOKEN
        import lambda_function

        importlib.reload(lambda_function)
        self.lf = lambda_function

    def tearDown(self) -> None:
        os.environ.pop("ADMIN_TOKEN", None)
        self.tmp.cleanup()

    def _call(self, metodo, ruta, body=None, headers=None):
        r = self.lf.lambda_handler(
            {
                "httpMethod": metodo,
                "path": ruta,
                "body": json.dumps(body) if body is not None else None,
                "headers": headers or {},
            }
        )
        return r["statusCode"], json.loads(r["body"])

    def _crear(self, descripcion, nombre="Ana", correo=None):
        body = {"descripcion": descripcion, "solicitante": nombre}
        if correo:
            body["correo_solicitante"] = correo
        codigo, cuerpo = self._call("POST", "/tickets", body)
        self.assertEqual(codigo, 201, cuerpo)
        return cuerpo["ticket"]

    # --- autoservicio -------------------------------------------------------
    def test_autoservicio_sin_clave_o_con_clave_ajena_da_404(self):
        t = self._crear("No puedo abrir Outlook, me pide iniciar sesion otra vez")
        otro = self._crear("La impresora del segundo piso no imprime nada", nombre="Luis")
        for body in (None, {}, {"clave_autoservicio": "inventada"},
                     {"clave_autoservicio": otro["clave_autoservicio"]}):
            codigo, _ = self._call("POST", f"/tickets/{t['id']}/autoservicio", body)
            self.assertIn(codigo, (400, 404), body)
        codigo, cuerpo = self._call("GET", f"/tickets/{t['id']}", headers=ADMIN)
        self.assertNotEqual(cuerpo["ticket"]["estado"], "resuelto")

    def test_autoservicio_no_cierra_criticos(self):
        t = self._crear("Mis archivos estan cifrados y piden rescate en bitcoin, es ransomware")
        self.assertEqual(t["prioridad"], "critica")
        codigo, _ = self._call(
            "POST", f"/tickets/{t['id']}/autoservicio", {"clave_autoservicio": t["clave_autoservicio"]}
        )
        self.assertEqual(codigo, 409)

    def test_autoservicio_dos_veces_da_409(self):
        t = self._crear("No puedo abrir Outlook, me pide iniciar sesion otra vez")
        body = {"clave_autoservicio": t["clave_autoservicio"]}
        self.assertEqual(self._call("POST", f"/tickets/{t['id']}/autoservicio", body)[0], 200)
        self.assertEqual(self._call("POST", f"/tickets/{t['id']}/autoservicio", body)[0], 409)

    def test_consultas_publicas_no_devuelven_la_clave(self):
        t = self._crear("No puedo abrir Outlook, me pide iniciar sesion", correo="ana@empresa.com")
        _, est = self._call("GET", f"/tickets/{t['id']}/estado")
        self.assertNotIn("clave_autoservicio", est["ticket"])
        r = self.lf.lambda_handler(
            {"httpMethod": "GET", "path": "/tickets/por-correo",
             "queryStringParameters": {"correo": "ana@empresa.com"}}
        )
        self.assertNotIn("clave_autoservicio", r["body"])

    def test_clave_no_ascii_da_404_y_no_500(self):
        t = self._crear("No puedo abrir Outlook, me pide iniciar sesion otra vez")
        codigo, _ = self._call("POST", f"/tickets/{t['id']}/autoservicio", {"clave_autoservicio": "ñ"})
        self.assertEqual(codigo, 404)

    def test_token_admin_no_ascii_da_401_y_no_500(self):
        codigo, _ = self._call("GET", "/tickets", headers={"X-Admin-Token": "contraseña"})
        self.assertEqual(codigo, 401)

    def test_autoservicio_atomico_si_se_vuelve_critico_entre_lectura_y_escritura(self):
        t = self._crear("No puedo abrir Outlook, me pide iniciar sesion otra vez")
        original = self.lf.obtener_ticket_por_id

        def leer_y_cambiar(tid, *a, **k):
            leido = original(tid, *a, **k)
            datos = self.lf._leer_db_local()  # otro proceso lo une a un incidente masivo
            for x in datos:
                if x["id"] == tid:
                    x["prioridad"] = "critica"
                    x["incidente_masivo"] = {"id": "INC-X", "usuarios": 3, "tickets": [tid]}
            self.lf._escribir_db_local(datos)
            return leido

        self.lf.obtener_ticket_por_id = leer_y_cambiar
        try:
            codigo, _ = self._call(
                "POST", f"/tickets/{t['id']}/autoservicio", {"clave_autoservicio": t["clave_autoservicio"]}
            )
        finally:
            self.lf.obtener_ticket_por_id = original
        self.assertEqual(codigo, 409)
        _, cuerpo = self._call("GET", f"/tickets/{t['id']}", headers=ADMIN)
        self.assertNotEqual(cuerpo["ticket"]["estado"], "resuelto")

    def test_ninguna_respuesta_admin_devuelve_la_clave(self):
        os.environ["ADMIN_TOKEN"] = ""  # el peor caso: consola admin sin clave
        t = self._crear("No puedo abrir Outlook, me pide iniciar sesion otra vez")
        for metodo, ruta, body in (("GET", "/tickets", None), ("GET", f"/tickets/{t['id']}", None),
                                   ("PATCH", f"/tickets/{t['id']}", {"estado": "en curso"})):
            r = self.lf.lambda_handler({"httpMethod": metodo, "path": ruta,
                                        "body": json.dumps(body) if body else None})
            self.assertEqual(r["statusCode"], 200)
            self.assertNotIn("clave_autoservicio", r["body"], ruta)

    # --- /admin/verify ---------------------------------------------------------
    def test_verify_sin_admin_token_configurado_no_acepta_claves(self):
        os.environ["ADMIN_TOKEN"] = ""
        codigo, _ = self._call("POST", "/admin/verify", {"admin_token": "cualquiera"})
        self.assertEqual(codigo, 409)

    def test_verify_con_token_correcto(self):
        self.assertEqual(self._call("POST", "/admin/verify", {"admin_token": TOKEN})[0], 200)
        self.assertEqual(self._call("POST", "/admin/verify", {"admin_token": "mala"})[0], 401)

    # --- cierre masivo -----------------------------------------------------------
    def test_cierre_masivo_conserva_notas_previas(self):
        inc = None
        for nombre in ("Uno", "Dos", "Tres"):
            t = self._crear("No hay internet en toda la oficina del piso 3, se cayo la red", nombre=nombre)
            inc = (t.get("incidente_masivo") or {}).get("id") or inc
        self.assertIsNotNone(inc)
        _, lista = self._call("GET", "/tickets", headers=ADMIN)
        primero = lista["tickets"][0]["id"]
        self._call("PATCH", f"/tickets/{primero}", {"notas_tecnico": "NOTA PREVIA"}, ADMIN)
        codigo, cuerpo = self._call("POST", f"/incidentes/{inc}/resolver",
                                    {"nota_resolucion": "Switch reiniciado"}, ADMIN)
        self.assertEqual(codigo, 200)
        notas = {t["id"]: t["notas_tecnico"] for t in cuerpo["tickets"]}
        self.assertIn("NOTA PREVIA", notas[primero])
        self.assertIn("Switch reiniciado", notas[primero])

    def test_cierre_masivo_nota_contenida_en_la_previa_se_anade_igual(self):
        t = None
        inc = None
        for nombre in ("Uno", "Dos", "Tres"):
            t = self._crear("No hay internet en toda la oficina del piso 3, se cayo la red", nombre=nombre)
            inc = (t.get("incidente_masivo") or {}).get("id") or inc
        self._call("PATCH", f"/tickets/{t['id']}", {"notas_tecnico": "Reiniciado el switch pero sigue"}, ADMIN)
        _, cuerpo = self._call("POST", f"/incidentes/{inc}/resolver", {"nota_resolucion": "Reiniciado"}, ADMIN)
        nota = {x["id"]: x["notas_tecnico"] for x in cuerpo["tickets"]}[t["id"]]
        self.assertTrue(nota.endswith("\n\nReiniciado"))

    def test_cierre_masivo_respeta_limite_de_2000(self):
        inc = None
        for nombre in ("Uno", "Dos", "Tres"):
            t = self._crear("No hay internet en toda la oficina del piso 3, se cayo la red", nombre=nombre)
            inc = (t.get("incidente_masivo") or {}).get("id") or inc
        self._call("PATCH", f"/tickets/{t['id']}", {"notas_tecnico": "x" * 1990}, ADMIN)
        _, cuerpo = self._call("POST", f"/incidentes/{inc}/resolver", {"nota_resolucion": "Cerrado ok"}, ADMIN)
        for x in cuerpo["tickets"]:
            self.assertLessEqual(len(x["notas_tecnico"]), 2000)
        self.assertTrue(cuerpo["tickets"][0]["notas_tecnico"].endswith("Cerrado ok"))

    def test_cierre_masivo_dos_veces_no_repite_correos(self):
        inc = None
        for i, nombre in enumerate(("Uno", "Dos", "Tres")):
            t = self._crear("No hay internet en toda la oficina del piso 3, se cayo la red",
                            nombre=nombre, correo=f"u{i}@empresa.com")
            inc = (t.get("incidente_masivo") or {}).get("id") or inc
        llamadas = []
        original = self.lf.enviar_correo_usuario_ses
        self.lf.enviar_correo_usuario_ses = lambda tk, evento="creado", ses_client=None: (llamadas.append(tk["id"]), (True, "ok"))[1]
        try:
            c1, _ = self._call("POST", f"/incidentes/{inc}/resolver", {}, ADMIN)
            c2, _ = self._call("POST", f"/incidentes/{inc}/resolver", {}, ADMIN)
        finally:
            self.lf.enviar_correo_usuario_ses = original
        self.assertEqual(c1, 200)
        self.assertEqual(c2, 404)
        self.assertEqual(len(llamadas), len(set(llamadas)))

    # --- correo SES ----------------------------------------------------------------
    def test_correo_se_envia_despues_de_guardar(self):
        orden = []
        guardar_original = self.lf.guardar_ticket
        self.lf.guardar_ticket = lambda *a, **k: (orden.append("guardar"), guardar_original(*a, **k))
        ses = MagicMock()
        ses.send_email.side_effect = lambda **k: orden.append("correo")
        os.environ["SES_FROM_EMAIL"] = "soporte@empresa.com"
        try:
            codigo, cuerpo = self.lf.procesar_nuevo_ticket(
                {"descripcion": "No puedo abrir Outlook, me pide clave", "correo_solicitante": "ana@empresa.com"},
                ses_client=ses,
            )
        finally:
            os.environ.pop("SES_FROM_EMAIL", None)
            self.lf.guardar_ticket = guardar_original
        self.assertEqual(codigo, 201)
        self.assertEqual(orden, ["guardar", "correo"])
        _, guardado = self._call("GET", f"/tickets/{cuerpo['ticket']['id']}", headers=ADMIN)
        self.assertTrue(guardado["ticket"]["correo_usuario_enviado"])

    def test_correo_falla_sin_romper_el_alta(self):
        guardar_original = self.lf.guardar_ticket
        def guardar_roto(*a, **k):
            raise RuntimeError("DynamoDB caido")
        self.lf.guardar_ticket = guardar_roto
        ses = MagicMock()
        try:
            with self.assertRaises(RuntimeError):
                self.lf.procesar_nuevo_ticket(
                    {"descripcion": "No puedo abrir Outlook, me pide clave", "correo_solicitante": "a@b.com"},
                    ses_client=ses,
                )
        finally:
            self.lf.guardar_ticket = guardar_original
        ses.send_email.assert_not_called()

    def test_patch_mismo_estado_no_reenvia_correo(self):
        t = self._crear("No puedo abrir Outlook, me pide clave", correo="ana@empresa.com")
        llamadas = []
        original = self.lf.enviar_correo_usuario_ses
        self.lf.enviar_correo_usuario_ses = lambda tk, evento="creado", ses_client=None: (llamadas.append(evento), (True, "ok"))[1]
        try:
            self._call("PATCH", f"/tickets/{t['id']}", {"estado": "en curso"}, ADMIN)
            self._call("PATCH", f"/tickets/{t['id']}", {"estado": "en curso"}, ADMIN)
        finally:
            self.lf.enviar_correo_usuario_ses = original
        self.assertEqual(llamadas, ["actualizado"])


if __name__ == "__main__":
    unittest.main()
