import ctypes
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from organizador import escaneo
from organizador.escaneo import ScanError, build_plan, free_name, resolve_folder

RULES = {".jpg": "Imagenes", ".pdf": "Documentos"}


def snapshot(folder):
    """Nombre, contenido y fecha de todo lo que hay en una carpeta."""
    return {str(path.relative_to(folder)): (path.stat().st_mtime_ns, path.read_bytes() if path.is_file() else None)
            for path in folder.rglob("*")}


class FolderCase(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name).resolve()

    def create(self, *names):
        for name in names:
            path = self.folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(name.encode())

    def plan(self, **options):
        return build_plan(self.folder, RULES, **options)

    def targets(self, **options):
        return {step.source.name: step.target.relative_to(self.folder).as_posix() for step in self.plan(**options)}


class ClassifyTests(FolderCase):
    def test_clasifica_por_extension_sin_distinguir_mayusculas(self):
        self.create("foto.jpg", "otra.JPG", "informe.Pdf", "dato.xyz", "LEEME", "copia.tar.gz")
        self.assertEqual(self.targets(), {
            "foto.jpg": "Imagenes/foto.jpg", "otra.JPG": "Imagenes/otra.JPG", "informe.Pdf": "Documentos/informe.Pdf",
            "dato.xyz": "Otros/dato.xyz", "LEEME": "Otros/LEEME", "copia.tar.gz": "Otros/copia.tar.gz"})

    def test_acepta_tildes_espacios_y_unicode(self):
        self.create("año nuevo.jpg", "日本.pdf", "fiesta 🎉.jpg")
        self.assertEqual(sorted(self.targets().values()),
                         ["Documentos/日本.pdf", "Imagenes/año nuevo.jpg", "Imagenes/fiesta 🎉.jpg"])

    def test_una_carpeta_vacia_da_un_plan_vacio(self):
        self.assertEqual(self.plan(), [])

    def test_el_orden_es_siempre_el_mismo(self):
        self.create("b.jpg", "A.jpg", "c.jpg")
        self.assertEqual([step.source.name for step in self.plan()], ["A.jpg", "b.jpg", "c.jpg"])

    def test_funciona_con_miles_de_archivos(self):
        self.create(*(f"{number}.jpg" for number in range(3000)))
        plan = self.plan()
        self.assertEqual((len(plan), len({step.target for step in plan})), (3000, 3000))

    def test_no_toca_la_carpeta(self):
        self.create("foto.jpg", "Imagenes/foto.jpg", "sub/x.pdf")
        before = snapshot(self.folder)
        self.plan()
        self.assertEqual(snapshot(self.folder), before)


class IgnoreTests(FolderCase):
    def test_ignora_subcarpetas_ocultos_y_accesos_directos(self):
        self.create("sub/dentro.jpg", ".oculto.jpg", "juego.lnk", "pagina.URL", "app.desktop", "foto.jpg")
        self.assertEqual(list(self.targets()), ["foto.jpg"])

    def test_ignora_el_programa_las_reglas_y_el_reporte(self):
        self.create("organizar.py", "reglas.json", "reporte.csv", "foto.jpg")
        ignored = [self.folder / name for name in ("organizar.py", "sub/../reglas.json", "reporte.csv")]
        self.assertEqual(list(self.targets(ignored=ignored)), ["foto.jpg"])

    @unittest.skipUnless(sys.platform == "win32", "los atributos son de Windows")
    def test_ignora_los_atributos_oculto_y_de_sistema(self):
        self.create("oculto.jpg", "sistema.jpg", "foto.jpg")
        for name, attribute in (("oculto.jpg", 2), ("sistema.jpg", 4)):
            self.assertTrue(ctypes.windll.kernel32.SetFileAttributesW(str(self.folder / name), attribute))
        self.assertEqual(list(self.targets()), ["foto.jpg"])

    def test_ignora_los_enlaces_simbolicos(self):
        self.create("foto.jpg")
        try:
            (self.folder / "enlace.jpg").symlink_to(self.folder / "foto.jpg")
        except OSError:
            self.skipTest("este equipo no permite crear enlaces simbólicos")
        self.assertEqual(list(self.targets()), ["foto.jpg"])


