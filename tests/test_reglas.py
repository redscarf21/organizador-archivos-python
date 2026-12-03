import json
import tempfile
import unittest
from pathlib import Path

import organizar
from organizador.reglas import RulesError, build_rules, load_rules


class BuildTests(unittest.TestCase):
    def assert_rejected(self, data, message):
        with self.assertRaisesRegex(RulesError, message):
            build_rules(data)

    def test_asigna_la_categoria_de_cada_extension(self):
        rules = build_rules({"Imagenes": [".jpg", ".png"], "Hojas de cálculo": [".csv"], "Vacia": []})
        self.assertEqual(rules, {".jpg": "Imagenes", ".png": "Imagenes", ".csv": "Hojas de cálculo"})

    def test_acepta_otros_escrito_igual(self):
        self.assertEqual(build_rules({"Otros": [".tmp"]}), {".tmp": "Otros"})

    def test_rechaza_otra_estructura(self):
        for data in ([], {}, "texto", None, 3):
            with self.subTest(datos=data):
                self.assert_rejected(data, "al menos una categoría")
        for value in (".jpg", None, {".jpg": 1}, 5):
            with self.subTest(valor=value):
                self.assert_rejected({"Imagenes": value}, "lista de extensiones")

    def test_rechaza_extensiones_mal_escritas(self):
        for extension in ("jpg", "", ".", ".tar.gz", ". jpg", ".j/pg", ".j*", ".jpg\n", 5, None, ["x"]):
            with self.subTest(extension=extension):
                self.assert_rejected({"A": [extension]}, "un solo punto al inicio")
        self.assert_rejected({"A": [".JPG"]}, "minúsculas")

    def test_rechaza_extensiones_repetidas(self):
        self.assert_rejected({"A": [".jpg"], "B": [".jpg"]}, "«.jpg» está repetida: en «A» y en «B»")
        self.assert_rejected({"A": [".jpg", ".jpg"]}, "repetida")

    def test_rechaza_categorias_que_serian_la_misma_carpeta(self):
        self.assert_rejected({"Audio": [".mp3"], "audio": [".wav"]}, "misma carpeta")
        self.assert_rejected({"otros": [".tmp"]}, "misma carpeta")

    def test_rechaza_categorias_que_salen_de_la_carpeta(self):
        for name in ("..", ".", "../fuera", "a/b", "a\\b", "C:\\Windows", "C:", "/tmp", "\\\\servidor\\x"):
            with self.subTest(nombre=name):
                self.assert_rejected({name: [".jpg"]}, "La categoría")

    def test_rechaza_nombres_que_no_sirven_de_carpeta(self):
        for name in ("", "  ", " A", "A ", "A.", ".git", "a?b", "a\tb", "CON", "nul", "Com1", "LPT9", "con.txt", "AUX .x",
                     "COM¹", "a" * 101):
            with self.subTest(nombre=name):
                self.assert_rejected({name: [".jpg"]}, "La categoría")

    def test_acepta_nombres_parecidos_a_los_reservados(self):
        self.assertEqual(build_rules({"Contabilidad": [".a"], "COM10": [".b"], "a" * 100: [".c"]})[".b"], "COM10")


class LoadTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "reglas.json"

    def load(self, content):
        self.path.write_bytes(content)
        return load_rules(self.path)

    def test_lee_el_archivo_con_tildes_y_con_marca_bom(self):
        content = json.dumps({"Música": [".mp3"]}, ensure_ascii=False).encode()
        self.assertEqual(self.load(content), {".mp3": "Música"})
        self.assertEqual(self.load(b"\xef\xbb\xbf" + content), {".mp3": "Música"})

    def test_avisa_si_no_existe_o_es_una_carpeta(self):
        with self.assertRaisesRegex(RulesError, "No existe"):
            load_rules(self.path)
        with self.assertRaisesRegex(RulesError, "No se puede leer"):
            load_rules(self.path.parent)

    def test_avisa_si_el_json_esta_mal_formado(self):
        with self.assertRaisesRegex(RulesError, r"JSON válido \(línea 2\)"):
            self.load(b'{\n  "A": .jpg\n}')
        for content in (b"", b"{", b'{"A": [".jpg"],}'):
            with self.subTest(contenido=content), self.assertRaisesRegex(RulesError, "JSON válido"):
                self.load(content)

    def test_avisa_si_no_es_utf8(self):
        with self.assertRaisesRegex(RulesError, "UTF-8"):
            self.load('{"Música": []}'.encode("latin-1"))

    def test_avisa_si_una_categoria_esta_repetida(self):
        with self.assertRaisesRegex(RulesError, "«A» está repetida"):
            self.load(b'{"A": [".jpg"], "A": [".png"]}')

    def test_avisa_si_hay_demasiados_niveles(self):
        with self.assertRaises(RulesError):
            self.load(b"[" * 200000)

    def test_las_reglas_incluidas_son_validas(self):
        rules = load_rules(organizar.PROJECT / "reglas.json")
        self.assertEqual((rules[".jpg"], rules[".pdf"]), ("Imagenes", "Documentos"))


if __name__ == "__main__":
    unittest.main()
