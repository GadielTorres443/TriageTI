import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


class TestLambdaHandler(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_file = Path(self.tmp_dir.name) / "tickets_test.json"
        os.environ["USE_LOCAL_STORAGE"] = "true"
        os.environ["USE_LOCAL_AI"] = "true"
        os.environ["LOCAL_DB_PATH"] = str(self.db_file)

        import importlib
        import lambda_function

        importlib.reload(lambda_function)
        self.lf = lambda_function

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_flujo_completo_cola_priorizada_y_estados(self) -> None:
        # 1. Crear ticket de prioridad baja
        r1 = self.lf.lambda_handler(
            {
                "httpMethod": "POST",
                "path": "/tickets",
                "body": json.dumps(
                    {
                        "solicitante": "Carlos Pérez",
                        "descripcion": "Quiero configurar mi firma de correo en Outlook cuando tengan tiempo",
                    }
                ),
            }
        )
        self.assertEqual(r1["statusCode"], 201)
        t_bajo = json.loads(r1["body"])["ticket"]
        self.assertEqual(t_bajo["prioridad"], "baja")

        # 2. Crear ticket crítico que activa regla INF-IMPACTO-MASIVO
        r2 = self.lf.lambda_handler(
            {
                "httpMethod": "POST",
                "path": "/tickets",
                "body": json.dumps(
                    {
                        "solicitante": "Laura Gómez",
                        "descripcion": "No hay internet en toda la oficina y nadie puede trabajar",
                    }
                ),
            }
        )
        self.assertEqual(r2["statusCode"], 201)
        t_critico = json.loads(r2["body"])["ticket"]
        self.assertEqual(t_critico["prioridad"], "critica")
        self.assertIsNotNone(t_critico["regla_activada"])
        self.assertEqual(t_critico["regla_activada"]["id"], "INF-IMPACTO-MASIVO")

        # 3. Verificar que GET /tickets devuelva primero el crítico
        r_lista = self.lf.lambda_handler({"httpMethod": "GET", "path": "/tickets"})
        self.assertEqual(r_lista["statusCode"], 200)
        cuerpo_lista = json.loads(r_lista["body"])
        self.assertEqual(cuerpo_lista["resumen"]["total"], 2)
        self.assertEqual(cuerpo_lista["tickets"][0]["id"], t_critico["id"])

        # 4. Consultar ticket individual GET /tickets/{id}
        r_get_uno = self.lf.lambda_handler(
            {"httpMethod": "GET", "path": f"/tickets/{t_critico['id']}"}
        )
        self.assertEqual(r_get_uno["statusCode"], 200)
        self.assertEqual(json.loads(r_get_uno["body"])["ticket"]["id"], t_critico["id"])

        # 5. Actualizar estado a 'en curso'
        r_patch = self.lf.lambda_handler(
            {
                "httpMethod": "PATCH",
                "path": f"/tickets/{t_critico['id']}",
                "body": json.dumps({"estado": "en curso"}),
            }
        )
        self.assertEqual(r_patch["statusCode"], 200)
        self.assertEqual(json.loads(r_patch["body"])["ticket"]["estado"], "en curso")

    def test_envio_sns_en_ticket_critico_con_mock_aws(self) -> None:
        os.environ["USE_LOCAL_STORAGE"] = "false"
        os.environ["SNS_TOPIC_ARN"] = "arn:aws:sns:us-east-1:123456789012:TriageTI-Criticos"

        mock_bedrock = MagicMock()
        # Simulamos que la IA se equivoca y dice prioridad "baja", pero la regla de ransomware la sube a "critica"
        mock_bedrock.converse.return_value = {
            "output": {
                "message": {
                    "content": [
                        {
                            "text": json.dumps(
                                {
                                    "titulo_resumen": "Archivos extraños en PC",
                                    "categoria": "equipos",
                                    "prioridad_ia": "baja",
                                    "explicacion_prioridad": "Parece un problema menor de archivos.",
                                    "mensaje_usuario": "Revisaremos tu equipo.",
                                    "pasos_usuario": ["Desconecta la red inmediatamente."],
                                    "pasos_tecnico": ["Aislar equipo."],
                                    "comandos_sugeridos": [
                                        {"descripcion": "Aislar red", "comando": "ipconfig /release"}
                                    ],
                                    "tiempo_estimado": "45 min",
                                }
                            )
                        }
                    ]
                }
            }
        }
        os.environ["USE_LOCAL_AI"] = "false"

        mock_ddb = MagicMock()
        mock_sns = MagicMock()

        codigo, resp = self.lf.procesar_nuevo_ticket(
            {"descripcion": "Apareció una nota de ransomware y mis archivos están cifrados"},
            bedrock_client=mock_bedrock,
            dynamodb_resource=mock_ddb,
            sns_client=mock_sns,
        )

        self.assertEqual(codigo, 201)
        ticket = resp["ticket"]
        self.assertEqual(ticket["prioridad_ia"], "baja")
        self.assertEqual(ticket["prioridad"], "critica")
        self.assertTrue(ticket["regla_activada"]["modifico_prioridad"])
        self.assertTrue(ticket["alerta_sns_enviada"])
        mock_sns.publish.assert_called_once()
        mock_ddb.Table.return_value.put_item.assert_called_once()


if __name__ == "__main__":
    unittest.main()
