import unittest

from nova.lexer import Lexer
from nova.tokens import TokenType


class LexerTests(unittest.TestCase):
    def test_reads_prefixed_string_and_number(self):
        tokens = Lexer("nom = <@Isaïe>\nage = <$14>").scan_tokens()
        values = [token for token in tokens if token.type in (TokenType.STRING, TokenType.NUMBER)]
        self.assertEqual([token.literal for token in values], ["Isaïe", 14])

    def test_reads_arithmetic_operators(self):
        tokens = Lexer("total = <$2> + <$3> * <$4>").scan_tokens()
        operators = [token.type for token in tokens if token.type in (TokenType.PLUS, TokenType.STAR)]
        self.assertEqual(operators, [TokenType.PLUS, TokenType.STAR])


if __name__ == "__main__":
    unittest.main()
