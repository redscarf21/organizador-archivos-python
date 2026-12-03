import contextlib
import io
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


if __name__ == "__main__":
    unittest.main()
