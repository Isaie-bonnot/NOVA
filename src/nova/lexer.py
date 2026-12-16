"""Lexical analysis for the NOVA bootstrap prototype."""
from dataclasses import dataclass
from enum import Enum, auto


class TokenKind(Enum):
    IDENTIFIER = auto()
    EQUALS = auto()
    EQUAL_EQUAL = auto()
    IDENTITY_EQUAL = auto()
    TEXT = auto()
    NUMBER = auto()
    INDEX_NUMBER = auto()
    TYPE_NUMBER = auto()
    TYPE_TEXT = auto()
    COLON = auto()
    COMMA = auto()
    PLUS = auto()
    MINUS = auto()
    STAR = auto()
    SLASH = auto()
    LEFT_PAREN = auto()
    RIGHT_PAREN = auto()
    AND = auto()
    OR = auto()
    NOT = auto()
    NULL = auto()
    IF = auto()
    ELSE = auto()
    TIMES = auto()
    WHILE = auto()
    FN = auto()
    RETURNS = auto()
    RESULT = auto()
    LIST = auto()
    ADD = auto()
    LOOP = auto()
    IN = auto()
    BREAK = auto()
    SKIP = auto()
    CONST = auto()
    GLOBAL = auto()
    DELETE = auto()
    TYPE = auto()
    EXTENDS = auto()
    CHECK = auto()
    ERROR = auto()
    IMPORT = auto()
    EXPORT = auto()
    DOT = auto()
    LEFT_BRACE = auto()
    RIGHT_BRACE = auto()
    NEWLINE = auto()
    EOF = auto()


@dataclass(frozen=True)
class Token:
    kind: TokenKind
    value: str
    line: int
    column: int


class LexerError(ValueError):
    """Raised when source text contains an unknown character sequence."""