class ConflictTests(FolderCase):
    def test_preve_el_renombrado_si_el_destino_existe(self):
        self.create("foto.jpg", "Imagenes/foto.jpg", "Imagenes/foto (1).jpg")
        step = self.plan()[0]
        self.assertEqual((step.target.name, step.renamed), ("foto (2).jpg", True))

    def test_no_distingue_mayusculas_al_comparar(self):
        self.create("FOTO.JPG", "Imagenes/foto.jpg")
        self.assertEqual(self.plan()[0].target.name, "FOTO (1).JPG")

    def test_dos_archivos_del_plan_no_comparten_destino(self):
        self.create("foto.jpg", "foto (1).jpg", "Imagenes/foto.jpg")
        self.assertEqual(sorted(step.target.name for step in self.plan()), ["foto (1).jpg", "foto (2).jpg"])

    def test_sin_conflicto_no_renombra(self):
        self.create("foto.jpg", "Documentos/foto.jpg")
        self.assertFalse(self.plan()[0].renamed)

    def test_el_numero_va_antes_de_la_extension(self):
        cases = {"a.jpg": "a (1).jpg", "LEEME": "LEEME (1)", "copia.tar.gz": "copia.tar (1).gz"}
        for name, expected in cases.items():
            self.assertEqual(free_name(name, {escaneo.name_key(name)}), expected)

    def test_compara_igual_las_dos_formas_de_una_tilde(self):
        self.assertEqual(free_name("año.jpg", {escaneo.name_key("año.jpg")}), "año (1).jpg")

    def test_avisa_si_un_archivo_ocupa_el_nombre_de_la_carpeta(self):
        self.create("foto.jpg", "Imagenes", "Otros")
        problems = {step.source.name: step.problem for step in self.plan()}
        self.assertEqual(problems, {
            "foto.jpg": "ya existe un archivo llamado «Imagenes»",
            "Imagenes": "ya existe un archivo llamado «Otros»",
            "Otros": "ya existe un archivo llamado «Otros»"})

    def test_avisa_si_la_carpeta_de_destino_es_un_enlace(self):
        self.create("foto.jpg")
        with tempfile.TemporaryDirectory() as outside:
            try:
                (self.folder / "Imagenes").symlink_to(outside, target_is_directory=True)
            except OSError:
                self.skipTest("este equipo no permite crear enlaces simbólicos")
            self.assertIn("enlace", self.plan()[0].problem)

    @unittest.skipUnless(sys.platform == "win32", "las uniones son de Windows")
    def test_avisa_si_la_carpeta_de_destino_es_una_union(self):
        import _winapi
        self.create("foto.jpg")
        with tempfile.TemporaryDirectory() as outside:
            _winapi.CreateJunction(outside, str(self.folder / "Imagenes"))
            problem = self.plan()[0].problem
            os.rmdir(self.folder / "Imagenes")
        self.assertIn("enlace", problem)


class ErrorTests(FolderCase):
    def test_avisa_si_la_ruta_no_sirve(self):
        self.create("foto.jpg")
        for name, message in (("no-existe", "No existe"), ("foto.jpg", "No es una carpeta"), ("a\0b", "No se puede abrir")):
            with self.subTest(ruta=name), self.assertRaisesRegex(ScanError, message):
                resolve_folder(self.folder / name)

    def test_avisa_si_no_hay_permiso(self):
        with mock.patch("os.scandir", side_effect=PermissionError(13, "Permiso denegado")):
            with self.assertRaisesRegex(ScanError, "Permiso denegado"):
                self.plan()

    def test_un_destino_ilegible_no_detiene_a_los_demas(self):
        self.create("foto.jpg", "a.pdf", "Imagenes/x.jpg")
        with mock.patch("os.listdir", side_effect=PermissionError(13, "Permiso denegado")):
            plan = self.plan()
        self.assertEqual([bool(step.problem) for step in plan], [False, True])


if __name__ == "__main__":
    unittest.main()
