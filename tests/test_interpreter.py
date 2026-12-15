import unittest

from nova.lexer import Lexer, LexerError
from nova.parser import Parser
from nova.runtime import Runtime, RuntimeErrorNOVA


class InterpreterTests(unittest.TestCase):
    def run_source(self, source: str):
        tokens = Lexer(source).tokenize()
        statements = Parser(tokens).parse()
        return Runtime().execute(statements)

    def test_boolean_literals(self):
        result = self.run_source("actif = true\narchive = false")
        self.assertIs(result["actif"], True)
        self.assertIs(result["archive"], False)

    def test_boolean_operators(self):
        result = self.run_source("a = true and not false\nb = false or true")
        self.assertIs(result["a"], True)
        self.assertIs(result["b"], True)

    def test_boolean_operator_rejects_numbers(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "booléens"):
            self.run_source("resultat = true and <$1>")

    def test_if_executes_true_branch(self):
        source = """if true {
    choix = <@oui>
} else {
    choix = <@non>
}"""
        result = self.run_source(source)
        self.assertEqual(result["choix"], "oui")

    def test_else_executes_false_branch(self):
        source = """if false {
    choix = <@oui>
} else {
    choix = <@non>
}"""
        result = self.run_source(source)
        self.assertEqual(result["choix"], "non")

    def test_if_condition_must_be_boolean(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "doit être booléenne"):
            self.run_source("""if <$1> {
    valeur = <$2>
}""")

    def test_nested_if(self):
        source = """if true {
    if false {
        valeur = <$1>
    } else {
        valeur = <$2>
    }
}"""
        result = self.run_source(source)
        self.assertEqual(result["valeur"], 2)

    def test_times_repeats_block(self):
        source = """compteur = <$0>
times <$3> {
    compteur = compteur + <$1>
}"""
        result = self.run_source(source)
        self.assertEqual(result["compteur"], 3)

    def test_times_requires_non_negative_integer(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "entier positif"):
            self.run_source("""times <$1.5> {
    valeur = <$1>
}""")

    def test_while_repeats_until_false(self):
        source = """compteur = <$0>
continuer = true
while continuer {
    compteur = compteur + <$1>
    continuer = false
}"""
        result = self.run_source(source)
        self.assertEqual(result["compteur"], 1)
        self.assertIs(result["continuer"], False)

    def test_while_condition_must_be_boolean(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "while.*booléenne"):
            self.run_source("""while <$1> {
    valeur = <$1>
}""")

    def test_text_and_number_assignments(self):
        result = self.run_source("nom = <@NOVA>\nage = <$14>")
        self.assertEqual(result["nom"], "NOVA")
        self.assertEqual(result["age"], 14)

    def test_variable_type_cannot_change(self):
        with self.assertRaises(RuntimeErrorNOVA):
            self.run_source("score = <$10>\nscore = <@dix>")

    def test_empty_source(self):
        self.assertEqual(self.run_source(""), {})

    def test_arithmetic_and_precedence(self):
        result = self.run_source("total = <$2> + <$3> * <$4>")
        self.assertEqual(result["total"], 14)

    def test_parentheses_override_precedence(self):
        result = self.run_source("total = (<$2> + <$3>) * <$4>")
        self.assertEqual(result["total"], 20)

    def test_unary_minus(self):
        result = self.run_source("temperature = -<$5>")
        self.assertEqual(result["temperature"], -5)

    def test_single_line_comment(self):
        result = self.run_source("# commentaire #\nvaleur = <$7>")
        self.assertEqual(result["valeur"], 7)

    def test_comment_marker_inside_text_literal(self):
        result = self.run_source("message = <@hello # NOVA #>")
        self.assertEqual(result["message"], "hello # NOVA #")

    def test_multiline_comment(self):
        result = self.run_source("#! début\ncommentaire\nfin !#\nvaleur = <$8>")
        self.assertEqual(result["valeur"], 8)

    def test_unclosed_multiline_comment(self):
        with self.assertRaisesRegex(LexerError, "non terminé"):
            Lexer("#! commentaire ouvert").tokenize()

    def test_variable_reference(self):
        result = self.run_source("prix = <$12>\ntotal = prix * <$3>")
        self.assertEqual(result["total"], 36)

    def test_unknown_variable(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Variable inconnue"):
            self.run_source("total = inconnu + <$1>")

    def test_division_by_zero(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Division par zéro"):
            self.run_source("resultat = <$10> / <$0>")


if __name__ == "__main__":
    unittest.main()
