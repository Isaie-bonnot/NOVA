"""Interpréteur de référence pour le sous-ensemble initial de NOVA."""

from . import ast
from .errors import NovaRuntimeError


class Interpreter:
    def __init__(self, output=print) -> None:
        self.variables: dict[str, object] = {}
        self.output = output

    def run(self, program: ast.Program) -> None:
        for statement in program.statements:
            self._execute(statement)

    def _execute(self, statement: ast.Statement) -> None:
        if isinstance(statement, ast.Assignment):
            value = self._evaluate(statement.value)
            if statement.name in self.variables and type(self.variables[statement.name]) is not type(value):
                raise NovaRuntimeError(f"le type de la variable '{statement.name}' ne peut pas changer")
            self.variables[statement.name] = value
            return
        if isinstance(statement, ast.ExpressionStatement):
            self._evaluate(statement.expression)
            return
        raise NovaRuntimeError(f"instruction non prise en charge : {type(statement).__name__}")

    def _evaluate(self, expression: ast.Expression) -> object:
        if isinstance(expression, ast.Literal):
            return expression.value
        if isinstance(expression, ast.Variable):
            if expression.name not in self.variables:
                raise NovaRuntimeError(f"variable inconnue : '{expression.name}'")
            return self.variables[expression.name]
        if isinstance(expression, ast.UnaryOperation):
            value = self._evaluate(expression.operand)
            if expression.operator == "-" and isinstance(value, (int, float)):
                return -value
            raise NovaRuntimeError("opération unaire incompatible avec cette valeur")
        if isinstance(expression, ast.BinaryOperation):
            return self._evaluate_binary(expression)
        if isinstance(expression, ast.FunctionCall):
            arguments = [self._evaluate(argument) for argument in expression.arguments]
            if expression.name == "print":
                if len(arguments) != 1:
                    raise NovaRuntimeError("print() attend exactement un argument")
                self.output(arguments[0])
                return None
            raise NovaRuntimeError(f"fonction inconnue : '{expression.name}'")
        raise NovaRuntimeError(f"expression non prise en charge : {type(expression).__name__}")

    def _evaluate_binary(self, expression: ast.BinaryOperation) -> object:
        left, right, operator = (self._evaluate(expression.left),
                                 self._evaluate(expression.right), expression.operator)
        operations = {
            "+": lambda: left + right, "-": lambda: left - right,
            "*": lambda: left * right, "/": lambda: left / right,
            "==": lambda: left == right, "!=": lambda: left != right,
            "<": lambda: left < right, "<=": lambda: left <= right,
            ">": lambda: left > right, ">=": lambda: left >= right,
        }
        try:
            return operations[operator]()
        except KeyError as error:
            raise NovaRuntimeError(f"opérateur inconnu : {operator}") from error
        except (TypeError, ZeroDivisionError) as error:
            raise NovaRuntimeError(f"opération impossible : {error}") from error
