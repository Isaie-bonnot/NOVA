"""Command-line entry point for running NOVA source files."""
import argparse
from pathlib import Path
import sys

from .lexer import LexerError
from .parser import ParserError
from .runtime import Runtime, RuntimeErrorNOVA
from .semantic import SemanticAnalyzer, SemanticError
from .modules import ModuleLoadError, load_program


def run_file(path: Path) -> int:
    try:
        statements = load_program(path)
        SemanticAnalyzer().analyze(statements)
        variables = Runtime().execute(statements)
    except (OSError, LexerError, ParserError, SemanticError, RuntimeErrorNOVA, ModuleLoadError) as error:
        print(f"NOVA error: {error}", file=sys.stderr)
        return 1

    for name, value in variables.items():
        print(f"{name} = {value!r}")
    return 0


def main() -> int:
    argument_parser = argparse.ArgumentParser(
        prog="nova",
        description="Exécute un programme NOVA (prototype bootstrap).",
    )
    argument_parser.add_argument("file", type=Path, help="Fichier .nova à exécuter")
    arguments = argument_parser.parse_args()
    return run_file(arguments.file)


if __name__ == "__main__":
    raise SystemExit(main())
