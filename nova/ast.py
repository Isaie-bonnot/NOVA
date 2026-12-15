"""Nœuds de l'arbre syntaxique abstrait de NOVA."""

from __future__ import annotations
from dataclasses import dataclass


@dataclass(frozen=True)
class Program:
    statements: list[Statement]


class Statement:
    """Classe de base des instructions."""


class Expression:
    """Classe de base des expressions."""


@dataclass(frozen=True)
class Assignment(Statement):
    name: str
    value: Expression


@dataclass(frozen=True)
class ExpressionStatement(Statement):
    expression: Expression


@dataclass(frozen=True)
class Literal(Expression):
    value: object


@dataclass(frozen=True)
class Variable(Expression):
    name: str


@dataclass(frozen=True)
class UnaryOperation(Expression):
    operator: str
    operand: Expression


@dataclass(frozen=True)
class BinaryOperation(Expression):
    left: Expression
    operator: str
    right: Expression


@dataclass(frozen=True)
class FunctionCall(Expression):
    name: str
    arguments: list[Expression]
