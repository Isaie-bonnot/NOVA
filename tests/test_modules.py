import tempfile
import unittest
from pathlib import Path

from nova.modules import ModuleLoadError, load_program
from nova.runtime import Runtime


class ModuleTests(unittest.TestCase):
    def run_project(self, files: dict[str, str]):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, source in files.items():
                (root / name).write_text(source, encoding="utf-8")
            statements = load_program(root / "main.nova")
            return Runtime().execute(statements)

    def test_imported_function_call(self):
        result = self.run_project({
            "main.nova": """import outils
valeur = outils.doubler(<$6>)
""",
            "outils.nova": """export fn doubler(nombre: $) returns $ {
    result nombre * <$2>
}
""",
        })
        self.assertEqual(result["valeur"], 12)

    def test_module_can_export_multiple_functions(self):
        result = self.run_project({
            "main.nova": """import calculs
a = calculs.doubler(<$4>)
b = calculs.tripler(<$4>)
""",
            "calculs.nova": """export fn doubler(n: $) returns $ {
    result n * <$2>
}
export fn tripler(n: $) returns $ {
    result n * <$3>
}
""",
        })
        self.assertEqual(result["a"], 8)
        self.assertEqual(result["b"], 12)

    def test_exported_function_can_call_another_export(self):
        result = self.run_project({
            "main.nova": """import calculs
valeur = calculs.carre(<$5>)
""",
            "calculs.nova": """export fn doubler(n: $) returns $ {
    result n * <$2>
}
export fn carre(n: $) returns $ {
    result doubler(n) * n
}
""",
        })
        self.assertEqual(result["valeur"], 50)

    def test_imported_function_supports_named_and_default_arguments(self):
        result = self.run_project({
            "main.nova": """import outils
valeur = outils.calculer(b = <$5>, a = <$3>)
""",
            "outils.nova": """export fn calculer(a: $, b: $ = <$2>) returns $ {
    result a + b
}
""",
        })
        self.assertEqual(result["valeur"], 8)

    def test_missing_module_has_clear_error(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "main.nova").write_text("import absent\n", encoding="utf-8")
            with self.assertRaisesRegex(ModuleLoadError, "introuvable"):
                load_program(root / "main.nova")

    def test_module_must_export_functions_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "main.nova").write_text("import outils\n", encoding="utf-8")
            (root / "outils.nova").write_text(
                "fn privee() returns Nothing {\n}\n", encoding="utf-8"
            )
            with self.assertRaisesRegex(ModuleLoadError, "aucune fonction exportée"):
                load_program(root / "main.nova")

    def test_module_rejects_non_exported_declarations(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "main.nova").write_text("import outils\n", encoding="utf-8")
            (root / "outils.nova").write_text(
                "export fn visible() returns $ {\n    result <$1>\n}\n"
                "fn privee() returns $ {\n    result <$2>\n}\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ModuleLoadError, "instruction non exportée"):
                load_program(root / "main.nova")

    def test_module_path_cannot_escape_project_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "main.nova").write_text("import ..\\secret\n", encoding="utf-8")
            with self.assertRaises(Exception):
                load_program(root / "main.nova")


    def test_nested_module_import(self):
        result = self.run_project({
            "main.nova": "import calculs\\nvaleur = calculs.carre(<$5>)\\n",
            "calculs.nova": (
                "import outils\\n"
                "export fn carre(n: $) returns $ {\\n"
                "    result outils.doubler(n) * n\\n"
                "}\\n"
            ),
            "outils.nova": (
                "export fn doubler(n: $) returns $ {\\n"
                "    result n * <$2>\\n"
                "}\\n"
            ),
        })
        self.assertEqual(result["valeur"], 50)

    def test_nested_module_can_call_its_own_exports(self):
        result = self.run_project({
            "main.nova": "import niveau1\\nvaleur = niveau1.calculer(<$4>)\\n",
            "niveau1.nova": (
                "import niveau2\\n"
                "export fn calculer(n: $) returns $ {\\n"
                "    result niveau2.doubler(n) + additionner_un(n)\\n"
                "}\\n"
                "export fn additionner_un(n: $) returns $ {\\n"
                "    result n + <$1>\\n"
                "}\\n"
            ),
            "niveau2.nova": (
                "export fn doubler(n: $) returns $ {\\n"
                "    result n * <$2>\\n"
                "}\\n"
            ),
        })
        self.assertEqual(result["valeur"], 13)

    def test_circular_import_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "main.nova").write_text("import premier\\n", encoding="utf-8")
            (root / "premier.nova").write_text(
                "import second\\nexport fn un() returns $ {\\n    result <$1>\\n}\\n",
                encoding="utf-8",
            )
            (root / "second.nova").write_text(
                "import premier\\nexport fn deux() returns $ {\\n    result <$2>\\n}\\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ModuleLoadError, "circulaire"):
                load_program(root / "main.nova")

    def test_repeated_import_is_loaded_once(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "main.nova").write_text(
                "import outils\\nimport outils\\nvaleur = outils.doubler(<$3>)\\n",
                encoding="utf-8",
            )
            (root / "outils.nova").write_text(
                "export fn doubler(n: $) returns $ {\\n    result n * <$2>\\n}\\n",
                encoding="utf-8",
            )
            statements = load_program(root / "main.nova")
            result = Runtime().execute(statements)
            self.assertEqual(result["valeur"], 6)
            self.assertEqual(
                sum(
                    1 for statement in statements
                    if getattr(statement, "name", None) == "outils.doubler"
                ),
                1,
            )


if __name__ == "__main__":
    unittest.main()
