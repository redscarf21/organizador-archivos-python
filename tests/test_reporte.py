import csv
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from organizador.escaneo import Step
from organizador.movimiento import Result
from organizador.reporte import COLUMNS, Report, ReportError, default_path, log_path, safe_cell


class ReportTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.path = self.folder / "salida.csv"

    def result(self, name="foto.jpg", **options):
        return Result(Step(Path("origen") / name, Path("destino") / name), Path("destino") / name, **options)

    def read(self):
        with open(self.path, encoding="utf-8-sig", newline="") as file:
            return list(csv.reader(file))

    def test_una_fila_por_archivo_con_las_columnas_definidas(self):
        self.assertEqual(COLUMNS, ["archivo", "origen", "destino", "accion", "resultado"])
        with Report(self.path) as report:
            report.add(self.result(moved=True))
            report.add(self.result(moved=False, error="Permiso denegado"))
        self.assertEqual(self.read(), [
            COLUMNS,
            ["foto.jpg", str(Path("origen/foto.jpg")), str(Path("destino/foto.jpg")), "MOVIDO", "OK"],
            ["foto.jpg", str(Path("origen/foto.jpg")), str(Path("destino/foto.jpg")), "SIMULADO", "ERROR: Permiso denegado"]])

    def test_conserva_comas_comillas_saltos_y_unicode(self):
        name = 'a, "b" 日本\nñ.jpg'
        with Report(self.path) as report:
            report.add(self.result(name, moved=True))
        self.assertEqual(self.read()[1][0], name)
        self.assertTrue(self.path.read_bytes().startswith(b"\xef\xbb\xbf"))

    def test_un_nombre_que_no_se_puede_codificar_no_lo_detiene(self):
        with Report(self.path) as report:
            report.add(self.result("a\udcff.jpg", moved=True))
        self.assertEqual(self.read()[1][0], "a\\udcff.jpg")
        self.assertIn("a\\udcff.jpg", log_path(self.path).read_text(encoding="utf-8"))

    def test_las_formulas_quedan_como_texto(self):
        for text in ("=1+1", "+1", "-1", "@x", "\tx", "\rx"):
            self.assertEqual(safe_cell(text), "'" + text)
        for text in ("foto=1.jpg", "a-b", "", "1"):
            self.assertEqual(safe_cell(text), text)
        with Report(self.path) as report:
            report.add(self.result("=cmd.csv", moved=True))
        self.assertEqual(self.read()[1][0], "'=cmd.csv")

    def test_cada_fila_se_escribe_al_momento(self):
        with Report(self.path) as report:
            report.add(self.result(moved=True))
            self.assertEqual(len(self.read()), 2)

    def test_no_sobrescribe_un_reporte_ni_un_registro(self):
        self.path.write_text("anterior")
        with self.assertRaisesRegex(ReportError, "Ya existe"):
            Report(self.path)
        self.assertEqual(self.path.read_text(), "anterior")
        self.path.unlink()
        log_path(self.path).write_text("registro")
        with self.assertRaisesRegex(ReportError, "Ya existe"):
            Report(self.path)
        self.assertEqual([path.name for path in self.folder.iterdir()], ["salida.csv.log"])

    def test_avisa_si_no_puede_escribir(self):
        with Report(self.path) as report:
            report.writer = mock.Mock(**{"writerow.side_effect": OSError(28, "Sin espacio")})
            with self.assertRaisesRegex(ReportError, "Sin espacio"):
                report.add(self.result(moved=True))

    def test_el_registro_guarda_eventos_y_errores(self):
        with Report(self.path) as report:
            report.add(self.result(moved=True))
            report.add(self.result("b.jpg", moved=False))
            report.add(self.result("c.jpg", moved=False, error="roto"))
        lines = log_path(self.path).read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 3)
        for line, text in zip(lines, ("INFO Movido", "INFO Simulado", "ERROR ")):
            self.assertIn(text, line)

    def test_el_nombre_por_defecto_no_se_repite(self):
        now = datetime(2026, 12, 3, 9, 5, 7)
        first = default_path(self.folder, now)
        self.assertEqual(first.name, "reporte-20261203-090507.csv")
        first.touch()
        second = default_path(self.folder, now)
        self.assertEqual(second.name, "reporte-20261203-090507-2.csv")
        log_path(second).touch()
        self.assertEqual(default_path(self.folder, now).name, "reporte-20261203-090507-3.csv")


if __name__ == "__main__":
    unittest.main()
