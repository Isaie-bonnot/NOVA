"""Analyse syntaxique d'un premier sous-ensemble de NOVA."""

from . import ast
from .errors import NovaSyntaxError
from .tokens import Token, TokenType


class Parser:
    def __init__(self, tokens: list[Token]) -> None:
        self.tokens = tokens
        self.current = 0

    def parse(self) -> ast.Program:
        statements = []
        self._skip_newlines()
        while not self._check(TokenType.EOF):
            statements.append(self._statement())
            if not self._check(TokenType.EOF) and not self._check(TokenType.NEWLINE):
                token = self._peek()
                raise NovaSyntaxError("une instruction doit se terminer par un retour à la ligne",
                                      token.line, token.column)
            self._skip_newlines()
        return ast.Program(statements)

    def _statement(self) -> ast.Statement:
        if self._check(TokenType.IDENTIFIER) and self._check_next(TokenType.EQUAL):
            name = self._advance().literal or self._previous().lexeme
            self._advance()
            return ast.Assignment(str(name), self._expression())
        return ast.ExpressionStatement(self._expression())

    def _expression(self) -> ast.Expression:
        return self._equality()

    def _equality(self) -> ast.Expression:
        expression = self._comparison()
        while self._match(TokenType.EQUAL_EQUAL, TokenType.BANG_EQUAL):
            expression = ast.BinaryOperation(expression, self._previous().lexeme, self._comparison())
        return expression

    def _comparison(self) -> ast.Expression:
        expression = self._term()
        while self._match(TokenType.LESS, TokenType.LESS_EQUAL,
                          TokenType.GREATER, TokenType.GREATER_EQUAL):
            expression = ast.BinaryOperation(expression, self._previous().lexeme, self._term())
        return expression

    def _term(self) -> ast.Expression:
        expression = self._factor()
        while self._match(TokenType.PLUS, TokenType.MINUS):
            expression = ast.BinaryOperation(expression, self._previous().lexeme, self._factor())
        return expression

    def _factor(self) -> ast.Expression:
        expression = self._unary()
        while self._match(TokenType.STAR, TokenType.SLASH):
            expression = ast.BinaryOperation(expression, self._previous().lexeme, self._unary())
        return expression

    def _unary(self) -> ast.Expression:
        if self._match(TokenType.MINUS):
            return ast.UnaryOperation("-", self._unary())
        return self._primary()

    def _primary(self) -> ast.Expression:
        if self._match(TokenType.NUMBER, TokenType.STRING, TokenType.TRUE, TokenType.FALSE):
            return ast.Literal(self._previous().literal)
        if self._match(TokenType.IDENTIFIER):
            token = self._previous()
            name = str(token.literal or token.lexeme)
            if self._match(TokenType.LEFT_PAREN):
                arguments = []
                if not self._check(TokenType.RIGHT_PAREN):
                    arguments.append(self._expression())
                    while self._match(TokenType.COMMA):
                        arguments.append(self._expression())
                self._consume(TokenType.RIGHT_PAREN, "')' attendu après les arguments")
                return ast.FunctionCall(name, arguments)
            return ast.Variable(name)
        if self._match(TokenType.LEFT_PAREN):
            expression = self._expression()
            self._consume(TokenType.RIGHT_PAREN, "')' attendu après l'expression")
            return expression
        token = self._peek()
        raise NovaSyntaxError("expression attendue", token.line, token.column)

    def _skip_newlines(self) -> None:
        while self._match(TokenType.NEWLINE):
            pass

    def _consume(self, token_type: TokenType, message: str) -> Token:
        if self._check(token_type):
            return self._advance()
        token = self._peek()
        raise NovaSyntaxError(message, token.line, token.column)

    def _match(self, *types: TokenType) -> bool:
        for token_type in types:
            if self._check(token_type):
                self._advance()
                return True
        return False

    def _check(self, token_type: TokenType) -> bool:
        return self._peek().type == token_type

    def _check_next(self, token_type: TokenType) -> bool:
        return self.current + 1 < len(self.tokens) and self.tokens[self.current + 1].type == token_type

    def _advance(self) -> Token:
        if not self._check(TokenType.EOF):
            self.current += 1
        return self._previous()

    def _peek(self) -> Token:
        return self.tokens[self.current]

    def _previous(self) -> Token:
        return self.tokens[self.current - 1]
