import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rules_engine import evaluar_reglas, listar_catalogo_reglas


class TestMotorReglasDeterministas(unittest.TestCase):
    def test_ransomware_eleva_prioridad_aunque_ia_diga_baja(self) -> None:
        res = evaluar_reglas(
            descripcion="Mis archivos quedaron cifrados con extensión rara y piden un rescate en bitcoin",
            prioridad_ia="baja",
            categoria_ia="equipos",
        )
        self.assertEqual(res["prioridad_final"], "critica")
        self.assertEqual(res["categoria_final"], "seguridad")
        self.assertIsNotNone(res["regla_activada"])
        self.assertEqual(res["regla_activada"]["id"], "SEC-RANSOMWARE")
        self.assertTrue(res["regla_activada"]["modifico_prioridad"])

    def test_toda_la_oficina_eleva_a_critica(self) -> None:
        res = evaluar_reglas(
            descripcion="Se fue el Wi-Fi en toda la oficina del piso 3 y nadie puede trabajar",
            prioridad_ia="media",
            categoria_ia="red",
        )
        self.assertEqual(res["prioridad_final"], "critica")
        self.assertEqual(res["categoria_final"], "red")
        self.assertEqual(res["regla_activada"]["id"], "INF-IMPACTO-MASIVO")
        self.assertTrue(res["regla_activada"]["modifico_prioridad"])

    def test_phishing_con_clic_eleva_a_critica(self) -> None:
        res = evaluar_reglas(
            descripcion="Me llegó un correo sospechoso de soporte, hice clic y puse mi contraseña",
            prioridad_ia="media",
            categoria_ia="correo",
        )
        self.assertEqual(res["prioridad_final"], "critica")
        self.assertEqual(res["categoria_final"], "seguridad")
        self.assertEqual(res["regla_activada"]["id"], "SEC-PHISHING-COMPROMISO")

    def test_phishing_sin_clic_garantiza_alta(self) -> None:
        res = evaluar_reglas(
            descripcion="Recibí un correo falso con un enlace sospechoso de phishing, no lo abrí",
            prioridad_ia="baja",
            categoria_ia="correo",
        )
        self.assertEqual(res["prioridad_final"], "alta")
        self.assertEqual(res["categoria_final"], "seguridad")
        self.assertEqual(res["regla_activada"]["id"], "SEC-PHISHING")
        self.assertTrue(res["regla_activada"]["modifico_prioridad"])

    def test_cuenta_bloqueada_garantiza_alta(self) -> None:
        res = evaluar_reglas(
            descripcion="Hola, mi cuenta está bloqueada y no me deja entrar al sistema",
            prioridad_ia="baja",
            categoria_ia="equipos",
        )
        self.assertEqual(res["prioridad_final"], "alta")
        self.assertEqual(res["categoria_final"], "cuentas")
        self.assertEqual(res["regla_activada"]["id"], "ACC-CUENTA-BLOQUEADA")

    def test_ticket_comun_respeta_decision_ia(self) -> None:
        res = evaluar_reglas(
            descripcion="Necesito cambiar el tamaño de letra en mi firma de Outlook",
            prioridad_ia="baja",
            categoria_ia="correo",
        )
        self.assertEqual(res["prioridad_final"], "baja")
        self.assertEqual(res["categoria_final"], "correo")
        self.assertIsNone(res["regla_activada"])

    def test_catalogo_reglas_no_vacio(self) -> None:
        catalogo = listar_catalogo_reglas()
        self.assertGreaterEqual(len(catalogo), 6)

    def test_ejemplos_frontend_activan_reglas_esperadas(self) -> None:
        casos = [
            (
                "Todos mis archivos de Excel aparecieron cifrados con una extensión desconocida y salió una nota en pantalla pidiendo un rescate en bitcoin.",
                "SEC-RANSOMWARE",
                "critica",
            ),
            (
                "Se cayó el internet y la red interna en toda la oficina del piso 2, nadie puede conectarse al sistema central desde hace 15 minutos.",
                "INF-IMPACTO-MASIVO",
                "critica",
            ),
            (
                "Recibí un correo sospechoso diciendo que mi cuenta iba a caducar, hice clic en el enlace y puse mi contraseña corporativa.",
                "SEC-PHISHING-COMPROMISO",
                "critica",
            ),
            (
                "Cambié mi clave ayer por la tarde y hoy mi cuenta aparece bloqueada cada vez que intento iniciar sesión en Windows.",
                "ACC-CUENTA-BLOQUEADA",
                "alta",
            ),
        ]
        for texto, regla_id, prio_esperada in casos:
            res = evaluar_reglas(texto, prioridad_ia="baja", categoria_ia="equipos")
            self.assertIsNotNone(res["regla_activada"], msg=f"No activó regla: {texto}")
            self.assertEqual(res["regla_activada"]["id"], regla_id)
            self.assertEqual(res["prioridad_final"], prio_esperada)


if __name__ == "__main__":
    unittest.main()
