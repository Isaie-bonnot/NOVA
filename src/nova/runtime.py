"""Execution environment for the NOVA bootstrap prototype."""
from .parser import (
    Assignment,
    BinaryExpression,
    Expression,
    NumberLiteral,
    TextLiteral,
    UnaryExpression,
    VariableReference,
)


class RuntimeErrorNOVA(ValueError):
    """Raised when a NOVA instruction cannot be executed."""


Value = str | int | float


class Runtime:
    def __init__(self) -> None:
        self.variables: dict[str, Value] = {}

    def execute(self, statements: list[Assignment]) -> dict[str, Value]:
        for statement in statements:
            value = self._evaluate(statement.value)

            if statement.name in self.variables:
                previous = self.variables[statement.name]
                if type(previous) is not type(value):
                    raise RuntimeErrorNOVA(
                        f"Le type de '{statement.name}' ne peut pas changer "
                        f"(ligne {statement.line})."
                    )

            self.variables[statement.name] = value

        return self.variables

    def _evaluate(self, expression: Expression) -> Value:
        if isinstance(expression, NumberLiteral):
            return expression.value

        if isinstance(expression, TextLiteral):
            return expression.value

        if isinstance(expression, VariableReference):
            if expression.name not in self.variables:
                raise RuntimeErrorNOVA(
                    f"Variable inconnue : '{expression.name}'."
                )
            return self.variables[expression.name]

        if isinstance(expression, UnaryExpression):
            value = self._evaluate(expression.operand)
            if not isinstance(value, (int, float)):
                raise RuntimeErrorNOVA("Les opérateurs + et - attendent un nombre.")
            return value if expression.operator == "+" else -value

        if isinstance(expression, BinaryExpression):
            left = self._evaluate(expression.left)
            right = self._evaluate(expression.right)

            if not isinstance(left, (int, float)) or not isinstance(right, (int, float)):
                raise RuntimeErrorNOVA(
                    f"L'opérateur '{expression.operator}' attend deux nombres."
                )

            if expression.operator == "+":
                return left + right
            if expression.operator == "-":
                return left - right
            if expression.operator == "*":
                return left * right
            if expression.operator == "/":
                if right == 0:
                    raise RuntimeErrorNOVA("Division par zéro.")
                return left / right

        raise RuntimeErrorNOVA("Expression inconnue dans le moteur NOVA.")
