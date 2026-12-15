"""Prototype lexer for the NOVA language.

This is a bootstrap tool, not a complete or normative implementation.
It only recognizes syntax explicitly described in docs/LANGUAGE-SPEC.md.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Iterator


class TokenKind(str, Enum):
    IDENTIFIER = "IDENTIFIER"
    KEYWORD = "KEYWORD"
    STRING = "STRING"
    NUMBER = "NUMBER"
    CUSTOM_VALUE = "CUSTOM_VALUE"
    NUMBER_TYPE = "NUMBER_TYPE"
    OPERATOR = "OPERATOR"
    PUNCTUATION = "PUNCTUATION"
    NEWLINE = "NEWLINE"
    EOF = "EOF"


KEYWORDS = {
    "const", "global", "delete", "fn", "returns", "result",
    "extends", "public", "private", "protected", "get",
    "if", "else", "and", "or", "not", "true", "false",
    "check", "error", "loop", "in", "times", "while",
    "break", "skip", "list", "add", "import", "export",
}


@dataclass(frozen=True)
class Token:
    kind: TokenKind
    value: str
    line: int
    column: int

    def __repr__(self) -> str:
        return (
            f"Token({self.kind.value}, {self.value!r}, "
            f"line={self.line}, column={self.column})"
        )


class LexerError(ValueError):
    """Raised when source text contains an unsupported or malformed token."""


class Lexer:
    def __init__(self, source: str) -> None:
        self.source = source
        self.index = 0
        self.line = 1
        self.column = 1

    def _peek(self, offset: int = 0) -> str:
        position = self.index + offset
        if position >= len(self.source):
            return ""
        return self.source[position]

    def _advance(self) -> str:
        char = self._peek()
        if not char:
            return ""
        self.index += 1
        if char == "\n":
            self.line += 1
            self.column = 1
        else:
            self.column += 1
        return char

    def _error(self, message: str, line: int, column: int) -> LexerError:
        return LexerError(f"{message} at line {line}, column {column}")

    def _skip_comment(self) -> None:
        start_line, start_column = self.line, self.column
        if self._peek(1) == "!":
            self._advance()
            self._advance()
            while self._peek():
                if self._peek() == "!" and self._peek(1) == "#":
                    self._advance()
                    self._advance()
                    return
                self._advance()
            raise self._error(
                "Unterminated multiline comment", start_line, start_column
            )

        self._advance()  # opening #
        while self._peek() and self._peek() != "\n":
            if self._peek() == "#":
                self._advance()
                return
            self._advance()
        raise self._error(
            "Unterminated single-line comment", start_line, start_column
        )

    def _read_value(self) -> Token:
        line, column = self.line, self.column
        self._advance()  # <
        marker = self._peek()

        if marker == "@":
            self._advance()
            start = self.index
            while self._peek() and self._peek() not in ">\r\n":
                self._advance()
            if self._peek() != ">":
                raise self._error("Unterminated string value", line, column)
            value = self.source[start:self.index]
            self._advance()
            return Token(TokenKind.STRING, value, line, column)

        if marker == "$":
            self._advance()
            start = self.index
            while self._peek().isdigit():
                self._advance()
            if start == self.index or self._peek() != ">":
                raise self._error(
                    "Expected an integer after '$' in numeric value",
                    line,
                    column,
                )
            value = self.source[start:self.index]
            self._advance()
            return Token(TokenKind.NUMBER, value, line, column)

        start = self.index
        while self._peek() and self._peek() not in ">\r\n":
            self._advance()
        if self._peek() != ">":
            raise self._error("Unterminated custom value", line, column)
        value = self.source[start:self.index].strip()
        if not value:
            raise self._error("Empty custom value", line, column)
        self._advance()
        return Token(TokenKind.CUSTOM_VALUE, value, line, column)

    def tokens(self) -> Iterator[Token]:
        while self._peek():
            char = self._peek()

            if char in " \t\r":
                self._advance()
                continue

            if char == "\n":
                line, column = self.line, self.column
                self._advance()
                yield Token(TokenKind.NEWLINE, "\\n", line, column)
                continue

            if char == "#":
                self._skip_comment()
                continue

            if char == "<":
                yield self._read_value()
                continue

            if char == "$":
                line, column = self.line, self.column
                self._advance()
                yield Token(TokenKind.NUMBER_TYPE, "$", line, column)
                continue

            if char.isalpha() or char == "_":
                line, column = self.line, self.column
                start = self.index
                while self._peek() and (
                    self._peek().isalnum() or self._peek() == "_"
                ):
                    self._advance()
                value = self.source[start:self.index]
                kind = TokenKind.KEYWORD if value in KEYWORDS else TokenKind.IDENTIFIER
                yield Token(kind, value, line, column)
                continue

            if char in "+-*/=":
                line, column = self.line, self.column
                start = self.index
                while self._peek() == "=":
                    self._advance()
                if char != "=":
                    self._advance()
                else:
                    # Equality operators documented by the current draft.
                    while self._peek() == "=" and self.index - start < 2:
                        self._advance()
                value = self.source[start:self.index]
                if value not in {"+", "-", "*", "/", "=", "==", "==="}:
                    raise self._error(
                        f"Unsupported operator {value!r}", line, column
                    )
                yield Token(TokenKind.OPERATOR, value, line, column)
                continue

            if char in "(){}[],:.":
                line, column = self.line, self.column
                self._advance()
                yield Token(TokenKind.PUNCTUATION, char, line, column)
                continue

            raise self._error(
                f"Unexpected character {char!r}", self.line, self.column
            )

        yield Token(TokenKind.EOF, "", self.line, self.column)


def tokenize(source: str) -> list[Token]:
    """Return all tokens, including the final EOF token."""
    return list(Lexer(source).tokens())
