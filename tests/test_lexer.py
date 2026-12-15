import unittest

from compiler.bootstrap.lexer import LexerError, TokenKind, tokenize


class LexerTests(unittest.TestCase):
    def kinds_and_values(self, source):
        return [(token.kind, token.value) for token in tokenize(source)]

    def test_assignment_and_typed_values(self):
        tokens = tokenize("nom = <@Isaïe>\nage = <$14>")
        self.assertEqual(
            [(t.kind, t.value) for t in tokens],
            [
                (TokenKind.IDENTIFIER, "nom"),
                (TokenKind.OPERATOR, "="),
                (TokenKind.STRING, "Isaïe"),
                (TokenKind.NEWLINE, "\\n"),
                (TokenKind.IDENTIFIER, "age"),
                (TokenKind.OPERATOR, "="),
                (TokenKind.NUMBER, "14"),
                (TokenKind.EOF, ""),
            ],
        )

    def test_custom_value_and_function_tokens(self):
        tokens = tokenize("format = <web>\nfn total(a: $) returns $ { result a }")
        values = [token.value for token in tokens]
        self.assertIn("web", values)
        self.assertIn("fn", values)
        self.assertIn("returns", values)
        self.assertIn("$", values)
        self.assertIn("result", values)

    def test_equality_operators(self):
        tokens = tokenize("a == b\na === b")
        operators = [
            token.value for token in tokens if token.kind == TokenKind.OPERATOR
        ]
        self.assertEqual(operators, ["==", "==="])

    def test_single_and_multiline_comments(self):
        tokens = tokenize(
            "a = <$1> # commentaire #\n"
            "#! commentaire\nmultiligne !#\n"
            "b = <$2>"
        )
        identifiers = [
            token.value for token in tokens
            if token.kind == TokenKind.IDENTIFIER
        ]
        self.assertEqual(identifiers, ["a", "b"])

    def test_unterminated_comments_are_errors(self):
        with self.assertRaises(LexerError):
            tokenize("# commentaire sans fermeture")
        with self.assertRaises(LexerError):
            tokenize("#! commentaire sans fermeture")

    def test_malformed_values_are_errors(self):
        with self.assertRaises(LexerError):
            tokenize("<$>")
        with self.assertRaises(LexerError):
            tokenize("<@texte")
        with self.assertRaises(LexerError):
            tokenize("<>")

    def test_unknown_character_is_an_error(self):
        with self.assertRaises(LexerError):
            tokenize("nom = ?")


if __name__ == "__main__":
    unittest.main()
