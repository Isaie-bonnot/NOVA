"""Loading and namespacing of NOVA source modules for the bootstrap interpreter."""
from dataclasses import fields, is_dataclass, replace
from pathlib import Path

from .lexer import Lexer, LexerError
from .parser import (
    CallExpression,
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


def _qualify_calls(value, names: set[str], imports: dict[str, str]):
    """Rewrite calls so module functions use their fully-qualified runtime names."""
    if isinstance(value, list):
        return [_qualify_calls(item, names, imports) for item in value]
    if isinstance(value, tuple):
        return tuple(_qualify_calls(item, names, imports) for item in value)
    if is_dataclass(value):
        updates = {
            field.name: _qualify_calls(getattr(value, field.name), names, imports)
            for field in fields(value)
        }
        if isinstance(value, CallExpression):
            call_name = value.name
            for alias, namespace in imports.items():
                if call_name == alias or call_name.startswith(alias + "."):
                    updates["name"] = namespace + call_name[len(alias):]
                    break
            else:
                if call_name in names:
                    updates["name"] = f"{_qualify_calls.namespace}.{call_name}"
        return replace(value, **updates)
    return value


def _qualify_function(
    function: FunctionDeclaration,
    namespace: str,
    local_names: set[str],
    imported_namespaces: dict[str, str],
) -> FunctionDeclaration:
    """Qualify local and imported calls inside one exported function."""
    # Keep the namespace explicit rather than storing module state globally.
    def rewrite(value):
        if isinstance(value, list):
            return [rewrite(item) for item in value]
        if isinstance(value, tuple):
            return tuple(rewrite(item) for item in value)
        if is_dataclass(value):
            updates = {
                field.name: rewrite(getattr(value, field.name))
                for field in fields(value)
            }
            if isinstance(value, CallExpression):
                call_name = value.name
                for alias, target in imported_namespaces.items():
                    if call_name == alias or call_name.startswith(alias + "."):
                        updates["name"] = target + call_name[len(alias):]
                        break
                else:
                    if call_name in local_names:
                        updates["name"] = f"{namespace}.{call_name}"
            return replace(value, **updates)
        return value

    return rewrite(function)


def load_program(entry: Path) -> list[Statement]:
    """Parse an entry file and recursively add its explicitly exported functions.

    Modules are local to the entry file's directory. Each import is loaded once
    per namespace, and a path already present in the active import stack is
    rejected as a circular dependency.
    """
    entry = entry.resolve()
    if not entry.is_file():
        raise ModuleLoadError(f"Fichier NOVA introuvable : '{entry}'.")

    project_dir = entry.parent.resolve()
    loaded: list[Statement] = []
    cache: dict[tuple[Path, str], list[FunctionDeclaration]] = {}

    def load_module(module_path: Path, namespace: str, stack: tuple[Path, ...]):
        module_path = module_path.resolve()
        try:
            module_path.relative_to(project_dir)
        except ValueError as error:
            raise ModuleLoadError(
                "Un module doit se trouver dans le dossier du fichier principal."
            ) from error

        if module_path in stack:
            chain = " -> ".join(path.stem for path in (*stack, module_path))
            raise ModuleLoadError(f"Import circulaire détecté : {chain}.")

        cache_key = (module_path, namespace)
        if cache_key in cache:
            return

        if not module_path.is_file():
            raise ModuleLoadError(
                f"Module '{module_path.stem}' introuvable : '{module_path.name}'."
            )

        try:
            statements = _parse_file(module_path)
            imports = [item for item in statements if isinstance(item, ImportStatement)]
            exports = [item for item in statements if isinstance(item, ExportStatement)]
            unsupported = [
                item for item in statements
                if not isinstance(item, (ImportStatement, ExportStatement))
            ]
            if unsupported:
                raise ModuleLoadError(
                    f"Le module '{module_path.stem}' contient une instruction non exportée. "
                    "Les modules acceptent uniquement des imports et des déclarations 'export fn'."
                )
            if not exports:
                raise ModuleLoadError(
                    f"Le module '{module_path.stem}' ne déclare aucune fonction exportée."
                )

            exported_functions = [item.declaration for item in exports]
            exported_names = {function.name for function in exported_functions}
            if len(exported_names) != len(exported_functions):
                raise ModuleLoadError(
                    f"Le module '{module_path.stem}' exporte plusieurs fonctions de même nom."
                )

            imported_namespaces: dict[str, str] = {}
            for imported in imports:
                if imported.module in imported_namespaces:
                    raise ModuleLoadError(
                        f"Le module '{module_path.stem}' importe deux fois "
                        f"'{imported.module}'."
                    )
                imported_path = project_dir / f"{imported.module}.nova"
                imported_namespace = f"{namespace}.{imported.module}"
                imported_namespaces[imported.module] = imported_namespace
                load_module(imported_path, imported_namespace, (*stack, module_path))

            qualified = [
                _qualify_function(
                    function, namespace, exported_names, imported_namespaces
                )
                for function in exported_functions
            ]
            namespaced = [
                replace(function, name=f"{namespace}.{function.name}")
                for function in qualified
            ]
            cache[cache_key] = namespaced
            loaded.extend(namespaced)
        except (OSError, LexerError, ParserError) as error:
            raise ModuleLoadError(str(error)) from error

    try:
        root_statements = _parse_file(entry)
        for statement in root_statements:
            if isinstance(statement, ImportStatement):
                load_module(
                    project_dir / f"{statement.module}.nova",
                    statement.module,
                    (),
                )
            elif isinstance(statement, ExportStatement):
                loaded.append(statement.declaration)
            else:
                loaded.append(statement)
        return loaded
    except (OSError, LexerError, ParserError) as error:
        raise ModuleLoadError(str(error)) from error
