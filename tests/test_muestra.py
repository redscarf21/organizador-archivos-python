import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from ejemplos.crear_muestra import NAMES, create_sample, main
from organizar import PROJECT
from organizador.escaneo import build_plan
from organizador.movimiento import apply_plan
from organizador.reglas import load_rules


class SampleTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name).resolve() / "nueva" / "muestra"

    def test_crea_todos_los_archivos(self):
        create_sample(self.folder)
        created = {path.relative_to(self.folder).as_posix() for path in self.folder.rglob("*") if path.is_file()}
        self.assertEqual(created, set(NAMES))

    def test_no_toca_una_carpeta_con_contenido(self):
        self.folder.mkdir(parents=True)
        (self.folder / "foto.jpg").write_text("mía")
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(main([str(self.folder)]), 1)
        self.assertIn("no está vacía", errors.getvalue())
        self.assertEqual([path.read_text() for path in self.folder.iterdir()], ["mía"])

    def test_pide_una_ruta(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main([]), 2)

    def test_cada_archivo_va_a_su_categoria(self):
        create_sample(self.folder)
        results = apply_plan(build_plan(self.folder, load_rules(PROJECT / "reglas.json")))
        self.assertEqual({result.target.relative_to(self.folder).as_posix(): result.status for result in results}, {
            "Imagenes/foto (1).jpg": "RENOMBRADO", "Imagenes/FOTO 2.JPG": "OK", "Imagenes/dibujo.png": "OK",
            "Documentos/informe.pdf": "OK", "Documentos/notas de clase.txt": "OK",
            "Hojas de calculo/cuentas.xlsx": "OK", "Hojas de calculo/datos.csv": "OK", "Audio/canción.mp3": "OK",
            "Video/video corto.mp4": "OK", "Comprimidos/respaldo.zip": "OK", "Codigo/programa.py": "OK",
            "Otros/LEEME": "OK", "Otros/archivo.desconocido": "OK"})
        self.assertTrue((self.folder / ".oculto.txt").exists())


if __name__ == "__main__":
    unittest.main()
