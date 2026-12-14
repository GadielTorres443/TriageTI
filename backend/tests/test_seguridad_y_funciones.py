import importlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
