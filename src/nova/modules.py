"""Loading of NOVA source modules for the bootstrap interpreter."""
from dataclasses import fields, is_dataclass, replace
from pathlib import Path

from .lexer import Lexer, LexerError
from .parser import (
    ExportStatement,
    FunctionDeclaration,
    ImportStatement,
    Parser,
    ParserError,
    Statement,
)


class ModuleLoadError(ValueError):
    """Raised when an imported NOVA module cannot be loaded safely."""


def _parse_file(path: Path) -> list[Statement]:
    source = path.read_text(encoding="utf-8")
    return Parser(Lexer(source).tokenize()).parse()


def _qualify_calls(value, names: set[str], prefix: str):
    if isinstance(value, list):
        return [_qualify_calls(item, names, prefix) for item in value]
    if isinstance(value, tuple):
        return tuple(_qualify_calls(item, names, prefix) for item in value)
    if is_dataclass(value):
        updates = {
            field.name: _qualify_calls(getattr(value, field.name), names, prefix)
            for field in fields(value)
        }
        if value.__class__.__name__ == "CallExpression" and value.name in names:
            updates["name"] = f"{prefix}.{value.name}"
        return replace(value, **updates)
    return value


def load_program(entry: Path) -> list[Statement]:
    """Parse an entry file and add its imported, explicitly exported functions."""
    entry = entry.resolve()
    if not entry.is_file():
        raise ModuleLoadError(f"Fichier NOVA introuvable : '{entry}'.")

    try:
        root_statements = _parse_file(entry)
        loaded: list[Statement] = []
        for statement in root_statements:
            if not isinstance(statement, ImportStatement):
                if isinstance(statement, ExportStatement):
                    loaded.append(statement.declaration)
                else:
                    loaded.append(statement)
                continue

            module_path = (entry.parent / f"{statement.module}.nova").resolve()
            if module_path.parent != entry.parent.resolve():
                raise ModuleLoadError("Un module doit se trouver dans le dossier du fichier principal.")
            if not module_path.is_file():
                raise ModuleLoadError(
                    f"Module '{statement.module}' introuvable : '{module_path.name}'."
                )

            module_statements = _parse_file(module_path)
            exports = [
                item.declaration for item in module_statements
                if isinstance(item, ExportStatement)
            ]
            if not exports:
                raise ModuleLoadError(
                    f"Le module '{statement.module}' ne déclare aucune fonction exportée."
                )
            if len(exports) != len(module_statements):
                raise ModuleLoadError(
                    f"Le module '{statement.module}' contient une instruction non exportée. "
                    "Le prototype accepte uniquement des déclarations 'export fn' dans les modules."
                )

            exported_names = {function.name for function in exports}
            if len(exported_names) != len(exports):
                raise ModuleLoadError(
                    f"Le module '{statement.module}' exporte plusieurs fonctions de même nom."
                )
            for function in exports:
                qualified = _qualify_calls(function, exported_names, statement.module)
                loaded.append(replace(qualified, name=f"{statement.module}.{function.name}"))

        return loaded
    except (OSError, LexerError, ParserError) as error:
        raise ModuleLoadError(str(error)) from error
