import importlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


class TestSeguridadYFuncionesNuevas(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_file = Path(self.tmp_dir.name) / "tickets_sec.json"
        os.environ["USE_LOCAL_STORAGE"] = "true"
        os.environ["USE_LOCAL_AI"] = "true"
        os.environ["LOCAL_DB_PATH"] = str(self.db_file)
        os.environ["ADMIN_TOKEN"] = "clave-guardia-2026"

        import lambda_function

        importlib.reload(lambda_function)
        self.lf = lambda_function

    def tearDown(self) -> None:
        os.environ.pop("ADMIN_TOKEN", None)
        self.tmp_dir.cleanup()

    def test_proteccion_admin_token_en_endpoints_privados(self) -> None:
        # 1. /health es público y reporta admin_protegido=True
        r_health = self.lf.lambda_handler({"httpMethod": "GET", "path": "/health"})
        self.assertEqual(r_health["statusCode"], 200)
        self.assertTrue(json.loads(r_health["body"])["admin_protegido"])

        # 2. POST /tickets es público (portal de empleados)
        r_create = self.lf.lambda_handler(
            {
                "httpMethod": "POST",
                "path": "/tickets",
                "body": json.dumps(
                    {
                        "solicitante": "Ana Torres",
                        "descripcion": "No puedo entrar a mi correo corporativo desde esta mañana",
                    }
                ),
            }
        )
        self.assertEqual(r_create["statusCode"], 201)
        ticket_id = json.loads(r_create["body"])["ticket"]["id"]

        # 3. GET /tickets, GET /tickets/{id}, PATCH /tickets/{id} y POST /admin/verify requieren token
        for metodo, ruta, body in [
            ("GET", "/tickets", None),
            ("GET", f"/tickets/{ticket_id}", None),
            ("PATCH", f"/tickets/{ticket_id}", json.dumps({"estado": "en curso"})),
            ("POST", "/admin/verify", None),
        ]:
            r_sin = self.lf.lambda_handler({"httpMethod": metodo, "path": ruta, "body": body})
            self.assertEqual(r_sin["statusCode"], 401, msg=f"{metodo} {ruta} sin token")
            r_mal = self.lf.lambda_handler(
                {
                    "httpMethod": metodo,
                    "path": ruta,
                    "body": body,
                    "headers": {"X-Admin-Token": "clave-incorrecta"},
                }
            )
            self.assertEqual(r_mal["statusCode"], 401, msg=f"{metodo} {ruta} token malo")

        # 4. Con X-Admin-Token válido, todos responden 200
        headers_ok = {"x-admin-token": "clave-guardia-2026"}
        self.assertEqual(
            self.lf.lambda_handler(
                {"httpMethod": "POST", "path": "/admin/verify", "headers": headers_ok}
            )["statusCode"],
            200,
        )
        self.assertEqual(
            self.lf.lambda_handler(
                {"httpMethod": "GET", "path": "/tickets", "headers": headers_ok}
            )["statusCode"],
            200,
        )
        self.assertEqual(
            self.lf.lambda_handler(
                {"httpMethod": "GET", "path": f"/tickets/{ticket_id}", "headers": headers_ok}
            )["statusCode"],
            200,
        )

    def test_consulta_publica_estado_no_filtra_datos_internos(self) -> None:
        headers_ok = {"X-Admin-Token": "clave-guardia-2026"}
        r_create = self.lf.lambda_handler(
            {
                "httpMethod": "POST",
                "path": "/tickets",
                "body": json.dumps(
                    {
                        "solicitante": "Pedro Ruiz",
                        "descripcion": "Se cayó la VPN en mi laptop al intentar trabajar desde casa",
                    }
                ),
            }
        )
        ticket_id = json.loads(r_create["body"])["ticket"]["id"]

        # El técnico guarda una nota interna y cambia el estado
        r_patch = self.lf.lambda_handler(
            {
                "httpMethod": "PATCH",
                "path": f"/tickets/{ticket_id}",
                "headers": headers_ok,
                "body": json.dumps(
                    {
                        "estado": "en curso",
                        "notas_tecnico": "Reiniciando túnel IPsec en firewall interno",
                    }
                ),
            }
        )
        self.assertEqual(r_patch["statusCode"], 200)
        actualizado = json.loads(r_patch["body"])["ticket"]
        self.assertEqual(actualizado["estado"], "en curso")
        self.assertEqual(
            actualizado["notas_tecnico"],
            "Reiniciando túnel IPsec en firewall interno",
        )

        # El usuario consulta GET /tickets/{id}/estado SIN token
        r_pub = self.lf.lambda_handler(
            {"httpMethod": "GET", "path": f"/tickets/{ticket_id}/estado"}
        )
        self.assertEqual(r_pub["statusCode"], 200)
        pub = json.loads(r_pub["body"])["ticket"]
        self.assertEqual(pub["id"], ticket_id)
        self.assertEqual(pub["estado"], "en curso")
        self.assertIn("pasos_usuario", pub)
        self.assertNotIn("pasos_tecnico", pub)
        self.assertNotIn("comandos_sugeridos", pub)
        self.assertNotIn("notas_tecnico", pub)
        self.assertNotIn("solicitante", pub)

    def test_validacion_notas_tecnico(self) -> None:
        headers_ok = {"Authorization": "Bearer clave-guardia-2026"}
        r_create = self.lf.lambda_handler(
            {
                "httpMethod": "POST",
                "path": "/tickets",
                "body": json.dumps({"descripcion": "Mi impresora de red no aparece en Windows"}),
            }
        )
        ticket_id = json.loads(r_create["body"])["ticket"]["id"]

        # Nota demasiado larga -> 400
        r_larga = self.lf.lambda_handler(
            {
                "httpMethod": "PATCH",
                "path": f"/tickets/{ticket_id}",
                "headers": headers_ok,
                "body": json.dumps({"notas_tecnico": "x" * 2001}),
            }
        )
        self.assertEqual(r_larga["statusCode"], 400)

        # Solo notas sin estado -> 200
        r_solo_nota = self.lf.lambda_handler(
            {
                "httpMethod": "PATCH",
                "path": f"/tickets/{ticket_id}",
                "headers": headers_ok,
                "body": json.dumps({"notas_tecnico": "Driver reinstalado correctamente"}),
            }
        )
        self.assertEqual(r_solo_nota["statusCode"], 200)
        self.assertEqual(
            json.loads(r_solo_nota["body"])["ticket"]["notas_tecnico"],
            "Driver reinstalado correctamente",
        )

    def test_autoservicio_cierra_ticket_sin_token_admin(self) -> None:
        r_create = self.lf.lambda_handler(
            {
                "httpMethod": "POST",
                "path": "/tickets",
                "body": json.dumps(
                    {
                        "solicitante": "Lucía Mena",
                        "descripcion": "No puedo abrir Outlook y me pide volver a iniciar sesión",
                    }
                ),
            }
        )
        creado = json.loads(r_create["body"])["ticket"]
        ticket_id = creado["id"]
        self.assertTrue(creado["clave_autoservicio"])

        r_auto = self.lf.lambda_handler(
            {
                "httpMethod": "POST",
                "path": f"/tickets/{ticket_id}/autoservicio",
                "body": json.dumps({"clave_autoservicio": creado["clave_autoservicio"]}),
            }
        )
        self.assertEqual(r_auto["statusCode"], 200)
        cuerpo = json.loads(r_auto["body"])["ticket"]
        self.assertEqual(cuerpo["estado"], "resuelto")
        self.assertTrue(cuerpo["resuelto_por_usuario"])

        r_pub = self.lf.lambda_handler(
            {"httpMethod": "GET", "path": f"/tickets/{ticket_id}/estado"}
        )
        self.assertTrue(json.loads(r_pub["body"])["ticket"]["resuelto_por_usuario"])

    def test_resolucion_masiva_de_incidente_protegida(self) -> None:
        headers_ok = {"X-Admin-Token": "clave-guardia-2026"}
        incidente_id = None
        for nombre in ("Usuario Uno", "Usuario Dos", "Usuario Tres"):
            r = self.lf.lambda_handler(
                {
                    "httpMethod": "POST",
                    "path": "/tickets",
                    "body": json.dumps(
                        {
                            "solicitante": nombre,
                            "descripcion": "No funciona el acceso a la VPN corporativa desde casa",
                        }
                    ),
                }
            )
            self.assertEqual(r["statusCode"], 201)
            inc = json.loads(r["body"])["ticket"].get("incidente_masivo")
            if inc:
                incidente_id = inc["id"]

        self.assertIsNotNone(incidente_id)

        # Sin token -> 401
        r_401 = self.lf.lambda_handler(
            {
                "httpMethod": "POST",
                "path": f"/incidentes/{incidente_id}/resolver",
                "body": json.dumps({"nota_resolucion": "VPN restaurada"}),
            }
        )
        self.assertEqual(r_401["statusCode"], 401)

        # Con token -> resuelve los 3 tickets en bloque
        r_ok = self.lf.lambda_handler(
            {
                "httpMethod": "POST",
                "path": f"/incidentes/{incidente_id}/resolver",
                "headers": headers_ok,
                "body": json.dumps({"nota_resolucion": "Túnel VPN restaurado en firewall"}),
            }
        )
        self.assertEqual(r_ok["statusCode"], 200)
        res = json.loads(r_ok["body"])
        self.assertEqual(res["resueltos"], 3)
        self.assertTrue(all(t["estado"] == "resuelto" for t in res["tickets"]))

    def test_admin_token_sin_cabeceras_cors_extra(self) -> None:
        # Verifica compatibilidad CORS Simple Request (query param y JSON body)
        r_verify = self.lf.lambda_handler(
            {
                "httpMethod": "POST",
                "path": "/admin/verify",
                "body": json.dumps({"admin_token": "clave-guardia-2026"}),
            }
        )
        self.assertEqual(r_verify["statusCode"], 200)

        r_list = self.lf.lambda_handler(
            {
                "httpMethod": "GET",
                "path": "/tickets",
                "queryStringParameters": {"admin_token": "clave-guardia-2026"},
            }
        )
        self.assertEqual(r_list["statusCode"], 200)

    def test_correo_usuario_ses_y_consulta_por_correo(self) -> None:
        # 1. Correo inválido -> 400
        r_bad = self.lf.lambda_handler(
            {
                "httpMethod": "POST",
                "path": "/tickets",
                "body": json.dumps(
                    {
                        "solicitante": "Laura",
                        "correo_solicitante": "no-es-un-correo",
                        "descripcion": "No puedo entrar al correo corporativo",
                    }
                ),
            }
        )
        self.assertEqual(r_bad["statusCode"], 400)

        # 2. Crear ticket con correo válido + mock de Amazon SES
        os.environ["SES_FROM_EMAIL"] = "soporte@empresa.com"
        try:
            mock_ses = MagicMock()
            codigo, resp = self.lf.procesar_nuevo_ticket(
                {
                    "solicitante": "Laura Méndez",
                    "correo_solicitante": "Laura.Mendez@Empresa.com",
                    "descripcion": "Mi cuenta aparece bloqueada al iniciar sesión en Windows",
                },
                ses_client=mock_ses,
            )
            self.assertEqual(codigo, 201)
            ticket_laura = resp["ticket"]
            self.assertEqual(ticket_laura["correo_solicitante"], "laura.mendez@empresa.com")
            self.assertTrue(ticket_laura["correo_usuario_enviado"])
            mock_ses.send_email.assert_called_once()
            llamada = mock_ses.send_email.call_args.kwargs
            self.assertEqual(llamada["Destination"]["ToAddresses"], ["laura.mendez@empresa.com"])
            self.assertIn(ticket_laura["id"], llamada["Message"]["Subject"]["Data"])
        finally:
            os.environ.pop("SES_FROM_EMAIL", None)

        # 3. Crear otro ticket de otro usuario para asegurar aislamiento
        self.lf.lambda_handler(
            {
                "httpMethod": "POST",
                "path": "/tickets",
                "body": json.dumps(
                    {
                        "solicitante": "Otro Usuario",
                        "correo_solicitante": "otro@empresa.com",
                        "descripcion": "La impresora del piso 1 no imprime desde hoy",
                    }
                ),
            }
        )

        # 4. Consultar GET /tickets/por-correo sin token admin
        r_consulta = self.lf.lambda_handler(
            {
                "httpMethod": "GET",
                "path": "/tickets/por-correo",
                "queryStringParameters": {"correo": "LAURA.MENDEZ@empresa.com"},
            }
        )
        self.assertEqual(r_consulta["statusCode"], 200)
        cuerpo = json.loads(r_consulta["body"])
        self.assertEqual(len(cuerpo["tickets"]), 1)
        self.assertEqual(cuerpo["tickets"][0]["id"], ticket_laura["id"])
        self.assertNotIn("comandos_sugeridos", cuerpo["tickets"][0])
        self.assertNotIn("notas_tecnico", cuerpo["tickets"][0])


if __name__ == "__main__":
    unittest.main()
