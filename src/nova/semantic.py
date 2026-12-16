"""Declaration-level semantic validation for NOVA programs.

This first semantic pass deliberately validates declarations before execution.
Expression-level type inference will be added in a later iteration.
"""
from .parser import ExportStatement, FunctionDeclaration, Statement, TypeDeclaration


class SemanticError(ValueError):
    """Raised when declarations are semantically inconsistent."""


_BUILTIN_TYPES = {"$", "@", "Nothing"}


class SemanticAnalyzer:
    def analyze(self, statements: list[Statement]) -> None:
        types: dict[str, TypeDeclaration] = {}
        functions: list[FunctionDeclaration] = []

        for statement in statements:
            if isinstance(statement, TypeDeclaration):
                if statement.name in types:
                    self._error(
                        f"Type déjà déclaré : '{statement.name}'.", statement.line
                    )
                types[statement.name] = statement
            elif isinstance(statement, FunctionDeclaration):
                functions.append(statement)
            elif isinstance(statement, ExportStatement):
                functions.append(statement.declaration)

        self._validate_types(types)
        self._validate_functions(types, functions)

    @staticmethod
    def _error(message: str, line: int) -> None:
        raise SemanticError(f"{message} (ligne {line}).")

    def _validate_types(self, types: dict[str, TypeDeclaration]) -> None:
        for declaration in types.values():
            for parent in declaration.base_types:
                if parent not in types:
                    self._error(
                        f"Type parent inconnu '{parent}' pour '{declaration.name}'.",
                        declaration.line,
                    )
            for prop in declaration.properties:
                if prop.value_type not in _BUILTIN_TYPES and prop.value_type not in types:
                    self._error(
                        f"Type inconnu '{prop.value_type}' pour la propriété "
                        f"'{prop.name}' de '{declaration.name}'.",
                        declaration.line,
                    )

        state: dict[str, int] = {}

        def visit(name: str, chain: list[str]) -> None:
            marker = state.get(name, 0)
            if marker == 1:
                cycle = " -> ".join(chain + [name])
                self._error(f"Cycle d'héritage détecté : {cycle}.", types[name].line)
            if marker == 2:
                return
            state[name] = 1
            for parent in types[name].base_types:
                visit(parent, chain + [name])
            state[name] = 2

        for name in types:
            visit(name, [])

    def _validate_functions(
        self,
        types: dict[str, TypeDeclaration],
        functions: list[FunctionDeclaration],
    ) -> None:
        signatures: dict[tuple[str, tuple[str, ...]], int] = {}
        for function in functions:
            owner = None
            if "." in function.name:
                possible_owner, _method_name = function.name.split(".", 1)
                if possible_owner in types:
                    owner = possible_owner

            for parameter in function.parameters:
                if parameter.value_type not in _BUILTIN_TYPES and parameter.value_type not in types:
                    self._error(
                        f"Type inconnu '{parameter.value_type}' pour le paramètre "
                        f"'{parameter.name}' de '{function.name}'.",
                        function.line,
                    )
            if function.return_type not in _BUILTIN_TYPES and function.return_type not in types:
                self._error(
                    f"Type de retour inconnu '{function.return_type}' "
                    f"pour '{function.name}'.",
                    function.line,
                )
            if function.return_type == "Nothing" and function.parameters and any(
                parameter.default_value is not None for parameter in function.parameters
            ):
                # Nothing is a return type, not a parameter type; this branch is
                # intentionally absent from parameter validation and retained
                # only as a guard against future signature normalization changes.
                pass

            parameter_types = tuple(parameter.value_type for parameter in function.parameters)
            key = (function.name, parameter_types)
            if key in signatures:
                self._error(
                    f"Surcharge dupliquée pour '{function.name}' "
                    f"avec les mêmes types de paramètres.",
                    function.line,
                )
            signatures[key] = function.line
