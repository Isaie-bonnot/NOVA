"""Parser for the initial NOVA assignment grammar."""
from dataclasses import dataclass

from .lexer import Token, TokenKind


@dataclass(frozen=True)
class Assignment:
    name: str
    value: str | int | float
    line: int


class ParserError(ValueError):
    """Raised when a token sequence does not match the NOVA grammar."""


class Parser:
    def __init__(self, tokens: list[Token]) -> None:
        self.tokens = tokens
        self.position = 0

    def parse(self) -> list[Assignment]:
        statements: list[Assignment] = []

        while self._current().kind is not TokenKind.EOF:
            if self._match(TokenKind.NEWLINE):
                continue
            statements.append(self._parse_assignment())

        return statements

    def _parse_assignment(self) -> Assignment:
        name = self._expect(TokenKind.IDENTIFIER, "Nom de variable attendu.")
        self._expect(TokenKind.EQUALS, "Signe '=' attendu après le nom.")
        value = self._current()

        if value.kind is TokenKind.TEXT:
            parsed_value: str | int | float = value.value
        elif value.kind is TokenKind.NUMBER:
            parsed_value = float(value.value) if "." in value.value else int(value.value)
        else:
            raise ParserError(
                f"Valeur attendue à la ligne {value.line}, colonne {value.column}."
            )

        self.position += 1
        if self._current().kind not in (TokenKind.NEWLINE, TokenKind.EOF):
            token = self._current()
            raise ParserError(
                f"Fin de ligne attendue à la ligne {token.line}, colonne {token.column}."
            )

        return Assignment(name.value, parsed_value, name.line)

    def _current(self) -> Token:
        return self.tokens[self.position]

    def _match(self, kind: TokenKind) -> bool:
        if self._current().kind is kind:
            self.position += 1
            return True
        return False

    def _expect(self, kind: TokenKind, message: str) -> Token:
        token = self._current()
        if token.kind is not kind:
            raise ParserError(f"{message} Ligne {token.line}, colonne {token.column}.")
        self.position += 1
        return token
