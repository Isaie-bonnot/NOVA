"""Execution environment for the NOVA bootstrap prototype."""
from .parser import (
    Assignment,
    BinaryExpression,
    BooleanLiteral,
    Expression,
    IfStatement,
    NumberLiteral,
    Statement,
    TextLiteral,
    UnaryExpression,
    VariableReference,
)


class RuntimeErrorNOVA(ValueError):
    """Raised when a NOVA instruction cannot be executed."""


Value = str | int | float | bool


class Runtime:
    def __init__(self) -> None:
        self.variables: dict[str, Value] = {}

    def execute(self, statements: list[Statement]) -> dict[str, Value]:
        for statement in statements:
            if isinstance(statement, IfStatement):
                condition = self._evaluate(statement.condition)
                if not isinstance(condition, bool):
                    raise RuntimeErrorNOVA("La condition de 'if' doit être booléenne.")
                selected_body = statement.then_body if condition else statement.else_body
                self.execute(selected_body)
                continue

            if not isinstance(statement, Assignment):
                raise RuntimeErrorNOVA("Instruction inconnue dans le moteur NOVA.")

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
        if isinstance(expression, BooleanLiteral):
            return expression.value
        if isinstance(expression, NumberLiteral):
            return expression.value
        if isinstance(expression, TextLiteral):
            return expression.value
        if isinstance(expression, VariableReference):
            if expression.name not in self.variables:
                raise RuntimeErrorNOVA(f"Variable inconnue : '{expression.name}'.")
            return self.variables[expression.name]

        if isinstance(expression, UnaryExpression):
            value = self._evaluate(expression.operand)
            if expression.operator == "not":
                if not isinstance(value, bool):
                    raise RuntimeErrorNOVA("L'opérateur 'not' attend une valeur booléenne.")
                return not value
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise RuntimeErrorNOVA("Les opérateurs + et - attendent un nombre.")
            return value if expression.operator == "+" else -value

        if isinstance(expression, BinaryExpression):
            left = self._evaluate(expression.left)
            if expression.operator == "and":
                if not isinstance(left, bool):
                    raise RuntimeErrorNOVA("L'opérateur 'and' attend deux booléens.")
                if not left:
                    return False
                right = self._evaluate(expression.right)
                if not isinstance(right, bool):
                    raise RuntimeErrorNOVA("L'opérateur 'and' attend deux booléens.")
                return right
            if expression.operator == "or":
                if not isinstance(left, bool):
                    raise RuntimeErrorNOVA("L'opérateur 'or' attend deux booléens.")
                if left:
                    return True
                right = self._evaluate(expression.right)
                if not isinstance(right, bool):
                    raise RuntimeErrorNOVA("L'opérateur 'or' attend deux booléens.")
                return right

            right = self._evaluate(expression.right)
            if (
                isinstance(left, bool) or isinstance(right, bool)
                or not isinstance(left, (int, float))
                or not isinstance(right, (int, float))
            ):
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
