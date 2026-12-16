"""Execution environment for the NOVA bootstrap prototype."""
import ctypes
from dataclasses import dataclass

from .parser import (
    AddElementStatement,
    CheckStatement,
    ObjectLiteral,
    ObjectMutationStatement,
    TypeDeclaration,
    Assignment,
    BreakStatement,
    ConstantDeclaration,
    DeleteStatement,
    GlobalDeclaration,
    BinaryExpression,
    BooleanLiteral,
    CallExpression,
    Expression,
    ExpressionStatement,
    ForEachStatement,
    FunctionDeclaration,
    Parameter,
    IfStatement,
    IndexExpression,
    ListLiteral,
    NumberLiteral,
    RepeatStatement,
    ResultStatement,
    SkipStatement,
    Statement,
    TextLiteral,
    UnaryExpression,
    VariableReference,
    WhileStatement,
)


class RuntimeErrorNOVA(ValueError):
    """Raised when a NOVA instruction cannot be executed."""


@dataclass
class ObjectValue:
    type_name: str
    properties: dict[str, "Value"]


@dataclass
class ReferenceValue:
    scope: dict[str, "Value"]
    name: str
    readonly: bool = False
    pointee_type: str | None = None
    field_owner: ObjectValue | None = None
    field_name: str | None = None


@dataclass
class NativeRegionValue:
    """Owned, bounds-checked allocation in the host process native memory."""
    storage: object | None
    size: int
    permissions: str
    released: bool = False


Value = str | int | float | bool | list["Value"] | ObjectValue | ReferenceValue | NativeRegionValue | None
MAX_LOOP_ITERATIONS = 100_000
MAX_CALL_DEPTH = 200

_FIXED_WIDTH_INTEGER_BITS = {f"{sign}{bits}": bits for sign in ("u", "i") for bits in (8, 16, 32, 64)}


def _fits_fixed_width_integer(value: Value, type_name: str) -> bool:
    """Return whether value fits a NOVA fixed-width integer type."""
    bits = _FIXED_WIDTH_INTEGER_BITS.get(type_name)
    if bits is None or isinstance(value, bool) or not isinstance(value, int):
        return False
    signed = type_name.startswith("i")
    minimum = -(1 << (bits - 1)) if signed else 0
    maximum = (1 << (bits - (1 if signed else 0))) - 1
    return minimum <= value <= maximum


@dataclass
class Function:
    declaration: FunctionDeclaration


class _ReturnSignal(Exception):
    def __init__(self, value: Value) -> None:
        self.value = value


class _BreakSignal(Exception):
    pass


class _SkipSignal(Exception):
    pass


