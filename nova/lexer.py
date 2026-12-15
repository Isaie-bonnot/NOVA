"""Analyse lexicale : transforme le texte NOVA en tokens."""

from .errors import NovaSyntaxError
from .tokens import Token, TokenType


class Lexer:
    def __init__(self, source: str) -> None:
        self.source = source
        self.tokens: list[Token] = []
        self.start = self.current = 0
        self.line = self.column = self.token_column = 1

    def scan_tokens(self) -> list[Token]:
        while not self._at_end():
            self.start = self.current
            self.token_column = self.column
            self._scan_token()
        self.tokens.append(Token(TokenType.EOF, "", None, self.line, self.column))
        return self.tokens

    def _scan_token(self) -> None:
        char = self._advance()
        if char in " \t\r":
            return
        if char == "\n":
            self._add(TokenType.NEWLINE)
            self.line += 1
            self.column = 1
            return
        if char == "#":
            self._scan_comment()
            return
        if char == "<":
            self._scan_prefixed_value()
            return
        if char.isdigit():
            self._scan_number()
            return
        if char.isalpha() or char == "_":
            self._scan_identifier()
            return

        single = {
            "(": TokenType.LEFT_PAREN, ")": TokenType.RIGHT_PAREN,
            ",": TokenType.COMMA, "+": TokenType.PLUS, "-": TokenType.MINUS,
            "*": TokenType.STAR, "/": TokenType.SLASH,
        }
        if char in single:
            self._add(single[char])
        elif char in "=!<>":
            self._scan_operator(char)
        else:
            raise NovaSyntaxError(f"caractère inattendu {char!r}", self.line, self.token_column)

    def _scan_comment(self) -> None:
        if self._match("!"):
            while not self._at_end():
                if self._peek() == "!" and self._peek_next() == "#":
                    self._advance()
                    self._advance()
                    return
                consumed = self._advance()
                if consumed == "\n":
                    self.line += 1
                    self.column = 1
            raise NovaSyntaxError("commentaire multiligne non terminé", self.line, self.token_column)

        while not self._at_end() and self._peek() != "\n":
            if self._peek() == "#":
                self._advance()
                return
            self._advance()

    def _scan_prefixed_value(self) -> None:
        if self._at_end():
            raise NovaSyntaxError("valeur entre chevrons incomplète", self.line, self.token_column)
        prefix = self._advance()
        if prefix == "@":
            self._scan_string_value()
        elif prefix == "$":
            self._scan_number_value()
        else:
            self.current -= 1
            self.column -= 1
            self._scan_custom_value()

    def _scan_string_value(self) -> None:
        chars: list[str] = []
        while not self._at_end():
            char = self._advance()
            if char == "\n":
                self.line += 1
                self.column = 1
            if char == ">":
                self._add(TokenType.STRING, "".join(chars))
                return
            if char == "\\" and not self._at_end():
                escaped = self._advance()
                translations = {"n": "\n", "t": "\t", ">": ">", "\\": "\\"}
                chars.append(translations.get(escaped, escaped))
            else:
                chars.append(char)
        raise NovaSyntaxError("chaîne non terminée : chevron '>' manquant", self.line, self.token_column)

    def _scan_number_value(self) -> None:
        number_start = self.current
        if self._peek() == "-":
            self._advance()
        while self._peek().isdigit():
            self._advance()
        if self._peek() == "." and self._peek_next().isdigit():
            self._advance()
            while self._peek().isdigit():
                self._advance()
        if self._peek() in "eE":
            self._advance()
            if self._peek() in "+-":
                self._advance()
            if not self._peek().isdigit():
                raise NovaSyntaxError("exposant numérique invalide", self.line, self.token_column)
            while self._peek().isdigit():
                self._advance()
        if not self._match(">"):
            raise NovaSyntaxError("nombre invalide : chevron '>' manquant", self.line, self.token_column)
        raw = self.source[number_start:self.current - 1]
        value = float(raw) if any(c in raw for c in ".eE") else int(raw)
        self._add(TokenType.NUMBER, value)

    def _scan_custom_value(self) -> None:
        name_start = self.current
        while self._peek().isalnum() or self._peek() == "_":
            self._advance()
        if self.current == name_start or not self._match(">"):
            raise NovaSyntaxError("valeur personnalisée invalide", self.line, self.token_column)
        self._add(TokenType.IDENTIFIER, self.source[name_start:self.current - 1])

    def _scan_number(self) -> None:
        while self._peek().isdigit():
            self._advance()
        if self._peek() == "." and self._peek_next().isdigit():
            self._advance()
            while self._peek().isdigit():
                self._advance()
        raw = self.source[self.start:self.current]
        self._add(TokenType.NUMBER, float(raw) if "." in raw else int(raw))

    def _scan_identifier(self) -> None:
        while self._peek().isalnum() or self._peek() == "_":
            self._advance()
        word = self.source[self.start:self.current]
        token_type = {"true": TokenType.TRUE, "false": TokenType.FALSE}.get(word, TokenType.IDENTIFIER)
        literal = word == "true" if token_type in (TokenType.TRUE, TokenType.FALSE) else None
        self._add(token_type, literal)

    def _scan_operator(self, first: str) -> None:
        pairs = {
            "=": ("=", TokenType.EQUAL_EQUAL), "!": ("=", TokenType.BANG_EQUAL),
            "<": ("=", TokenType.LESS_EQUAL), ">": ("=", TokenType.GREATER_EQUAL),
        }
        pair = pairs.get(first)
        if pair and self._match(pair[0]):
            self._add(pair[1])
            return
        simple = {"=": TokenType.EQUAL, "<": TokenType.LESS, ">": TokenType.GREATER}
        if first in simple:
            self._add(simple[first])
        else:
            raise NovaSyntaxError("opérateur '!' utilisé seul", self.line, self.token_column)

    def _add(self, token_type: TokenType, literal: object | None = None) -> None:
        self.tokens.append(Token(token_type, self.source[self.start:self.current], literal,
                                 self.line, self.token_column))

    def _advance(self) -> str:
        char = self.source[self.current]
        self.current += 1
        self.column += 1
        return char

    def _match(self, expected: str) -> bool:
        if self._at_end() or self.source[self.current] != expected:
            return False
        self._advance()
        return True

    def _peek(self) -> str:
        return "\0" if self._at_end() else self.source[self.current]

    def _peek_next(self) -> str:
        return "\0" if self.current + 1 >= len(self.source) else self.source[self.current + 1]

    def _at_end(self) -> bool:
        return self.current >= len(self.source)
