"""Execution environment for the first NOVA prototype."""
from .parser import Assignment


class RuntimeErrorNOVA(ValueError):
    """Raised when a NOVA instruction cannot be executed."""


class Runtime:
    def __init__(self) -> None:
        self.variables: dict[str, str | int | float] = {}

    def execute(self, statements: list[Assignment]) -> dict[str, str | int | float]:
        for statement in statements:
            if statement.name in self.variables:
                previous = self.variables[statement.name]
                if type(previous) is not type(statement.value):
                    raise RuntimeErrorNOVA(
                        f"Le type de '{statement.name}' ne peut pas changer "
                        f"(ligne {statement.line})."
                    )

            self.variables[statement.name] = statement.value

        return self.variables
