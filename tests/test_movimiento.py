import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from organizador import movimiento
from organizador.escaneo import build_plan
from organizador.movimiento import apply_plan, simulate
from tests.test_escaneo import RULES, FolderCase, snapshot


class MoveCase(FolderCase):
    def apply(self):
        return apply_plan(build_plan(self.folder, RULES))

    def contents(self):
        return {path.relative_to(self.folder).as_posix(): path.read_bytes() for path in self.folder.rglob("*") if path.is_file()}


class SimulateTests(MoveCase):
    def test_la_simulacion_deja_la_carpeta_intacta(self):
        self.create("foto.jpg", "a.pdf", "Imagenes/foto.jpg", "LEEME")
        before = snapshot(self.folder)
        results = simulate(build_plan(self.folder, RULES))
        self.assertEqual(snapshot(self.folder), before)
        self.assertEqual([(result.status, result.moved) for result in results],
                         [("OK", False), ("RENOMBRADO", False), ("OK", False)])

    def test_la_simulacion_preve_lo_que_hace_el_modo_real(self):
        self.create("foto.jpg", "foto (1).jpg", "a.pdf", "Imagenes/foto.jpg", "sin")
        plan = build_plan(self.folder, RULES)
        expected = [(result.target, result.status) for result in simulate(plan)]
        self.assertEqual([(result.target, result.status) for result in apply_plan(plan)], expected)


class MoveTests(MoveCase):
    def test_mueve_y_conserva_el_contenido_y_la_fecha(self):
        self.create("foto.JPG", "año 🎉.pdf", "LEEME")
        os.utime(self.folder / "foto.JPG", (1_600_000_000, 1_600_000_000))
        results = self.apply()
        self.assertEqual(self.contents(), {
            "Imagenes/foto.JPG": b"foto.JPG", "Documentos/año 🎉.pdf": "año 🎉.pdf".encode(), "Otros/LEEME": b"LEEME"})
        self.assertEqual((self.folder / "Imagenes/foto.JPG").stat().st_mtime, 1_600_000_000)
        self.assertEqual({(result.status, result.moved) for result in results}, {("OK", True)})

    def test_no_sobrescribe_y_renombra(self):
        self.create("foto.jpg", "Imagenes/foto.jpg", "Imagenes/foto (1).jpg")
        (self.folder / "foto.jpg").write_bytes(b"nueva")
        result = self.apply()[0]
        self.assertEqual(self.contents(), {
            "Imagenes/foto.jpg": b"Imagenes/foto.jpg", "Imagenes/foto (1).jpg": b"Imagenes/foto (1).jpg",
            "Imagenes/foto (2).jpg": b"nueva"})
        self.assertEqual((result.status, result.target.name), ("RENOMBRADO", "foto (2).jpg"))

    def test_no_sobrescribe_un_archivo_creado_despues_del_plan(self):
        self.create("foto.jpg")
        plan = build_plan(self.folder, RULES)
        self.create("Imagenes/foto.jpg")
        result = apply_plan(plan)[0]
        self.assertEqual(result.target.name, "foto (1).jpg")
        self.assertEqual(self.contents()["Imagenes/foto.jpg"], b"Imagenes/foto.jpg")

    def test_si_el_nombre_previsto_se_ocupa_usa_el_siguiente_numero(self):
        self.create("foto.jpg", "Imagenes/foto.jpg")
        plan = build_plan(self.folder, RULES)
        self.create("Imagenes/foto (1).jpg")
        self.assertEqual(apply_plan(plan)[0].target.name, "foto (2).jpg")

    def test_no_sobrescribe_un_archivo_creado_en_el_ultimo_momento(self):
        self.create("foto.jpg", "Imagenes/otra.jpg")
        real = movimiento.move_exclusive

        def late(source, target):
            if not target.exists() and target.name in ("foto.jpg", "foto (1).jpg"):
                target.write_bytes(b"intruso")
            real(source, target)

        with mock.patch.object(movimiento, "move_exclusive", late):
            result = self.apply()[0]
        self.assertEqual(result.target.name, "foto (2).jpg")
        self.assertEqual(self.contents(), {
            "Imagenes/otra.jpg": b"Imagenes/otra.jpg", "Imagenes/foto.jpg": b"intruso",
            "Imagenes/foto (1).jpg": b"intruso", "Imagenes/foto (2).jpg": b"foto.jpg"})

    def test_la_operacion_de_mover_falla_si_el_destino_existe(self):
        self.create("a.jpg", "b.jpg")
        with self.assertRaises(FileExistsError):
            movimiento.move_exclusive(self.folder / "a.jpg", self.folder / "b.jpg")
        self.assertEqual(self.contents(), {"a.jpg": b"a.jpg", "b.jpg": b"b.jpg"})

    def test_repetir_no_cambia_nada(self):
        self.create("foto.jpg", "a.pdf")
        self.apply()
        before = snapshot(self.folder)
        self.assertEqual(self.apply(), [])
        self.assertEqual(snapshot(self.folder), before)

    def test_no_se_pierde_ningun_archivo(self):
        self.create(*(f"{number}{extension}" for number in range(300) for extension in (".jpg", ".pdf", "")),
                    *(f"Imagenes/{number}.jpg" for number in range(0, 300, 3)))
        before = sorted(self.contents().values())
        results = self.apply()
        self.assertEqual(sorted(self.contents().values()), before)
        self.assertEqual((len(results), sum(result.status == "RENOMBRADO" for result in results)), (900, 100))


