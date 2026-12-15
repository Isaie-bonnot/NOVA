"""Parser for assignments and arithmetic expressions in NOVA."""
from dataclasses import dataclass

from .lexer import Token, TokenKind


@dataclass(frozen=True)
class BooleanLiteral:
    value: bool


@dataclass(frozen=True)
class NumberLiteral:
    value: int | float


@dataclass(frozen=True)
class TextLiteral:
    value: str


@dataclass(frozen=True)
class VariableReference:
    name: str


@dataclass(frozen=True)
class UnaryExpression:
    operator: str
    operand: "Expression"


@dataclass(frozen=True)
class BinaryExpression:
    left: "Expression"
    operator: str
    right: "Expression"


Expression = BooleanLiteral | NumberLiteral | TextLiteral | VariableReference | UnaryExpression | BinaryExpression


@dataclass(frozen=True)
class Assignment:
    name: str
    value: Expression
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
        expression = self._parse_expression()

        if self._current().kind not in (TokenKind.NEWLINE, TokenKind.EOF):
            token = self._current()
            raise ParserError(
                f"Fin de ligne attendue à la ligne {token.line}, colonne {token.column}."
            )

        return Assignment(name.value, expression, name.line)

    def _parse_expression(self) -> Expression:
        return self._parse_or()

    def _parse_or(self) -> Expression:
        expression = self._parse_and()
        while self._match(TokenKind.OR):
            expression = BinaryExpression(expression, "or", self._parse_and())
        return expression

    def _parse_and(self) -> Expression:
        expression = self._parse_addition()
        while self._match(TokenKind.AND):
            expression = BinaryExpression(expression, "and", self._parse_addition())
        return expression

    def _parse_addition(self) -> Expression:
        expression = self._parse_multiplication()
        while self._current().kind in (TokenKind.PLUS, TokenKind.MINUS):
            operator = self._current().value
            self.position += 1
            right = self._parse_multiplication()
            expression = BinaryExpression(expression, operator, right)
        return expression

    def _parse_multiplication(self) -> Expression:
        expression = self._parse_unary()
        while self._current().kind in (TokenKind.STAR, TokenKind.SLASH):
            operator = self._current().value
            self.position += 1
            right = self._parse_unary()
            expression = BinaryExpression(expression, operator, right)
        return expression

    def _parse_unary(self) -> Expression:
        if self._match(TokenKind.NOT):
            return UnaryExpression("not", self._parse_unary())
        if self._current().kind in (TokenKind.PLUS, TokenKind.MINUS):
            operator = self._current().value
            self.position += 1
            return UnaryExpression(operator, self._parse_unary())
        return self._parse_primary()

    def _parse_primary(self) -> Expression:
        token = self._current()

        if token.kind is TokenKind.IDENTIFIER and token.value in ("true", "false"):
            self.position += 1
            return BooleanLiteral(token.value == "true")

        if self._match(TokenKind.NUMBER):
            number = float(token.value) if any(char in token.value for char in ".eE") else int(token.value)
            return NumberLiteral(number)

        if self._match(TokenKind.TEXT):
            return TextLiteral(token.value)

        if self._match(TokenKind.IDENTIFIER):
            return VariableReference(token.value)

        if self._match(TokenKind.LEFT_PAREN):
            expression = self._parse_expression()
            self._expect(TokenKind.RIGHT_PAREN, "Parenthèse fermante ')' attendue.")
            return expression

        raise ParserError(
            f"Expression attendue à la ligne {token.line}, colonne {token.column}."
        )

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
