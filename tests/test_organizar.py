import contextlib
import csv
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import organizar


class ParserTests(unittest.TestCase):
    def test_sin_aplicar_es_simulacion(self):
        options = organizar.build_parser().parse_args(["carpeta"])
        self.assertFalse(options.aplicar)
        self.assertEqual(options.ruta, Path("carpeta"))
        self.assertEqual(options.reglas, organizar.PROJECT / "reglas.json")
        self.assertIsNone(options.reporte)

    def test_lee_todas_las_opciones(self):
        options = organizar.build_parser().parse_args(
            ["carpeta", "--aplicar", "--reglas", "otro.json", "--reporte", "salida.csv"])
        self.assertTrue(options.aplicar)
        self.assertEqual((options.reglas, options.reporte), (Path("otro.json"), Path("salida.csv")))

    def test_la_ruta_es_obligatoria(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            organizar.build_parser().parse_args([])
        self.assertEqual(error.exception.code, 2)

    def test_no_acepta_abreviaturas_de_aplicar(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            organizar.build_parser().parse_args(["carpeta", "--ap"])


class MainTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name).resolve() / "muestra"
        self.reports = Path(temporary.name).resolve() / "reportes"
        self.folder.mkdir()
        patch = mock.patch.object(organizar, "REPORTS", self.reports)
        patch.start()
        self.addCleanup(patch.stop)

    def run_main(self, *arguments):
        output, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            code = organizar.main([str(argument) for argument in arguments])
        return code, output.getvalue(), errors.getvalue()

    def read_report(self):
        path = next(self.reports.glob("*.csv"))
        with open(path, encoding="utf-8-sig", newline="") as file:
            return list(csv.reader(file))

    def names(self):
        return sorted(path.relative_to(self.folder).as_posix() for path in self.folder.rglob("*") if path.is_file())

    def test_sin_aplicar_muestra_el_plan_y_no_toca_la_carpeta(self):
        (self.folder / "foto.jpg").touch()
        code, output, _ = self.run_main(self.folder)
        self.assertEqual(code, 0)
        self.assertIn(f"foto.jpg -> {Path('Imagenes', 'foto.jpg')}\n1 archivos por mover, 0 con error.", output)
        self.assertIn("no se movió nada", output)
        self.assertEqual([path.name for path in self.folder.iterdir()], ["foto.jpg"])
        self.assertEqual(self.read_report()[1], [
            "foto.jpg", str(self.folder / "foto.jpg"), str(self.folder / "Imagenes" / "foto.jpg"), "SIMULADO", "OK"])

    def test_con_aplicar_mueve_y_lo_reporta(self):
        (self.folder / "foto.jpg").touch()
        (self.folder / "Imagenes").mkdir()
        (self.folder / "Imagenes" / "foto.jpg").touch()
        code, output, _ = self.run_main(self.folder, "--aplicar")
        self.assertEqual(code, 0)
        self.assertIn("1 archivos movidos, 0 con error.", output)
        self.assertNotIn("Simulación", output)
        self.assertEqual(self.names(), ["Imagenes/foto (1).jpg", "Imagenes/foto.jpg"])
        self.assertEqual(self.read_report()[1][2:], [str(self.folder / "Imagenes" / "foto (1).jpg"), "MOVIDO", "RENOMBRADO"])

    def test_con_errores_continua_y_cambia_el_codigo(self):
        for name in ("a.jpg", "b.pdf", "Imagenes"):
            (self.folder / name).touch()
        code, output, _ = self.run_main(self.folder, "--aplicar")
        self.assertEqual(code, 3)
        self.assertIn("2 archivos movidos, 1 con error.", output)
        self.assertEqual([row[3:] for row in self.read_report()[1:]], [
            ["SIMULADO", "ERROR: ya existe un archivo llamado «Imagenes»"], ["MOVIDO", "OK"], ["MOVIDO", "OK"]])
        log = next(self.reports.glob("*.log")).read_text(encoding="utf-8")
        self.assertIn("ERROR", log)
        self.assertIn("2 archivos movidos, 1 con error.", log)

    def test_un_reporte_que_ya_existe_detiene_todo_antes_de_mover(self):
        (self.folder / "foto.jpg").touch()
        report = self.folder.parent / "salida.csv"
        report.write_text("anterior")
        code, _, errors = self.run_main(self.folder, "--aplicar", "--reporte", report)
        self.assertEqual((code, report.read_text(), self.names()), (1, "anterior", ["foto.jpg"]))
        self.assertIn("Ya existe", errors)

    def test_un_reporte_en_una_carpeta_que_no_existe_detiene_todo(self):
        (self.folder / "foto.jpg").touch()
        code, _, errors = self.run_main(self.folder, "--aplicar", "--reporte", self.folder / "no" / "x.csv")
        self.assertEqual((code, self.names()), (1, ["foto.jpg"]))
        self.assertIn("No se puede crear", errors)

    def test_el_reporte_dentro_de_la_carpeta_no_se_mueve(self):
        (self.folder / "foto.jpg").touch()
        self.run_main(self.folder, "--aplicar", "--reporte", self.folder / "salida.csv")
        self.assertEqual(self.names(), ["Imagenes/foto.jpg", "salida.csv", "salida.csv.log"])

    def test_al_interrumpir_conserva_lo_reportado(self):
        for name in ("a.jpg", "b.jpg"):
            (self.folder / name).touch()
        real = organizar.apply_step

        def interrupted(step):
            if step.source.name == "b.jpg":
                raise KeyboardInterrupt
            return real(step)

        with mock.patch.object(organizar, "apply_step", interrupted):
            code, _, errors = self.run_main(self.folder, "--aplicar")
        self.assertEqual((code, len(self.read_report())), (130, 2))
        self.assertIn("Interrumpido", errors)

    def test_se_niega_en_la_raiz_sin_mirar_su_contenido(self):
        with mock.patch("os.scandir") as scandir:
            code, _, errors = self.run_main(Path(self.folder.anchor))
        self.assertEqual(code, 1)
        self.assertIn("raíz de una unidad", errors)
        scandir.assert_not_called()
        self.assertFalse(self.reports.exists())

    def test_una_ruta_mala_da_un_error_sin_traza(self):
        self.assertEqual(self.run_main("no-existe"), (1, "", "Error: No existe la carpeta: no-existe\n"))

    def test_un_error_en_las_reglas_no_muestra_la_traza(self):
        code, _, errors = self.run_main(self.folder, "--reglas", "no-existe.json")
        self.assertEqual((code, errors), (1, "Error: No existe el archivo de reglas: no-existe.json\n"))


if __name__ == "__main__":
    unittest.main()
