import unittest

from nova.lexer import Lexer
from nova.parser import Parser
from nova.semantic import SemanticAnalyzer, SemanticError


class SemanticAnalyzerTests(unittest.TestCase):
    def analyze(self, source: str) -> None:
        statements = Parser(Lexer(source).tokenize()).parse()
        SemanticAnalyzer().analyze(statements)

    def test_accepts_valid_custom_types_and_functions(self):
        self.analyze("""type Animal {
    nom: @
}
type Chien extends Animal {
    race: @
}
fn identifier(animal: Animal) returns @ {
    result <@ok>
}
fn Chien.presenter() returns @ {
    result <@chien>
}""")

    def test_rejects_unknown_parent_type(self):
        with self.assertRaisesRegex(SemanticError, "Type parent inconnu"):
            self.analyze("type Enfant extends Absent {\n}")

    def test_rejects_unknown_property_type(self):
        with self.assertRaisesRegex(SemanticError, "Type inconnu 'Inconnu'"):
            self.analyze("type Profil {\n    valeur: Inconnu\n}")

    def test_rejects_unknown_parameter_type(self):
        with self.assertRaisesRegex(SemanticError, "paramètre 'valeur'"):
            self.analyze("fn traiter(valeur: Inconnu) returns $ {\n}")

    def test_rejects_unknown_return_type(self):
        with self.assertRaisesRegex(SemanticError, "Type de retour inconnu"):
            self.analyze("fn traiter() returns Inconnu {\n}")

    def test_rejects_inheritance_cycles_before_execution(self):
        source = """type A extends B {
}
type B extends A {
}"""
        with self.assertRaisesRegex(SemanticError, "Cycle d'héritage"):
            self.analyze(source)

    def test_rejects_duplicate_function_signatures(self):
        source = """fn calculer(n: $) returns $ {
    result n
}
fn calculer(valeur: $) returns $ {
    result valeur
}"""
        with self.assertRaisesRegex(SemanticError, "Surcharge dupliquée"):
            self.analyze(source)

    def test_allows_overloads_with_different_parameter_types(self):
        self.analyze("""fn afficher(n: $) returns @ {
    result <@nombre>
}
fn afficher(texte: @) returns @ {
    result texte
}""")

    def test_allows_module_qualified_function_names(self):
        self.analyze("""fn outils.calculer(n: $) returns $ {
    result n
}""")

    def test_rejects_duplicate_type_declarations(self):
        with self.assertRaisesRegex(SemanticError, "Type déjà déclaré"):
            self.analyze("type Profil {\n}\ntype Profil {\n}")


    def test_rejects_numeric_operand_for_logical_operator(self):
        with self.assertRaisesRegex(SemanticError, "deux booléens"):
            self.analyze("valeur = <$1> and true")

    def test_rejects_non_boolean_if_condition(self):
        with self.assertRaisesRegex(SemanticError, "condition de 'if'"):
            self.analyze("if <$1> {\\n    valeur = <$2>\\n}")

    def test_rejects_incompatible_function_return_literal(self):
        source = "fn calculer() returns $ {\\n    result <@pas un nombre>\\n}"
        with self.assertRaisesRegex(SemanticError, "Type de retour incompatible"):
            self.analyze(source)

    def test_rejects_object_with_unknown_property(self):
        source = "type Profil {\\n    age: $\\n}\\np = Profil {\\n    nom = <@Ada>\\n    age = <$14>\\n}"
        with self.assertRaisesRegex(SemanticError, "Propriété inconnue 'nom'"):
            self.analyze(source)

    def test_rejects_object_property_type_mismatch(self):
        source = "type Profil {\\n    age: $\\n}\\np = Profil {\\n    age = <@quatorze>\\n}"
        with self.assertRaisesRegex(SemanticError, "Type incompatible pour la propriété 'age'"):
            self.analyze(source)

    def test_rejects_assignment_type_change(self):
        with self.assertRaisesRegex(SemanticError, "Type incompatible pour 'valeur'"):
            self.analyze("valeur = <$1>\\nvaleur = <@texte>")

    def test_accepts_child_object_where_parent_type_is_expected(self):
        self.analyze("type Animal {\\n    nom: @\\n}\\ntype Chien extends Animal {\\n    race: @\\n}\\nfn traiter(animal: Animal) returns Animal {\\n    result animal\\n}")


if __name__ == "__main__":
    unittest.main()
