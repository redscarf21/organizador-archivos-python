import contextlib
import io
import tempfile
import unittest
from pathlib import Path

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
    def test_un_error_en_las_reglas_no_muestra_la_traza(self):
        output = io.StringIO()
        with contextlib.redirect_stderr(output):
            code = organizar.main(["carpeta", "--reglas", "no-existe.json"])
        self.assertEqual(code, 1)
        self.assertEqual(output.getvalue(), "Error: No existe el archivo de reglas: no-existe.json\n")

    def run_main(self, *arguments):
        output, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            code = organizar.main([str(argument) for argument in arguments])
        return code, output.getvalue(), errors.getvalue()

    def test_sin_aplicar_muestra_el_plan_y_no_mueve(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "foto.jpg").touch()
            code, output, _ = self.run_main(folder)
            self.assertEqual(code, 0)
            self.assertIn(f"foto.jpg -> {Path('Imagenes', 'foto.jpg')}\n1 archivos por mover, 0 con error.", output)
            self.assertIn("no se movió nada", output)
            self.assertEqual([path.name for path in folder.iterdir()], ["foto.jpg"])

    def test_con_aplicar_mueve(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "foto.jpg").touch()
            code, output, _ = self.run_main(folder, "--aplicar")
            self.assertEqual(code, 0)
            self.assertIn("1 archivos movidos, 0 con error.", output)
            self.assertNotIn("Simulación", output)
            self.assertTrue((folder / "Imagenes" / "foto.jpg").is_file())
            self.assertFalse((folder / "foto.jpg").exists())

    def test_una_ruta_mala_da_un_error_sin_traza(self):
        self.assertEqual(self.run_main("no-existe"), (1, "", "Error: No existe la carpeta: no-existe\n"))


if __name__ == "__main__":
    unittest.main()
