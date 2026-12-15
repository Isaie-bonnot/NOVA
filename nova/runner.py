"""Point d'entrée qui relie lexer, parser et interpréteur."""

from .interpreter import Interpreter
from .lexer import Lexer
from .parser import Parser


def run_source(source: str, output=print) -> None:
    tokens = Lexer(source).scan_tokens()
    program = Parser(tokens).parse()
    Interpreter(output=output).run(program)