class Lexer:
    def __init__(self, source: str) -> None:
        self.source = source

    def tokenize(self) -> list[Token]:
        tokens: list[Token] = []
        lines = self.source.splitlines()
        inside_block_comment = False

        for line_number, original_line in enumerate(lines, start=1):
            line, inside_block_comment = self._remove_comments(
                original_line, line_number, inside_block_comment
            )
            tokens.extend(self._tokenize_line(line, line_number))
            tokens.append(Token(TokenKind.NEWLINE, "\n", line_number, len(line) + 1))

        if inside_block_comment:
            raise LexerError("Commentaire multiligne non terminé (#! ... !#).")

        tokens.append(Token(TokenKind.EOF, "", len(lines) + 1, 1))
        return tokens

    def _remove_comments(
        self, line: str, line_number: int, inside_block_comment: bool
    ) -> tuple[str, bool]:
        characters = list(line)
        index = 0

        while index < len(line):
            if inside_block_comment:
                closing = line.find("!#", index)
                end = len(line) if closing == -1 else closing + 2
                for position in range(index, end):
                    characters[position] = " "
                index = end
                if closing != -1:
                    inside_block_comment = False
                continue

            if line[index] == "<":
                closing_literal = line.find(">", index + 1)
                index = len(line) if closing_literal == -1 else closing_literal + 1
                continue

            if line.startswith("#!", index):
                inside_block_comment = True
                characters[index:index + 2] = [" ", " "]
                index += 2
                continue

            if line[index] == "#":
                closing = line.find("#", index + 1)
                if closing == -1:
                    raise LexerError(
                        f"Commentaire non terminé à la ligne {line_number}."
                    )
                for position in range(index, closing + 1):
                    characters[position] = " "
                index = closing + 1
                continue

            index += 1

        return "".join(characters), inside_block_comment

    def _tokenize_line(self, line: str, line_number: int) -> list[Token]:
        tokens: list[Token] = []
        symbols = {
            "=": TokenKind.EQUALS,
            "+": TokenKind.PLUS,
            "-": TokenKind.MINUS,
            "*": TokenKind.STAR,
            "/": TokenKind.SLASH,
            "(": TokenKind.LEFT_PAREN,
            ")": TokenKind.RIGHT_PAREN,
            "{": TokenKind.LEFT_BRACE,
            "}": TokenKind.RIGHT_BRACE,
            ":": TokenKind.COLON,
            ",": TokenKind.COMMA,
            ".": TokenKind.DOT,
        }
        index = 0

        while index < len(line):
            character = line[index]

            if character.isspace():
                index += 1
                continue

            if line.startswith("===", index):
                tokens.append(Token(TokenKind.IDENTITY_EQUAL, "===", line_number, index + 1))
                index += 3
                continue

            if line.startswith("==", index):
                tokens.append(Token(TokenKind.EQUAL_EQUAL, "==", line_number, index + 1))
                index += 2
                continue

            if character.isdigit():
                start = index
                while index < len(line) and line[index].isdigit():
                    index += 1
                tokens.append(
                    Token(TokenKind.INDEX_NUMBER, line[start:index], line_number, start + 1)
                )
                continue

            if character in symbols:
                tokens.append(Token(symbols[character], character, line_number, index + 1))
                index += 1
                continue

            if character in "$@":
                kind = TokenKind.TYPE_NUMBER if character == "$" else TokenKind.TYPE_TEXT
                tokens.append(Token(kind, character, line_number, index + 1))
                index += 1
                continue

            if character == "<":
                token, index = self._read_typed_literal(line, index, line_number)
                tokens.append(token)
                continue

            if character.isalpha() or character == "_":
                start = index
                while index < len(line) and (line[index].isalnum() or line[index] == "_"):
                    index += 1
                word = line[start:index]
                keywords = {
                    "and": TokenKind.AND,
                    "or": TokenKind.OR,
                    "not": TokenKind.NOT,
                    "null": TokenKind.NULL,
                    "if": TokenKind.IF,
                    "else": TokenKind.ELSE,
                    "times": TokenKind.TIMES,
                    "while": TokenKind.WHILE,
                    "fn": TokenKind.FN,
                    "returns": TokenKind.RETURNS,
                    "result": TokenKind.RESULT,
                    "list": TokenKind.LIST,
                    "add": TokenKind.ADD,
                    "loop": TokenKind.LOOP,
                    "in": TokenKind.IN,
                    "break": TokenKind.BREAK,
                    "skip": TokenKind.SKIP,
                    "const": TokenKind.CONST,
                    "global": TokenKind.GLOBAL,
                    "delete": TokenKind.DELETE,
                    "type": TokenKind.TYPE,
                    "extends": TokenKind.EXTENDS,
                    "extends": TokenKind.EXTENDS,
                    "check": TokenKind.CHECK,
                    "error": TokenKind.ERROR,
                    "import": TokenKind.IMPORT,
                    "export": TokenKind.EXPORT,
                }
                tokens.append(Token(keywords.get(word, TokenKind.IDENTIFIER), word, line_number, start + 1))
                continue

            raise LexerError(
                f"Caractère inattendu {character!r} "
                f"à la ligne {line_number}, colonne {index + 1}."
            )

        return tokens

    def _read_typed_literal(
        self, line: str, start: int, line_number: int
    ) -> tuple[Token, int]:
        closing = line.find(">", start + 1)
        if closing == -1:
            raise LexerError(
                f"Littéral non terminé à la ligne {line_number}, colonne {start + 1}."
            )

        literal = line[start + 1:closing]
        if not literal or literal[0] not in "@$":
            raise LexerError(
                f"Un littéral doit commencer par @ ou $ "
                f"(ligne {line_number}, colonne {start + 1})."
            )

        value = literal[1:]
        if literal[0] == "@":
            return Token(TokenKind.TEXT, value, line_number, start + 1), closing + 1

        try:
            number = float(value) if any(char in value for char in ".eE") else int(value)
        except ValueError as error:
            raise LexerError(
                f"Nombre invalide {value!r} à la ligne {line_number}."
            ) from error

        return Token(TokenKind.NUMBER, repr(number), line_number, start + 1), closing + 1
