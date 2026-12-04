import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import organizar
from organizador.escaneo import resolve_folder
from organizador.protecciones import ProtectedError, Protections, check_folder, system_protections


class CheckTests(unittest.TestCase):
    """Estas pruebas solo consultan carpetas. Ninguna lista ni mueve archivos."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        for name in ("a/cerrada/dentro", "a/cerrada/abierta/x", "exacta/dentro", "libre", "cerradas"):
            (self.base / name).mkdir(parents=True)
        self.protections = Protections(
            closed=(self.base / "a/cerrada", self.base / "no-existe"),
            exact=(self.base / "exacta",),
            open=(self.base / "a/cerrada/abierta", Path(tempfile.gettempdir())))

    def allowed(self, name, protections=None):
        try:
            check_folder(self.base / name, protections or self.protections)
            return True
        except ProtectedError:
            return False

    def test_permite_una_carpeta_comun(self):
        self.assertTrue(self.allowed("libre"))
        self.assertTrue(self.allowed("cerradas"))

    def test_una_carpeta_cerrada_protege_lo_que_contiene(self):
        strict = Protections(closed=self.protections.closed, open=(self.base / "a/cerrada/abierta",))
        self.assertFalse(self.allowed("a/cerrada", strict))
        self.assertFalse(self.allowed("a/cerrada/dentro", strict))

    def test_lo_que_esta_dentro_de_una_abierta_se_permite(self):
        strict = Protections(closed=self.protections.closed, open=(self.base / "a/cerrada/abierta",))
        self.assertTrue(self.allowed("a/cerrada/abierta/x", strict))
        self.assertFalse(self.allowed("a/cerrada/abierta", strict))

    def test_una_carpeta_exacta_no_protege_lo_que_contiene(self):
        self.assertFalse(self.allowed("exacta"))
        self.assertTrue(self.allowed("exacta/dentro"))

    def test_rechaza_las_que_contienen_una_protegida(self):
        self.assertFalse(self.allowed("a"))
        self.assertFalse(self.allowed("."))

    def test_rechaza_lo_que_esta_en_una_carpeta_oculta(self):
        (self.base / ".secreta" / "x").mkdir(parents=True)
        strict = Protections()
        self.assertFalse(self.allowed(".secreta", strict))
        self.assertFalse(self.allowed(".secreta/x", strict))

    def test_manda_la_carpeta_marcada_mas_cercana(self):
        strict = Protections(closed=(self.base / "a/cerrada/abierta/x",), open=(self.base / "a/cerrada/abierta",))
        self.assertFalse(self.allowed("a/cerrada/abierta/x", strict))

    def test_rechaza_las_que_contienen_una_exacta(self):
        strict = Protections(exact=(self.base / "a/cerrada/dentro",))
        self.assertFalse(self.allowed("a", strict))

    def test_una_carpeta_abierta_permite_lo_oculto(self):
        (self.base / ".secreta" / "x" / "y").mkdir(parents=True)
        self.assertTrue(self.allowed(".secreta/x/y", Protections(open=(self.base / ".secreta/x",))))

    @unittest.skipUnless(sys.platform == "win32", "la ruta extendida es de Windows")
    def test_reconoce_la_carpeta_escrita_de_otra_forma(self):
        folder = resolve_folder(Path("\\\\?\\" + str(self.base / "exacta")))
        with self.assertRaises(ProtectedError):
            check_folder(folder, self.protections)

    def test_rechaza_un_punto_de_montaje(self):
        with mock.patch("os.path.ismount", return_value=True), self.assertRaisesRegex(ProtectedError, "raíz"):
            check_folder(self.base / "libre", Protections())


class SystemTests(unittest.TestCase):
    def setUp(self):
        self.protections = system_protections(organizar.PROJECT)

    def refuse(self, path):
        with self.subTest(carpeta=str(path)), self.assertRaises(ProtectedError):
            check_folder(resolve_folder(Path(path)), self.protections)

    def test_se_niega_en_la_raiz_la_carpeta_personal_y_el_proyecto(self):
        for path in (Path.cwd().anchor, Path.home(), Path.home().parent, organizar.PROJECT, organizar.PROJECT.parent,
                     organizar.PROJECT / "organizador", organizar.PROJECT / "tests", tempfile.gettempdir()):
            self.refuse(path)

    @unittest.skipUnless(sys.platform == "win32", "carpetas de Windows")
    def test_se_niega_en_las_carpetas_de_windows(self):
        root = os.environ["SystemRoot"]
        for path in (root, f"{root}\\System32", os.environ["ProgramFiles"], os.environ["ProgramFiles(x86)"],
                     os.environ["ProgramData"], Path.home() / "AppData", Path.home() / "AppData" / "Roaming",
                     "\\\\?\\" + root):
            self.refuse(path)

    @unittest.skipIf(sys.platform == "win32", "carpetas de Linux")
    def test_se_niega_en_las_carpetas_de_linux(self):
        for path in ("/etc", "/usr", "/usr/bin", "/var", "/proc", "/dev"):
            self.refuse(path)

    def test_incluye_la_carpeta_personal_el_proyecto_y_la_temporal(self):
        for path in (Path.home(), organizar.PROJECT, Path(tempfile.gettempdir())):
            self.assertIn(path, self.protections.exact)

    def test_permite_una_carpeta_dentro_de_la_temporal(self):
        with tempfile.TemporaryDirectory() as name:
            check_folder(Path(name).resolve(), self.protections)


if __name__ == "__main__":
    unittest.main()