class Runtime:
    def __init__(self) -> None:
        self.variables: dict[str, Value] = {}
        self.functions: dict[str, list[Function]] = {}
        self.types: dict[str, TypeDeclaration] = {}
        self._scopes: list[dict[str, Value]] = []
        self._call_depth = 0
        self._loop_depth = 0
        self._constants: set[str] = set()
        self._scope_constants: list[set[str]] = []
        self._global_declarations: list[set[str]] = []
        self._integer_types_by_scope: dict[int, dict[str, str]] = {id(self.variables): {}}

    def execute(self, statements: list[Statement]) -> dict[str, Value]:
        # Register functions before running top-level statements.
        for statement in statements:
            if isinstance(statement, TypeDeclaration):
                if statement.name in self.types:
                    raise RuntimeErrorNOVA(f"Type déjà déclaré : '{statement.name}'.")
                self.types[statement.name] = statement

        for declaration in self.types.values():
            for parent_name in declaration.base_types:
                if parent_name not in self.types:
                    raise RuntimeErrorNOVA(
                        f"Type parent inconnu '{parent_name}' pour '{declaration.name}'."
                    )
            self._get_type_lineage(declaration.name)
            inherited_properties = self._get_type_properties(declaration.name, include_self=False)
            inherited_types: dict[str, str] = {}
            for inherited in inherited_properties:
                previous_type = inherited_types.get(inherited.name)
                if previous_type is not None and previous_type != inherited.value_type:
                    raise RuntimeErrorNOVA(
                        f"Conflit d'héritage pour la propriété '{inherited.name}' "
                        f"dans '{declaration.name}' : types incompatibles."
                    )
                inherited_types[inherited.name] = inherited.value_type
            for property_declaration in declaration.properties:
                value_type = property_declaration.value_type
                if value_type not in ("$", "@") and value_type not in _FIXED_WIDTH_INTEGER_BITS and value_type not in self.types:
                    raise RuntimeErrorNOVA(
                        f"Type inconnu '{value_type}' pour la propriété "
                        f"'{property_declaration.name}'."
                    )
                if property_declaration.name in inherited_types:
                    raise RuntimeErrorNOVA(
                        f"La propriété '{property_declaration.name}' de "
                        f"'{declaration.name}' existe déjà dans les types parents."
                    )

        for statement in statements:
            if isinstance(statement, FunctionDeclaration):
                declaration = statement
                if "." in statement.name:
                    owner_type, method_name = statement.name.split(".", 1)
                    # Qualified names without a declared type owner belong to
                    # imported module namespaces (for example outils.calculer).
                    if owner_type in self.types and method_name:
                        if any(parameter.name == "self" for parameter in statement.parameters):
                            raise RuntimeErrorNOVA(
                                f"La méthode '{statement.name}' reçoit déjà son objet dans 'self'."
                            )
                        declaration = FunctionDeclaration(
                            statement.name,
                            [Parameter("self", owner_type), *statement.parameters],
                            statement.return_type,
                            statement.body,
                            statement.line,
                        )
                overloads = self.functions.setdefault(declaration.name, [])
                signature = tuple(
                    parameter.value_type for parameter in declaration.parameters
                )
                if any(
                    tuple(parameter.value_type for parameter in item.declaration.parameters)
                    == signature
                    for item in overloads
                ):
                    raise RuntimeErrorNOVA(
                        f"Une surcharge de '{declaration.name}' existe déjà pour ces types."
                    )
                overloads.append(Function(declaration))

        executable = [
            statement for statement in statements
            if not isinstance(statement, (FunctionDeclaration, TypeDeclaration))
        ]
        self._execute_statements(executable)
        return self.variables

    def _execute_statements(self, statements: list[Statement]) -> None:
        for statement in statements:
            if isinstance(statement, (FunctionDeclaration, TypeDeclaration)):
                raise RuntimeErrorNOVA(
                    "Les fonctions et les types doivent être déclarés au niveau principal."
                )

            if isinstance(statement, ExpressionStatement):
                self._evaluate(statement.expression)
                continue

            if isinstance(statement, CheckStatement):
                try:
                    self._execute_statements(statement.check_body)
                except RuntimeErrorNOVA as error:
                    target = self._scopes[-1] if self._scopes else self.variables
                    existed = "error_message" in target
                    previous = target.get("error_message")
                    target["error_message"] = str(error)
                    try:
                        self._execute_statements(statement.error_body)
                    finally:
                        if existed:
                            target["error_message"] = previous
                        else:
                            target.pop("error_message", None)
                continue

            if isinstance(statement, ObjectMutationStatement):
                scope = self._find_scope(statement.name)
                if scope is None:
                    raise RuntimeErrorNOVA(f"Objet inconnu : '{statement.name}'.")
                instance = scope[statement.name]
                if not isinstance(instance, ObjectValue):
                    raise RuntimeErrorNOVA(f"'{statement.name}' n'est pas un objet.")
                allowed = {
                    item.name: item.value_type
                    for item in self._get_type_properties(instance.type_name)
                }
                seen: set[str] = set()
                updates: dict[str, Value] = {}
                # Validate the complete update before mutating the object. If a
                # later property is invalid, earlier properties stay unchanged.
                for property_name, expression in statement.properties:
                    if property_name in seen:
                        raise RuntimeErrorNOVA(f"Propriété modifiée deux fois : '{property_name}'.")
                    seen.add(property_name)
                    if property_name not in allowed:
                        raise RuntimeErrorNOVA(
                            f"Propriété inconnue '{property_name}' pour le type '{instance.type_name}'."
                        )
                    value = self._evaluate(expression)
                    self._check_type(
                        value, allowed[property_name],
                        f"propriété '{property_name}' de '{statement.name}'"
                    )
                    updates[property_name] = value
                instance.properties.update(updates)
                continue

            if isinstance(statement, AddElementStatement):
                scope = self._find_scope(statement.name)
                if scope is None:
                    raise RuntimeErrorNOVA(f"Liste inconnue : '{statement.name}'.")
                collection = scope[statement.name]
                if not isinstance(collection, list):
                    raise RuntimeErrorNOVA(f"'{statement.name}' n'est pas une liste.")
                for expression in statement.values:
                    value = self._evaluate(expression)
                    if value is None:
                        raise RuntimeErrorNOVA("Une liste ne peut pas contenir de valeur Nothing.")
                    collection.append(value)
                continue

            if isinstance(statement, ConstantDeclaration):
                value = self._evaluate(statement.value)
                if value is None:
                    raise RuntimeErrorNOVA("Une constante ne peut pas recevoir Nothing.")
                if self._scopes and statement.name in self._global_declarations[-1]:
                    target = self.variables
                    constant_names = self._constants
                elif self._scopes:
                    target = self._scopes[-1]
                    constant_names = self._scope_constants[-1]
                else:
                    target = self.variables
                    constant_names = self._constants
                if statement.name in target:
                    raise RuntimeErrorNOVA(f"'{statement.name}' existe déjà dans cette portée.")
                target[statement.name] = value
                constant_names.add(statement.name)
                continue

            if isinstance(statement, GlobalDeclaration):
                if not self._scopes:
                    raise RuntimeErrorNOVA("'global' ne peut être utilisé que dans une fonction.")
                if statement.name in self._scopes[-1]:
                    raise RuntimeErrorNOVA(
                        f"'{statement.name}' existe déjà localement et ne peut pas être déclaré global."
                    )
                self._global_declarations[-1].add(statement.name)
                continue

            if isinstance(statement, DeleteStatement):
                if self._scopes:
                    if statement.name in self._global_declarations[-1]:
                        target = self.variables
                        constant_names = self._constants
                    else:
                        target = next(
                            (scope for scope in reversed(self._scopes) if statement.name in scope),
                            None,
                        )
                        constant_names = (
                            self._constant_names_for_scope(target)
                            if target is not None else set()
                        )
                        if target is None:
                            if statement.name in self.variables:
                                raise RuntimeErrorNOVA(
                                    f"Déclare '{statement.name}' avec 'global' avant de supprimer cette variable."
                                )
                            raise RuntimeErrorNOVA(f"Variable inconnue : '{statement.name}'.")
                else:
                    target = self.variables
                    constant_names = self._constants
                if statement.name not in target:
                    raise RuntimeErrorNOVA(f"Variable inconnue : '{statement.name}'.")
                if statement.name in constant_names:
                    raise RuntimeErrorNOVA(f"Impossible de supprimer la constante '{statement.name}'.")
                del target[statement.name]
                continue

            if isinstance(statement, BreakStatement):
                if self._loop_depth == 0:
                    raise RuntimeErrorNOVA("'break' ne peut être utilisé qu'à l'intérieur d'une boucle.")
                raise _BreakSignal()

            if isinstance(statement, SkipStatement):
                if self._loop_depth == 0:
                    raise RuntimeErrorNOVA("'skip' ne peut être utilisé qu'à l'intérieur d'une boucle.")
                raise _SkipSignal()

            if isinstance(statement, ForEachStatement):
                collection = self._evaluate(statement.collection)
                if not isinstance(collection, list):
                    raise RuntimeErrorNOVA("La collection de 'loop' doit être une liste.")
                target = self._scopes[-1] if self._scopes else self.variables
                if statement.variable in self._constant_names_for_scope(target):
                    raise RuntimeErrorNOVA(
                        f"Impossible d'utiliser la constante '{statement.variable}' comme variable de boucle."
                    )
                existed = statement.variable in target
                previous = target.get(statement.variable)
                self._loop_depth += 1
                try:
                    iterations = 0
                    for item in collection:
                        if iterations >= MAX_LOOP_ITERATIONS:
                            raise RuntimeErrorNOVA("La boucle dépasse la limite de sécurité du prototype.")
                        iterations += 1
                        target[statement.variable] = item
                        try:
                            self._execute_statements(statement.body)
                        except _SkipSignal:
                            continue
                        except _BreakSignal:
                            break
                finally:
                    self._loop_depth -= 1
                    if existed:
                        target[statement.variable] = previous
                    else:
                        target.pop(statement.variable, None)
                continue

            if isinstance(statement, ResultStatement):
                if not self._scopes:
                    raise RuntimeErrorNOVA("'result' ne peut être utilisé que dans une fonction.")
                raise _ReturnSignal(self._evaluate(statement.value))

            if isinstance(statement, RepeatStatement):
                count = self._evaluate(statement.count)
                if isinstance(count, bool) or not isinstance(count, int) or count < 0:
                    raise RuntimeErrorNOVA("Le nombre de répétitions doit être un entier positif ou nul.")
                if count > MAX_LOOP_ITERATIONS:
                    raise RuntimeErrorNOVA("La boucle dépasse la limite de sécurité du prototype.")
                self._loop_depth += 1
                try:
                    for _ in range(count):
                        try:
                            self._execute_statements(statement.body)
                        except _SkipSignal:
                            continue
                        except _BreakSignal:
                            break
                finally:
                    self._loop_depth -= 1
                continue

            if isinstance(statement, WhileStatement):
                iterations = 0
                self._loop_depth += 1
                try:
                    while True:
                        condition = self._evaluate(statement.condition)
                        if not isinstance(condition, bool):
                            raise RuntimeErrorNOVA("La condition de 'while' doit être booléenne.")
                        if not condition:
                            break
                        if iterations >= MAX_LOOP_ITERATIONS:
                            raise RuntimeErrorNOVA("La boucle dépasse la limite de sécurité du prototype.")
                        try:
                            self._execute_statements(statement.body)
                        except _SkipSignal:
                            iterations += 1
                            continue
                        except _BreakSignal:
                            break
                        iterations += 1
                finally:
                    self._loop_depth -= 1
                continue

            if isinstance(statement, IfStatement):
                condition = self._evaluate(statement.condition)
                if not isinstance(condition, bool):
                    raise RuntimeErrorNOVA("La condition de 'if' doit être booléenne.")
                self._execute_statements(
                    statement.then_body if condition else statement.else_body
                )
                continue

            if not isinstance(statement, Assignment):
                raise RuntimeErrorNOVA("Instruction inconnue dans le moteur NOVA.")

            value = self._evaluate(statement.value)
            if value is None:
                raise RuntimeErrorNOVA(
                    "Une fonction returns Nothing ne peut pas être utilisée comme valeur."
                )

            # Function assignments are local unless the name already exists
            # in the current call frame. Global reads remain available.
            if self._scopes and statement.name in self._global_declarations[-1]:
                target = self.variables
                constant_names = self._constants
            else:
                target = next(
                    (scope for scope in reversed(self._scopes) if statement.name in scope),
                    None,
                )
                if target is None and self._scopes:
                    target = self._scopes[-1]
                elif target is None:
                    target = self.variables
                constant_names = self._constant_names_for_scope(target)

            if statement.name in target:
                if statement.name in constant_names:
                    raise RuntimeErrorNOVA(f"Impossible de modifier la constante '{statement.name}'.")
                previous = target[statement.name]
                if type(previous) is not type(value):
                    raise RuntimeErrorNOVA(
                        f"Le type de '{statement.name}' ne peut pas changer "
                        f"(ligne {statement.line})."
                    )
            target[statement.name] = value
            integer_types = self._integer_types_by_scope.setdefault(id(target), {})
            inferred_integer_type = self._runtime_integer_type(statement.value)
            if inferred_integer_type in _FIXED_WIDTH_INTEGER_BITS:
                integer_types[statement.name] = inferred_integer_type
            elif statement.name not in integer_types:
                integer_types.pop(statement.name, None)

    def _constant_names_for_scope(self, target: dict[str, Value]) -> set[str]:
        if target is self.variables:
            return self._constants
        for scope, constant_names in zip(self._scopes, self._scope_constants):
            if scope is target:
                return constant_names
        return set()

    def _find_scope(self, name: str) -> dict[str, Value] | None:
        if self._scopes and name in self._global_declarations[-1]:
            return self.variables if name in self.variables else None
        for scope in reversed(self._scopes):
            if name in scope:
                return scope
        if name in self.variables:
            return self.variables
        return None

    def _evaluate(self, expression: Expression) -> Value:
        if isinstance(expression, BooleanLiteral):
            return expression.value
        if isinstance(expression, NumberLiteral):
            return expression.value
        if isinstance(expression, TextLiteral):
            return expression.value
        if isinstance(expression, ListLiteral):
            values = [self._evaluate(element) for element in expression.elements]
            if any(value is None for value in values):
                raise RuntimeErrorNOVA("Une liste ne peut pas contenir de valeur Nothing.")
            return values
        if isinstance(expression, ObjectLiteral):
            declaration = self.types.get(expression.type_name)
            if declaration is None:
                raise RuntimeErrorNOVA(f"Type inconnu : '{expression.type_name}'.")
            expected = {
                item.name: item.value_type
                for item in self._get_type_properties(expression.type_name)
            }
            properties: dict[str, Value] = {}
            for property_name, property_expression in expression.properties:
                if property_name in properties:
                    raise RuntimeErrorNOVA(f"Propriété fournie deux fois : '{property_name}'.")
                if property_name not in expected:
                    raise RuntimeErrorNOVA(
                        f"Propriété inconnue '{property_name}' pour le type '{expression.type_name}'."
                    )
                value = self._evaluate(property_expression)
                self._check_type(
                    value, expected[property_name],
                    f"propriété '{property_name}' de '{expression.type_name}'"
                )
                properties[property_name] = value
            missing = set(expected) - set(properties)
            if missing:
                missing_names = ", ".join(sorted(missing))
                raise RuntimeErrorNOVA(
                    f"Propriété(s) obligatoire(s) manquante(s) pour '{expression.type_name}' : {missing_names}."
                )
            return ObjectValue(expression.type_name, properties)
        if isinstance(expression, IndexExpression):
            collection = self._evaluate(expression.collection)
            index = self._evaluate(expression.index)
            if not isinstance(collection, list):
                raise RuntimeErrorNOVA("L'indexation attend une liste.")
            if isinstance(index, bool) or not isinstance(index, int):
                raise RuntimeErrorNOVA("L'index d'une liste doit être un entier.")
            if index < 0 or index >= len(collection):
                raise RuntimeErrorNOVA(f"Index de liste hors limites : {index}.")
            return collection[index]
        if isinstance(expression, VariableReference):
            scope = self._find_scope(expression.name)
            if scope is None:
                raise RuntimeErrorNOVA(f"Variable inconnue : '{expression.name}'.")
            return scope[expression.name]
        if isinstance(expression, CallExpression):
            if expression.name == "get":
                return self._get_property(expression)
            if expression.name in ("native_region", "native_region_size", "native_region_read", "native_region_write", "native_region_free"):
                return self._native_region_builtin(expression)
            if expression.name in ("buffer_read_int", "buffer_write_int"):
                return self._buffer_integer_builtin(expression)
            if expression.name in ("buffer_size", "buffer_read", "buffer_write", "buffer_append"):
                return self._buffer_builtin(expression)
            if expression.name in ("to_le_bytes", "to_be_bytes", "from_le_bytes", "from_be_bytes"):
                return self._byte_array_builtin(expression)
            if expression.name in ("byte_swap", "bit_and", "bit_or", "bit_xor", "bit_not", "shift_left", "shift_right", "bit_test", "bit_set", "bit_clear", "bit_toggle", "extract_bits", "insert_bits"):
                return self._bitwise_builtin(expression)
            if expression.name in ("size_of", "align_of", "offset_of", "field_size_of", "field_align_of"):
                return self._memory_layout_builtin(expression)
            if expression.name in ("ref", "ref_const", "ref_as", "ref_const_as", "field_ref", "deref", "store"):
                return self._pointer_builtin(expression)
            return self._call_function(expression)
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
            if expression.operator == "==":
                right = self._evaluate(expression.right)
                return type(left) is type(right) and left == right
            if expression.operator == "===":
                right = self._evaluate(expression.right)
                if not isinstance(left, ObjectValue) or not isinstance(right, ObjectValue):
                    raise RuntimeErrorNOVA("L'opérateur '===' attend deux objets.")
                return left is right

            right = self._evaluate(expression.right)
            if (
                expression.operator == "+"
                and isinstance(left, str)
                and isinstance(right, str)
            ):
                return left + right
            if (
                isinstance(left, bool)
                or isinstance(right, bool)
                or not isinstance(left, (int, float))
                or not isinstance(right, (int, float))
            ):
                raise RuntimeErrorNOVA(
                    f"L'opérateur '{expression.operator}' attend deux nombres "
                    "ou, pour '+', deux textes."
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

    def _read_reference(self, reference: ReferenceValue) -> Value:
        if reference.field_owner is not None and reference.field_name is not None:
            if reference.field_name not in reference.field_owner.properties:
                raise RuntimeErrorNOVA("Référence invalide : le champ ciblé n'existe plus.")
            return reference.field_owner.properties[reference.field_name]
        return reference.scope[reference.name]

    def _pointer_builtin(self, call: CallExpression) -> Value:
        expected = 2 if call.name in ("store", "ref_as", "ref_const_as", "field_ref") else 1
        if len(call.arguments) != expected or any(
            argument.name is not None for argument in call.arguments
        ):
            raise RuntimeErrorNOVA(
                f"'{call.name}' attend {expected} argument(s) positionnel(s)."
            )

        if call.name == "field_ref":
            parent = self._evaluate(call.arguments[0].value)
            field_expression = call.arguments[1].value
            if not isinstance(parent, ReferenceValue) or parent.pointee_type not in self.types:
                raise RuntimeErrorNOVA("'field_ref' attend un pointeur typé vers une structure.")
            if parent.name not in parent.scope:
                raise RuntimeErrorNOVA("Référence invalide : la variable ciblée n'existe plus.")
            if parent.scope is not self.variables and not any(
                parent.scope is scope for scope in self._scopes
            ):
                raise RuntimeErrorNOVA("Référence invalide : la portée ciblée n'est plus active.")
            if not isinstance(field_expression, TextLiteral):
                raise RuntimeErrorNOVA("Le nom du champ doit être fourni sous forme de texte.")
            owner = self._read_reference(parent)
            if not isinstance(owner, ObjectValue):
                raise RuntimeErrorNOVA("Le pointeur ne référence pas une structure.")
            field_name = field_expression.value
            declarations = self._get_type_properties(owner.type_name)
            property_declaration = next(
                (item for item in declarations if item.name == field_name),
                None,
            )
            if property_declaration is None:
                raise RuntimeErrorNOVA(
                    f"Champ inconnu '{field_name}' dans la structure '{owner.type_name}'."
                )
            pointee_type = property_declaration.value_type
            if pointee_type not in _FIXED_WIDTH_INTEGER_BITS and pointee_type not in self.types:
                raise RuntimeErrorNOVA(
                    f"Le champ '{field_name}' n'a pas de type adressable par un pointeur typé."
                )
            return ReferenceValue(
                parent.scope,
                parent.name,
                readonly=parent.readonly,
                pointee_type=pointee_type,
                field_owner=owner,
                field_name=field_name,
            )

        if call.name in ("ref", "ref_const", "ref_as", "ref_const_as"):
            target = call.arguments[0].value
            if not isinstance(target, VariableReference):
                raise RuntimeErrorNOVA(
                    "'ref' attend directement le nom d'une variable."
                )
            scope = self._find_scope(target.name)
            if scope is None:
                raise RuntimeErrorNOVA(
                    f"Variable inconnue pour créer une référence : '{target.name}'."
                )
            is_const_call = call.name in ("ref_const", "ref_const_as")
            is_typed_call = call.name in ("ref_as", "ref_const_as")
            pointee_type = None
            if is_typed_call:
                type_expression = call.arguments[1].value
                if not isinstance(type_expression, TextLiteral):
                    raise RuntimeErrorNOVA("Le type pointé doit être fourni sous forme de texte.")
                pointee_type = type_expression.value
                current_value = scope[target.name]
                if pointee_type in _FIXED_WIDTH_INTEGER_BITS:
                    compatible = _fits_fixed_width_integer(current_value, pointee_type)
                elif pointee_type in self.types:
                    compatible = (
                        isinstance(current_value, ObjectValue)
                        and self._is_subtype(current_value.type_name, pointee_type)
                    )
                else:
                    compatible = False
                if not compatible:
                    raise RuntimeErrorNOVA("La variable ne correspond pas au type pointé demandé.")
            is_constant = target.name in self._constant_names_for_scope(scope)
            if is_constant and not is_const_call:
                raise RuntimeErrorNOVA(
                    f"Impossible de créer une référence modifiable vers la constante '{target.name}'."
                )
            return ReferenceValue(scope, target.name, readonly=(is_const_call or is_constant), pointee_type=pointee_type)

        reference = self._evaluate(call.arguments[0].value)
        if not isinstance(reference, ReferenceValue):
            raise RuntimeErrorNOVA(
                f"'{call.name}' attend une référence créée avec 'ref'."
            )
        if reference.name not in reference.scope:
            raise RuntimeErrorNOVA(
                f"Référence invalide : la variable '{reference.name}' n'existe plus."
            )
        if reference.scope is not self.variables and not any(
            reference.scope is scope for scope in self._scopes
        ):
            raise RuntimeErrorNOVA(
                f"Référence invalide : la portée de '{reference.name}' n'est plus active."
            )

        if call.name == "deref":
            return self._read_reference(reference)

        if reference.readonly:
            raise RuntimeErrorNOVA("Impossible de modifier une valeur via une référence en lecture seule.")
        value = self._evaluate(call.arguments[1].value)
        if value is None:
            raise RuntimeErrorNOVA("Une référence ne peut pas recevoir Nothing.")
        previous = self._read_reference(reference)
        if reference.pointee_type is not None:
            if reference.pointee_type in _FIXED_WIDTH_INTEGER_BITS:
                compatible = _fits_fixed_width_integer(value, reference.pointee_type)
            elif reference.pointee_type in self.types:
                compatible = (
                    isinstance(value, ObjectValue)
                    and self._is_subtype(value.type_name, reference.pointee_type)
                )
            else:
                compatible = False
            if not compatible:
                raise RuntimeErrorNOVA("La valeur écrite dépasse les limites ou ne respecte pas le type pointé.")
        if type(previous) is not type(value):
            raise RuntimeErrorNOVA(
                f"Type incompatible lors de l'écriture via la référence '{reference.name}'."
            )
        if reference.name in self._constant_names_for_scope(reference.scope):
            raise RuntimeErrorNOVA(
                f"Impossible de modifier la constante '{reference.name}' via une référence."
            )
        if reference.field_owner is not None and reference.field_name is not None:
            reference.field_owner.properties[reference.field_name] = value
        else:
            reference.scope[reference.name] = value
        return None

    def _get_property(self, call: CallExpression) -> Value:
        if len(call.arguments) != 2 or any(
            argument.name is not None for argument in call.arguments
        ):
            raise RuntimeErrorNOVA("'get' attend deux arguments positionnels : objet et nom de propriété.")
        instance = self._evaluate(call.arguments[0].value)
        property_name = self._evaluate(call.arguments[1].value)
        if not isinstance(instance, ObjectValue):
            raise RuntimeErrorNOVA("Le premier argument de 'get' doit être un objet.")
        if not isinstance(property_name, str):
            raise RuntimeErrorNOVA("Le nom de propriété donné à 'get' doit être du texte.")
        if property_name not in instance.properties:
            raise RuntimeErrorNOVA(
                f"Propriété inconnue '{property_name}' pour le type '{instance.type_name}'."
            )
        return instance.properties[property_name]

    def _call_function(self, call: CallExpression) -> Value:
        function_name = call.name
        implicit_receiver: ObjectValue | None = None
        if "." in call.name:
            receiver_name, method_name = call.name.split(".", 1)
            receiver_scope = self._find_scope(receiver_name)
            receiver = (
                receiver_scope.get(receiver_name)
                if receiver_scope is not None else None
            )
            if isinstance(receiver, ObjectValue):
                implicit_receiver = receiver
                method_owner = self._find_method_owner(
                    receiver.type_name, method_name
                )
                if method_owner is not None:
                    function_name = f"{method_owner}.{method_name}"
                else:
                    function_name = f"{receiver.type_name}.{method_name}"

        overloads = self.functions.get(function_name)
        if not overloads:
            if implicit_receiver is not None:
                raise RuntimeErrorNOVA(
                    f"Méthode inconnue : '{implicit_receiver.type_name}.{call.name.split('.', 1)[1]}'."
                )
            raise RuntimeErrorNOVA(f"Fonction inconnue : '{call.name}'.")
        if self._call_depth >= MAX_CALL_DEPTH:
            raise RuntimeErrorNOVA("Profondeur maximale d'appel de fonction dépassée.")

        evaluated_arguments = [
            (argument.name, self._evaluate(argument.value))
            for argument in call.arguments
        ]
        if implicit_receiver is not None:
            evaluated_arguments.insert(0, (None, implicit_receiver))
        matches: list[tuple[FunctionDeclaration, dict[int, Value]]] = []
        shape_matched = False

        for function in overloads:
            declaration = function.declaration
            bound: dict[int, Value] = {}
            positional_index = 0
            named_started = False
            valid = True

            for argument_name, value in evaluated_arguments:
                if argument_name is None:
                    if named_started or positional_index >= len(declaration.parameters):
                        valid = False
                        break
                    parameter_index = positional_index
                    positional_index += 1
                else:
                    named_started = True
                    parameter_index = next(
                        (
                            index for index, parameter in enumerate(declaration.parameters)
                            if parameter.name == argument_name
                        ),
                        -1,
                    )
                    if parameter_index == -1:
                        valid = False
                        break

                if parameter_index in bound:
                    valid = False
                    break
                bound[parameter_index] = value

            if not valid:
                continue

            if any(
                index not in bound and parameter.default_value is None
                for index, parameter in enumerate(declaration.parameters)
            ):
                continue

            shape_matched = True
            if any(
                not self._matches_type(
                    bound[index], declaration.parameters[index].value_type
                )
                for index in bound
            ):
                continue

            matches.append((declaration, bound))

        if not matches:
            if shape_matched:
                raise RuntimeErrorNOVA(
                    f"Type incorrect pour les arguments de '{call.name}'."
                )
            if all(name is None for name, _ in evaluated_arguments):
                minimum_required = min(
                    sum(parameter.default_value is None for parameter in item.declaration.parameters)
                    for item in overloads
                )
                maximum_allowed = max(
                    len(item.declaration.parameters) for item in overloads
                )
                received = len(evaluated_arguments)
                if received < minimum_required:
                    raise RuntimeErrorNOVA(
                        f"'{call.name}' attend {minimum_required} argument(s), {received} reçu(s)."
                    )
                if received > maximum_allowed:
                    raise RuntimeErrorNOVA(
                        f"'{call.name}' accepte au maximum {maximum_allowed} argument(s), {received} reçu(s)."
                    )
            raise RuntimeErrorNOVA(
                f"Arguments invalides pour '{call.name}' : noms, nombre ou valeurs manquantes."
            )
        if len(matches) > 1:
            def argument_types_for(
                declaration: FunctionDeclaration
            ) -> list[str]:
                expected_types: list[str] = []
                positional_index = 0
                for argument_name, _ in evaluated_arguments:
                    if argument_name is None:
                        parameter_index = positional_index
                        positional_index += 1
                    else:
                        parameter_index = next(
                            index for index, parameter in enumerate(declaration.parameters)
                            if parameter.name == argument_name
                        )
                    expected_types.append(
                        declaration.parameters[parameter_index].value_type
                    )
                return expected_types

            def is_more_specific(
                candidate: FunctionDeclaration,
                other: FunctionDeclaration,
            ) -> bool:
                candidate_types = argument_types_for(candidate)
                other_types = argument_types_for(other)
                if len(candidate_types) != len(other_types):
                    return False
                strictly_more_specific = False
                for candidate_type, other_type in zip(candidate_types, other_types):
                    if candidate_type == other_type:
                        continue
                    if (
                        candidate_type in self.types
                        and other_type in self.types
                        and self._is_subtype(candidate_type, other_type)
                    ):
                        strictly_more_specific = True
                    else:
                        return False
                return strictly_more_specific

            best = [
                candidate
                for candidate, _ in matches
                if all(
                    candidate is other
                    or is_more_specific(candidate, other)
                    for other, _ in matches
                )
            ]
            if len(best) != 1:
                raise RuntimeErrorNOVA(
                    f"Appel ambigu : plusieurs surcharges de '{call.name}' correspondent."
                )
            matches = [
                match for match in matches if match[0] is best[0]
            ]

        declaration, bound_arguments = matches[0]
        local_scope: dict[str, Value] = {}
        self._scopes.append(local_scope)
        self._integer_types_by_scope[id(local_scope)] = {}
        self._scope_constants.append(set())
        self._global_declarations.append(set())
        self._call_depth += 1
        caller_loop_depth = self._loop_depth
        self._loop_depth = 0
        returned = False
        result: Value = None

        try:
            for index, parameter in enumerate(declaration.parameters):
                if index in bound_arguments:
                    value = bound_arguments[index]
                else:
                    value = self._evaluate(parameter.default_value)
                self._check_type(
                    value, parameter.value_type, f"paramètre '{parameter.name}'"
                )
                local_scope[parameter.name] = value
                if parameter.value_type in _FIXED_WIDTH_INTEGER_BITS:
                    self._integer_types_by_scope[id(local_scope)][parameter.name] = parameter.value_type

            try:
                self._execute_statements(declaration.body)
            except _ReturnSignal as signal:
                returned = True
                result = signal.value
        finally:
            self._call_depth -= 1
            self._loop_depth = caller_loop_depth
            self._scopes.pop()
            self._integer_types_by_scope.pop(id(local_scope), None)
            self._scope_constants.pop()
            self._global_declarations.pop()

        if declaration.return_type == "Nothing":
            if returned:
                raise RuntimeErrorNOVA(
                    f"La fonction '{call.name}' est déclarée returns Nothing "
                    "et ne doit pas renvoyer de valeur."
                )
            return None

        if not returned:
            raise RuntimeErrorNOVA(f"La fonction '{call.name}' doit renvoyer une valeur.")
        self._check_type(result, declaration.return_type, f"résultat de '{call.name}'")
        return result

    def _get_type_lineage(
        self, type_name: str, active: tuple[str, ...] = ()
    ) -> list[TypeDeclaration]:
        declaration = self.types.get(type_name)
        if declaration is None:
            return []
        if type_name in active:
            chain = " -> ".join((*active, type_name))
            raise RuntimeErrorNOVA(f"Cycle d'héritage détecté : {chain}.")
        lineage = [declaration]
        for parent_name in declaration.base_types:
            lineage.extend(
                self._get_type_lineage(parent_name, (*active, type_name))
            )
        return lineage

    @staticmethod
    def _align_up(value: int, alignment: int) -> int:
        return (value + alignment - 1) // alignment * alignment

    def _compute_type_layout(self, type_name: str, active=None):
        if type_name not in self.types:
            raise RuntimeErrorNOVA(f"Type inconnu pour le calcul mémoire : '{type_name}'.")
        active = set() if active is None else active
        if type_name in active:
            raise RuntimeErrorNOVA(f"Disposition mémoire récursive non prise en charge pour '{type_name}'.")
        active.add(type_name)
        offsets = {}
        cursor = 0
        aggregate_alignment = 1
        try:
            properties = self._get_type_properties(type_name)
            if not properties:
                raise RuntimeErrorNOVA(f"Le type '{type_name}' ne possède aucun champ calculable en mémoire.")
            for prop in properties:
                field_type = prop.value_type
                if field_type in _FIXED_WIDTH_INTEGER_BITS:
                    field_size = _FIXED_WIDTH_INTEGER_BITS[field_type] // 8
                    field_alignment = field_size
                elif field_type in self.types:
                    field_size, field_alignment, _ = self._compute_type_layout(field_type, active)
                else:
                    raise RuntimeErrorNOVA(
                        f"Le champ '{prop.name}' de '{type_name}' utilise le type "
                        f"'{field_type}', dont la disposition mémoire n'est pas définie."
                    )
                cursor = self._align_up(cursor, field_alignment)
                offsets[prop.name] = cursor
                cursor += field_size
                aggregate_alignment = max(aggregate_alignment, field_alignment)
            return self._align_up(cursor, aggregate_alignment), aggregate_alignment, offsets
        finally:
            active.remove(type_name)

    def _compute_field_layout(self, type_name: str, field_name: str) -> tuple[int, int]:
        self._compute_type_layout(type_name)
        properties = {
            prop.name: prop for prop in self._get_type_properties(type_name)
        }
        if field_name not in properties:
            raise RuntimeErrorNOVA(
                f"Champ inconnu '{field_name}' dans le type '{type_name}'."
            )
        field_type = properties[field_name].value_type
        if field_type in _FIXED_WIDTH_INTEGER_BITS:
            size = _FIXED_WIDTH_INTEGER_BITS[field_type] // 8
            return size, size
        if field_type in self.types:
            size, alignment, _ = self._compute_type_layout(field_type)
            return size, alignment
        raise RuntimeErrorNOVA(
            f"Le champ '{field_name}' de '{type_name}' utilise le type "
            f"'{field_type}', dont la disposition mémoire n'est pas définie."
        )

    def _runtime_integer_type(self, expression: Expression) -> str | None:
        if isinstance(expression, VariableReference):
            scope = self._find_scope(expression.name)
            if scope is None:
                return None
            return self._integer_types_by_scope.get(id(scope), {}).get(expression.name)
        if isinstance(expression, CallExpression):
            if expression.name == "buffer_read_int" and len(expression.arguments) >= 3:
                type_expression = expression.arguments[2].value
                return type_expression.value if isinstance(type_expression, TextLiteral) and type_expression.value in _FIXED_WIDTH_INTEGER_BITS else None
            if expression.name in ("byte_swap", "bit_and", "bit_or", "bit_xor", "bit_not", "shift_left", "shift_right", "bit_test", "bit_set", "bit_clear", "bit_toggle", "extract_bits", "insert_bits"):
                return self._runtime_integer_type(expression.arguments[0].value) if expression.arguments else None
            if expression.name == "deref" and expression.arguments:
                pointer = self._evaluate(expression.arguments[0].value)
                return pointer.pointee_type if isinstance(pointer, ReferenceValue) else None
            if expression.name == "field_ref":
                pointer = self._evaluate(expression)
                return pointer.pointee_type if isinstance(pointer, ReferenceValue) else None
            overloads = self.functions.get(expression.name, [])
            return next(
                (
                    item.declaration.return_type
                    for item in overloads
                    if item.declaration.return_type in _FIXED_WIDTH_INTEGER_BITS
                ),
                None,
            )
        return None

    def _byte_array_builtin(self, call: CallExpression) -> Value:
        is_encode = call.name in ("to_le_bytes", "to_be_bytes")
        expected = 1 if is_encode else 2
        if len(call.arguments) != expected or any(
            argument.name is not None for argument in call.arguments
        ):
            raise RuntimeErrorNOVA(
                f"'{call.name}' attend {expected} argument(s) positionnel(s)."
            )
        if is_encode:
            value = self._evaluate(call.arguments[0].value)
            type_name = self._runtime_integer_type(call.arguments[0].value)
            if type_name not in _FIXED_WIDTH_INTEGER_BITS or not _fits_fixed_width_integer(value, type_name):
                raise RuntimeErrorNOVA(
                    f"'{call.name}' exige un entier signé ou non signé de largeur fixe."
                )
            byte_count = _FIXED_WIDTH_INTEGER_BITS[type_name] // 8
            byteorder = "little" if call.name == "to_le_bytes" else "big"
            return list(value.to_bytes(byte_count, byteorder, signed=type_name.startswith("i")))
        raw_bytes = self._evaluate(call.arguments[0].value)
        type_expression = call.arguments[1].value
        if not isinstance(raw_bytes, list):
            raise RuntimeErrorNOVA(f"Le premier argument de '{call.name}' doit être une liste d'octets.")
        if not isinstance(type_expression, TextLiteral):
            raise RuntimeErrorNOVA("Le type cible doit être fourni sous forme de texte.")
        type_name = type_expression.value
        if type_name not in _FIXED_WIDTH_INTEGER_BITS:
            raise RuntimeErrorNOVA(f"Type entier fixe inconnu : '{type_name}'.")
        expected_bytes = _FIXED_WIDTH_INTEGER_BITS[type_name] // 8
        if len(raw_bytes) != expected_bytes:
            raise RuntimeErrorNOVA(
                f"'{call.name}' attend exactement {expected_bytes} octet(s) pour '{type_name}', "
                f"{len(raw_bytes)} reçu(s)."
            )
        if any(isinstance(byte, bool) or not isinstance(byte, int) or byte < 0 or byte > 255 for byte in raw_bytes):
            raise RuntimeErrorNOVA("Chaque élément de la liste doit être un octet compris entre 0 et 255.")
        byteorder = "little" if call.name == "from_le_bytes" else "big"
        return int.from_bytes(bytes(raw_bytes), byteorder, signed=type_name.startswith("i"))

    def _buffer_builtin(self, call: CallExpression) -> Value:
        counts = {"buffer_size": 1, "buffer_read": 3, "buffer_write": 3, "buffer_append": 2}
        expected = counts[call.name]
        if len(call.arguments) != expected or any(
            argument.name is not None for argument in call.arguments
        ):
            raise RuntimeErrorNOVA(
                f"'{call.name}' attend {expected} argument(s) positionnel(s)."
            )
        buffer = self._evaluate(call.arguments[0].value)
        if not isinstance(buffer, list):
            raise RuntimeErrorNOVA(f"Le premier argument de '{call.name}' doit être une liste d'octets.")
        if any(
            isinstance(byte, bool) or not isinstance(byte, int) or byte < 0 or byte > 255
            for byte in buffer
        ):
            raise RuntimeErrorNOVA("Le tampon contient une valeur qui n'est pas un octet (0 à 255).")
        if call.name == "buffer_size":
            return len(buffer)

        if call.name == "buffer_append":
            additions = self._evaluate(call.arguments[1].value)
            if not isinstance(additions, list):
                raise RuntimeErrorNOVA("Les octets à ajouter doivent être fournis dans une liste.")
            if any(
                isinstance(byte, bool) or not isinstance(byte, int) or byte < 0 or byte > 255
                for byte in additions
            ):
                raise RuntimeErrorNOVA("Chaque élément ajouté doit être un octet compris entre 0 et 255.")
            buffer.extend(additions)
            return len(buffer)

        offset = self._evaluate(call.arguments[1].value)
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise RuntimeErrorNOVA("L'offset du tampon doit être un entier positif ou nul.")
        if call.name == "buffer_read":
            length = self._evaluate(call.arguments[2].value)
            if isinstance(length, bool) or not isinstance(length, int) or length < 0:
                raise RuntimeErrorNOVA("La longueur à lire doit être un entier positif ou nul.")
            end = offset + length
            if end > len(buffer):
                raise RuntimeErrorNOVA("Lecture du tampon hors limites.")
            return list(buffer[offset:end])

        additions = self._evaluate(call.arguments[2].value)
        if not isinstance(additions, list):
            raise RuntimeErrorNOVA("Les octets à écrire doivent être fournis dans une liste.")
        if any(
            isinstance(byte, bool) or not isinstance(byte, int) or byte < 0 or byte > 255
            for byte in additions
        ):
            raise RuntimeErrorNOVA("Chaque octet écrit doit être compris entre 0 et 255.")
        end = offset + len(additions)
        if end > len(buffer):
            raise RuntimeErrorNOVA("Écriture du tampon hors limites : agrandissez-le avec 'buffer_append'.")
        buffer[offset:end] = additions
        return len(additions)

    def _native_region_builtin(self, call: CallExpression) -> Value:
        counts = {"native_region": 2, "native_region_size": 1, "native_region_read": 3, "native_region_write": 3, "native_region_free": 1}
        expected = counts[call.name]
        if len(call.arguments) != expected or any(arg.name is not None for arg in call.arguments):
            raise RuntimeErrorNOVA(f"'{call.name}' attend {expected} argument(s) positionnel(s).")
        if call.name == "native_region":
            size = self._evaluate(call.arguments[0].value)
            mode_expr = call.arguments[1].value
            if isinstance(size, bool) or not isinstance(size, int) or size <= 0:
                raise RuntimeErrorNOVA("La taille d'une région native doit être un entier strictement positif.")
            if size > 67_108_864:
                raise RuntimeErrorNOVA("La taille dépasse la limite de sécurité de 64 Mio.")
            if not isinstance(mode_expr, TextLiteral) or mode_expr.value not in ("read_write", "read_only", "write_only"):
                raise RuntimeErrorNOVA("Permission invalide : utilisez <@read_write>, <@read_only> ou <@write_only>.")
            try:
                storage = (ctypes.c_ubyte * size)()
            except (MemoryError, OverflowError, OSError) as error:
                raise RuntimeErrorNOVA(f"Allocation native impossible : {error}.") from error
            return NativeRegionValue(storage, size, mode_expr.value)
        region = self._evaluate(call.arguments[0].value)
        if not isinstance(region, NativeRegionValue):
            raise RuntimeErrorNOVA("L'argument doit être une région mémoire native.")
        if region.released or region.storage is None:
            raise RuntimeErrorNOVA("La région mémoire a déjà été libérée.")
        if call.name == "native_region_size":
            return region.size
        if call.name == "native_region_free":
            region.storage = None
            region.released = True
            return True
        offset = self._evaluate(call.arguments[1].value)
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise RuntimeErrorNOVA("L'offset natif doit être un entier positif ou nul.")
        if call.name == "native_region_read":
            if region.permissions == "write_only":
                raise RuntimeErrorNOVA("La région ne possède pas la permission de lecture.")
            length = self._evaluate(call.arguments[2].value)
            if isinstance(length, bool) or not isinstance(length, int) or length < 0:
                raise RuntimeErrorNOVA("La longueur native doit être un entier positif ou nul.")
            end = offset + length
            if end > region.size:
                raise RuntimeErrorNOVA("Lecture native hors limites.")
            storage = region.storage
            return [int(storage[index]) for index in range(offset, end)]
        if region.permissions == "read_only":
            raise RuntimeErrorNOVA("La région ne possède pas la permission d'écriture.")
        additions = self._evaluate(call.arguments[2].value)
        if not isinstance(additions, list) or any(isinstance(byte, bool) or not isinstance(byte, int) or byte < 0 or byte > 255 for byte in additions):
            raise RuntimeErrorNOVA("Les données natives doivent être une liste d'octets (0 à 255).")
        end = offset + len(additions)
        if end > region.size:
            raise RuntimeErrorNOVA("Écriture native hors limites.")
        storage = region.storage
        for index, byte in enumerate(additions, start=offset):
            storage[index] = byte
        return len(additions)

    def _buffer_integer_builtin(self, call: CallExpression) -> Value:
        if len(call.arguments) != 4 or any(argument.name is not None for argument in call.arguments):
            raise RuntimeErrorNOVA(f"'{call.name}' attend 4 arguments positionnels.")
        buffer = self._evaluate(call.arguments[0].value)
        offset = self._evaluate(call.arguments[1].value)
        if not isinstance(buffer, list):
            raise RuntimeErrorNOVA("Le premier argument doit être une liste d'octets.")
        if any(isinstance(byte, bool) or not isinstance(byte, int) or byte < 0 or byte > 255 for byte in buffer):
            raise RuntimeErrorNOVA("Le tampon contient une valeur qui n'est pas un octet (0 à 255).")
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise RuntimeErrorNOVA("L'offset du tampon doit être un entier positif ou nul.")
        if call.name == "buffer_read_int":
            type_expression = call.arguments[2].value
            if not isinstance(type_expression, TextLiteral) or type_expression.value not in _FIXED_WIDTH_INTEGER_BITS:
                raise RuntimeErrorNOVA("Le type cible doit être un entier fixe (u8 à u64 ou i8 à i64).")
            type_name = type_expression.value
            endian_expression = call.arguments[3].value
        else:
            value_expression = call.arguments[2].value
            value = self._evaluate(value_expression)
            type_name = self._runtime_integer_type(value_expression)
            if type_name not in _FIXED_WIDTH_INTEGER_BITS or not _fits_fixed_width_integer(value, type_name):
                raise RuntimeErrorNOVA("La valeur à écrire doit être un entier de largeur fixe.")
            endian_expression = call.arguments[3].value
        if not isinstance(endian_expression, TextLiteral) or endian_expression.value not in ("little", "big"):
            raise RuntimeErrorNOVA("L'ordre des octets doit être <@little> ou <@big>.")
        byte_count = _FIXED_WIDTH_INTEGER_BITS[type_name] // 8
        end = offset + byte_count
        if end > len(buffer):
            raise RuntimeErrorNOVA("Accès entier au tampon hors limites.")
        byteorder = endian_expression.value
        if call.name == "buffer_read_int":
            return int.from_bytes(bytes(buffer[offset:end]), byteorder, signed=type_name.startswith("i"))
        buffer[offset:end] = value.to_bytes(byte_count, byteorder, signed=type_name.startswith("i"))
        return byte_count

    def _normalize_fixed_width_result(self, value: int, type_name: str) -> int:
        bits = _FIXED_WIDTH_INTEGER_BITS[type_name]
        mask = (1 << bits) - 1
        normalized = value & mask
        if type_name.startswith("i") and normalized & (1 << (bits - 1)):
            normalized -= 1 << bits
        return normalized

    def _bitwise_builtin(self, call: CallExpression) -> Value:
        counts = {
            "byte_swap": 1,
            "bit_not": 1,
            "bit_and": 2, "bit_or": 2, "bit_xor": 2,
            "shift_left": 2, "shift_right": 2,
            "bit_test": 2, "bit_set": 2, "bit_clear": 2, "bit_toggle": 2,
            "extract_bits": 3, "insert_bits": 4,
        }
        expected = counts[call.name]
        if len(call.arguments) != expected or any(
            argument.name is not None for argument in call.arguments
        ):
            raise RuntimeErrorNOVA(
                f"'{call.name}' attend {expected} argument(s) positionnel(s)."
            )
        values = [self._evaluate(argument.value) for argument in call.arguments]
        left = values[0]
        if not isinstance(left, int) or isinstance(left, bool):
            raise RuntimeErrorNOVA("Les opérations binaires exigent un entier de largeur fixe.")
        type_name = self._runtime_integer_type(call.arguments[0].value)
        if type_name not in _FIXED_WIDTH_INTEGER_BITS:
            raise RuntimeErrorNOVA("Le premier argument doit conserver un type entier fixe (u8 à u64 ou i8 à i64).")
        bits = _FIXED_WIDTH_INTEGER_BITS[type_name]
        full_mask = (1 << bits) - 1

        def checked_index(value: Value, label: str) -> int:
            if not isinstance(value, int) or isinstance(value, bool):
                raise RuntimeErrorNOVA(f"{label} doit être un entier.")
            if value < 0 or value >= bits:
                raise RuntimeErrorNOVA(
                    f"{label} doit être compris entre 0 et {bits - 1} pour '{type_name}'."
                )
            return value

        if call.name == "byte_swap":
            byte_count = bits // 8
            raw = left & full_mask
            swapped = int.from_bytes(raw.to_bytes(byte_count, "little"), "big")
            return self._normalize_fixed_width_result(swapped, type_name)

        if call.name == "bit_not":
            return self._normalize_fixed_width_result(~left, type_name)

        if call.name in ("bit_test", "bit_set", "bit_clear", "bit_toggle"):
            index = checked_index(values[1], "L'index du bit")
            bit_mask = 1 << index
            if call.name == "bit_test":
                return bool((left & full_mask) & bit_mask)
            if call.name == "bit_set":
                result = (left & full_mask) | bit_mask
            elif call.name == "bit_clear":
                result = (left & full_mask) & ~bit_mask
            else:
                result = (left & full_mask) ^ bit_mask
            return self._normalize_fixed_width_result(result, type_name)

        if call.name in ("extract_bits", "insert_bits"):
            offset = checked_index(values[1], "Le décalage du champ")
            width = values[2]
            if not isinstance(width, int) or isinstance(width, bool) or width <= 0 or offset + width > bits:
                raise RuntimeErrorNOVA(
                    f"La largeur du champ doit être positive et rester dans les {bits} bits de '{type_name}'."
                )
            field_mask = (1 << width) - 1
            if call.name == "extract_bits":
                result = ((left & full_mask) >> offset) & field_mask
                return self._normalize_fixed_width_result(result, type_name)
            field_value = values[3]
            if not isinstance(field_value, int) or isinstance(field_value, bool):
                raise RuntimeErrorNOVA("La valeur du champ doit être un entier.")
            if field_value < 0 or field_value > field_mask:
                raise RuntimeErrorNOVA(
                    f"La valeur du champ dépasse la capacité de {width} bit(s)."
                )
            shifted_mask = field_mask << offset
            result = ((left & full_mask) & ~shifted_mask) | (field_value << offset)
            return self._normalize_fixed_width_result(result, type_name)

        right = values[1]
        if not isinstance(right, int) or isinstance(right, bool):
            raise RuntimeErrorNOVA("Le second argument doit être un entier.")
        if call.name in ("shift_left", "shift_right"):
            if right < 0 or right >= bits:
                raise RuntimeErrorNOVA(
                    f"Le décalage doit être compris entre 0 et {bits - 1} pour '{type_name}'."
                )
            if call.name == "shift_left":
                result = (left << right) & full_mask
            elif type_name.startswith("u"):
                result = (left & full_mask) >> right
            else:
                result = left >> right
            return self._normalize_fixed_width_result(result, type_name)
        if not _fits_fixed_width_integer(right, type_name):
            raise RuntimeErrorNOVA(
                f"Le second argument doit respecter les limites du type '{type_name}'."
            )
        if call.name == "bit_and":
            result = left & right
        elif call.name == "bit_or":
            result = left | right
        else:
            result = left ^ right
        return self._normalize_fixed_width_result(result, type_name)

    def _memory_layout_builtin(self, call: CallExpression) -> Value:
        expected_count = 1 if call.name in ("size_of", "align_of") else 2
        if len(call.arguments) != expected_count or any(arg.name is not None for arg in call.arguments):
            raise RuntimeErrorNOVA(f"'{call.name}' attend {expected_count} argument(s) positionnel(s).")
        values = [self._evaluate(arg.value) for arg in call.arguments]
        if not isinstance(values[0], str):
            raise RuntimeErrorNOVA(f"Le premier argument de '{call.name}' doit être le nom du type en texte.")
        size, alignment, offsets = self._compute_type_layout(values[0])
        if call.name == "size_of":
            return size
        if call.name == "align_of":
            return alignment
        if not isinstance(values[1], str):
            raise RuntimeErrorNOVA(f"Le deuxième argument de '{call.name}' doit être le nom du champ en texte.")
        if call.name == "offset_of":
            if values[1] not in offsets:
                raise RuntimeErrorNOVA(f"Champ inconnu '{values[1]}' dans le type '{values[0]}'.")
            return offsets[values[1]]
        field_size, field_alignment = self._compute_field_layout(values[0], values[1])
        return field_size if call.name == "field_size_of" else field_alignment

    def _get_type_properties(
        self, type_name: str, include_self: bool = True
    ) -> list:
        lineage = self._get_type_lineage(type_name)
        if not include_self:
            lineage = lineage[1:]
        properties: dict[str, object] = {}
        for declaration in reversed(lineage):
            for property_declaration in declaration.properties:
                existing = properties.get(property_declaration.name)
                if existing is not None and existing.value_type != property_declaration.value_type:
                    raise RuntimeErrorNOVA(
                        f"Conflit d'héritage pour la propriété "
                        f"'{property_declaration.name}' dans '{type_name}'."
                    )
                properties[property_declaration.name] = property_declaration
        return list(properties.values())

    def _is_subtype(self, actual: str, expected: str) -> bool:
        return any(
            declaration.name == expected
            for declaration in self._get_type_lineage(actual)
        )

    def _find_method_owner(
        self, type_name: str, method_name: str
    ) -> str | None:
        for declaration in self._get_type_lineage(type_name):
            if f"{declaration.name}.{method_name}" in self.functions:
                return declaration.name
        return None

    def _matches_type(self, value: Value, expected: str) -> bool:
        if expected == "$":
            return isinstance(value, (int, float)) and not isinstance(value, bool)
        if expected in _FIXED_WIDTH_INTEGER_BITS:
            return _fits_fixed_width_integer(value, expected)
        if expected == "@":
            return isinstance(value, str)
        if expected == "Pointer":
            return isinstance(value, ReferenceValue) and not value.readonly
        if expected == "ConstPointer":
            return isinstance(value, ReferenceValue)
        if expected.startswith("Pointer_"):
            return isinstance(value, ReferenceValue) and not value.readonly and value.pointee_type == expected[8:]
        if expected.startswith("ConstPointer_"):
            return isinstance(value, ReferenceValue) and value.pointee_type == expected[13:]
        if expected in self.types:
            return (
                isinstance(value, ObjectValue)
                and self._is_subtype(value.type_name, expected)
            )
        return False

    def _check_type(self, value: Value, expected: str, context: str) -> None:
        if expected == "$":
            valid = isinstance(value, (int, float)) and not isinstance(value, bool)
        elif expected in _FIXED_WIDTH_INTEGER_BITS:
            valid = _fits_fixed_width_integer(value, expected)
        elif expected == "@":
            valid = isinstance(value, str)
        elif expected == "Pointer":
            valid = isinstance(value, ReferenceValue) and not value.readonly
        elif expected == "ConstPointer":
            valid = isinstance(value, ReferenceValue)
        elif expected == "NativeRegion":
            valid = isinstance(value, NativeRegionValue)
        elif expected.startswith("Pointer_"):
            valid = isinstance(value, ReferenceValue) and not value.readonly and value.pointee_type == expected[8:]
        elif expected.startswith("ConstPointer_"):
            valid = isinstance(value, ReferenceValue) and value.pointee_type == expected[13:]
        elif expected in self.types:
            valid = (
                isinstance(value, ObjectValue)
                and self._is_subtype(value.type_name, expected)
            )
        else:
            valid = False
        if not valid:
            raise RuntimeErrorNOVA(
                f"Type incorrect pour {context} : type attendu {expected}."
            )
