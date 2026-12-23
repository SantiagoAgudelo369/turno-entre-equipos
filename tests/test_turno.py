import subprocess
import sys
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
import turno as T  # noqa: E402


class Pruebas(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = Path(t.name)
        self.t = T.Turno(self.dir / "t.db")

    def test_uno_a_la_vez(self):
        self.assertEqual(self.t.pedir("casa", 100, ahora=0), 1)
        self.assertIsNone(self.t.pedir("portatil", 100, ahora=50))
        self.assertEqual(self.t.quien(ahora=50)["equipo"], "casa")

    def test_renovar_conserva_el_numero(self):
        self.t.pedir("casa", 100, ahora=0)
        self.assertEqual(self.t.pedir("casa", 100, ahora=90), 1)
        self.assertIsNone(self.t.pedir("portatil", 100, ahora=150))

    def test_vencido_pasa_al_otro_y_sube_el_numero(self):
        self.t.pedir("casa", 100, ahora=0)
        self.assertEqual(self.t.pedir("portatil", 100, ahora=101), 2)
        self.assertIsNone(self.t.pedir("casa", 100, ahora=102))

    def test_el_mismo_equipo_que_dejo_vencer_recibe_otro_numero(self):
        self.t.pedir("casa", 100, ahora=0)
        self.assertEqual(self.t.pedir("casa", 100, ahora=500), 2)

    def test_soltar_solo_el_dueno(self):
        self.t.pedir("casa", 100)
        self.assertFalse(self.t.soltar("portatil"))
        self.assertTrue(self.t.soltar("casa"))
        self.assertEqual(self.t.pedir("portatil", 100), 2)

    def test_treinta_equipos_piden_al_tiempo(self):
        with ThreadPoolExecutor(30) as ex:
            r = list(ex.map(lambda i: self.t.pedir("eq%d" % i, 100), range(30)))
        self.assertEqual([x for x in r if x is not None], [1])

    def test_correr_devuelve_lo_de_la_orden_y_suelta(self):
        self.assertEqual(T.correr(self.t, "casa", 5, [sys.executable, "-c", "raise SystemExit(3)"]), 3)
        self.assertIsNone(self.t.quien())

    def test_correr_no_arranca_si_el_turno_es_de_otro(self):
        self.t.pedir("casa", 100)
        self.assertEqual(T.correr(self.t, "portatil", 5, [sys.executable, "-c", "raise SystemExit(0)"]), 75)

    def test_si_pierde_el_turno_detiene_la_orden(self):
        def robar():
            time.sleep(0.6)
            with self.t._db() as db:
                db.execute("UPDATE turnos SET equipo='portatil', vence=?, numero=numero+1", (time.time() + 60,))
        h = threading.Thread(target=robar)
        h.start()
        t0 = time.time()
        self.assertEqual(T.correr(self.t, "casa", 30, [sys.executable, "-c", "import time; time.sleep(30)"], cada=0.3), 76)
        h.join()
        self.assertLess(time.time() - t0, 8)
        self.assertEqual(self.t.quien()["equipo"], "portatil")

    def test_consola(self):
        def c(*a):
            return subprocess.run([sys.executable, str(RAIZ / "turno.py"), *a], capture_output=True, text=True)
        f = str(self.dir / "c.db")
        self.assertEqual(c("pedir", "--archivo", f, "--equipo", "casa").returncode, 0)
        self.assertEqual(c("pedir", "--archivo", f, "--equipo", "portatil").returncode, 75)
        self.assertIn('"equipo": "casa"', c("quien", "--archivo", f).stdout)
        r = c("correr", "--archivo", f, "--equipo", "casa", "--", sys.executable, "-c", "import os; print('n', os.environ['TURNO_NUMERO'])")
        self.assertEqual(r.stdout.strip(), "n 1")


if __name__ == "__main__":
    unittest.main()