class ErrorTests(MoveCase):
    def test_un_error_no_detiene_a_los_demas(self):
        self.create("a.jpg", "b.jpg", "c.jpg")
        real = movimiento.move_exclusive

        def broken(source, target):
            if source.name == "b.jpg":
                raise PermissionError(13, "Permiso denegado")
            real(source, target)

        with mock.patch.object(movimiento, "move_exclusive", broken):
            results = self.apply()
        self.assertEqual([(result.status, result.moved) for result in results],
                         [("OK", True), ("ERROR: Permiso denegado", False), ("OK", True)])
        self.assertIn("b.jpg", self.contents())

    def test_avisa_si_el_archivo_desaparecio_o_cambio(self):
        self.create("a.jpg", "b.jpg")
        plan = build_plan(self.folder, RULES)
        (self.folder / "a.jpg").unlink()
        (self.folder / "b.jpg").unlink()
        (self.folder / "b.jpg").mkdir()
        self.assertEqual([result.status for result in apply_plan(plan)],
                         ["ERROR: el archivo ya no está", "ERROR: ya no es un archivo normal"])
        self.assertFalse((self.folder / "Imagenes").exists())

    def test_no_mueve_lo_que_el_plan_marco_con_problema(self):
        self.create("foto.jpg", "Imagenes")
        results = self.apply()
        self.assertEqual([result.status for result in results],
                         ["ERROR: ya existe un archivo llamado «Imagenes»", "OK"])
        self.assertIn("foto.jpg", self.contents())

    def test_respeta_el_problema_aunque_ya_no_exista(self):
        self.create("foto.jpg", "Imagenes")
        plan = build_plan(self.folder, RULES)
        (self.folder / "Imagenes").unlink()
        self.assertFalse(apply_plan(plan)[0].moved)
        self.assertEqual(self.contents(), {"foto.jpg": b"foto.jpg"})

    def test_no_mueve_un_archivo_cambiado_por_un_enlace(self):
        self.create("foto.jpg", "a.pdf")
        plan = [step for step in build_plan(self.folder, RULES) if step.source.name == "foto.jpg"]
        (self.folder / "foto.jpg").unlink()
        try:
            (self.folder / "foto.jpg").symlink_to(self.folder / "a.pdf")
        except OSError:
            self.skipTest("este equipo no permite crear enlaces simbólicos")
        self.assertEqual(apply_plan(plan)[0].status, "ERROR: ya no es un archivo normal")

    def test_avisa_si_la_carpeta_de_destino_cambio_despues_del_plan(self):
        self.create("foto.jpg")
        plan = build_plan(self.folder, RULES)
        self.create("Imagenes")
        self.assertIn("ya existe un archivo", apply_plan(plan)[0].status)
        self.assertEqual(self.contents(), {"foto.jpg": b"foto.jpg", "Imagenes": b"Imagenes"})

    @unittest.skipUnless(sys.platform == "win32", "en otros sistemas un archivo abierto se puede mover")
    def test_un_archivo_abierto_se_queda_en_su_lugar(self):
        self.create("a.jpg", "b.jpg")
        with open(self.folder / "a.jpg", "rb"):
            results = self.apply()
        self.assertEqual([result.moved for result in results], [False, True])
        self.assertTrue(results[0].status.startswith("ERROR: "))
        self.assertEqual(sorted(self.contents()), ["Imagenes/b.jpg", "a.jpg"])

    @unittest.skipIf(os.name == "nt", "en Windows no se usan enlaces")
    def test_si_no_puede_quitar_el_original_no_deja_dos_nombres(self):
        self.create("a.jpg")
        real = os.unlink

        def unlink(path):
            if Path(path).parent == self.folder:
                raise PermissionError(1, "No permitido")
            real(path)

        with mock.patch("os.unlink", unlink):
            result = self.apply()[0]
        self.assertEqual(result.status, "ERROR: No permitido")
        self.assertEqual(self.contents(), {"a.jpg": b"a.jpg"})

    def test_una_ruta_demasiado_larga_no_pierde_el_archivo(self):
        self.create("a.jpg")
        plan = build_plan(self.folder, {".jpg": "x" * 300})
        result = apply_plan(plan)[0]
        self.assertTrue(result.status.startswith("ERROR: "))
        self.assertEqual(self.contents(), {"a.jpg": b"a.jpg"})

    def test_no_sigue_un_enlace_puesto_despues_del_plan(self):
        self.create("foto.jpg")
        plan = build_plan(self.folder, RULES)
        with tempfile.TemporaryDirectory() as outside:
            link = self.folder / "Imagenes"
            if sys.platform == "win32":
                import _winapi
                _winapi.CreateJunction(outside, str(link))
            else:
                link.symlink_to(outside, target_is_directory=True)
            result = apply_plan(plan)[0]
            inside = os.listdir(outside)
            os.rmdir(link) if sys.platform == "win32" else link.unlink()
        self.assertIn("enlace", result.status)
        self.assertEqual((inside, self.contents()), ([], {"foto.jpg": b"foto.jpg"}))


if __name__ == "__main__":
    unittest.main()
