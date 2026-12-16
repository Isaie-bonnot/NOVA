"""Declaration and expression-level semantic validation for NOVA."""
from .parser import (
    AddElementStatement, Assignment, BinaryExpression, BooleanLiteral,
    BreakStatement, CallExpression, CheckStatement, ConstantDeclaration,
    DeleteStatement, ExportStatement, Expression, ExpressionStatement,
    ForEachStatement, FunctionDeclaration, GlobalDeclaration, IfStatement,
    IndexExpression, ListLiteral, NumberLiteral, ObjectLiteral,
    ObjectMutationStatement, RepeatStatement, ResultStatement, SkipStatement,
    Statement, TextLiteral, TypeDeclaration, UnaryExpression,
    VariableReference, WhileStatement,
)

class SemanticError(ValueError):
    """Raised when a NOVA program is semantically inconsistent."""


_FIXED_WIDTH_INTEGER_TYPES = {f"{sign}{bits}" for sign in ("u", "i") for bits in (8, 16, 32, 64)}
_BUILTIN_TYPES = {"$", "@", "Nothing", "Boolean", "Pointer", "ConstPointer", "NativeRegion"} | _FIXED_WIDTH_INTEGER_TYPES | {f"{prefix}_{integer}" for prefix in ("Pointer", "ConstPointer") for integer in _FIXED_WIDTH_INTEGER_TYPES}


class SemanticAnalyzer:
    def analyze(self, statements: list[Statement]) -> None:
        self.types: dict[str, TypeDeclaration] = {}
        self.functions: dict[str, list[FunctionDeclaration]] = {}
        for statement in statements:
            if isinstance(statement, TypeDeclaration):
                if statement.name in self.types:
                    self._error(f"Type déjà déclaré : '{statement.name}'.", statement.line)
                self.types[statement.name] = statement
            elif isinstance(statement, FunctionDeclaration):
                self.functions.setdefault(statement.name, []).append(statement)
            elif isinstance(statement, ExportStatement):
                self.functions.setdefault(statement.declaration.name, []).append(statement.declaration)

        self._validate_types()
        self._strict_variable_names = False
        self._validate_function_signatures()
        self._strict_variable_names = True
        self._analyze_statements(statements, {}, expected_return=None)

    @staticmethod
    def _error(message: str, line: int) -> None:
        raise SemanticError(f"{message} (ligne {line}).")

    def _is_known_type(self, value_type: str) -> bool:
        if value_type in _BUILTIN_TYPES or value_type in self.types:
            return True
        for prefix in ("Pointer_", "ConstPointer_"):
            if value_type.startswith(prefix):
                pointee = value_type[len(prefix):]
                return pointee in _FIXED_WIDTH_INTEGER_TYPES or pointee in self.types
        return False

    def _validate_types(self) -> None:
        for declaration in self.types.values():
            for parent in declaration.base_types:
                if parent not in self.types:
                    self._error(
                        f"Type parent inconnu '{parent}' pour '{declaration.name}'.",
                        declaration.line,
                    )
            names: set[str] = set()
            for prop in declaration.properties:
                if prop.name in names:
                    self._error(
                        f"Propriété déclarée deux fois : '{prop.name}' dans '{declaration.name}'.",
                        declaration.line,
                    )
                names.add(prop.name)
                if not self._is_known_type(prop.value_type):
                    self._error(
                        f"Type inconnu '{prop.value_type}' pour la propriété "
                        f"'{prop.name}' de '{declaration.name}'.",
                        declaration.line,
                    )

        state: dict[str, int] = {}
        def visit(name: str, chain: list[str]) -> None:
            marker = state.get(name, 0)
            if marker == 1:
                self._error(
                    "Cycle d'héritage détecté : " + " -> ".join(chain + [name]) + ".",
                    self.types[name].line,
                )
            if marker == 2:
                return
            state[name] = 1
            for parent in self.types[name].base_types:
                visit(parent, chain + [name])
            state[name] = 2
        for name in self.types:
            visit(name, [])

    def _validate_function_signatures(self) -> None:
        for name, declarations in self.functions.items():
            signatures: set[tuple[str, ...]] = set()
            for function in declarations:
                for parameter in function.parameters:
                    if not self._is_known_type(parameter.value_type):
                        self._error(
                            f"Type inconnu '{parameter.value_type}' pour le paramètre "
                            f"'{parameter.name}' de '{name}'.",
                            function.line,
                        )
                if not self._is_known_type(function.return_type):
                    self._error(
                        f"Type de retour inconnu '{function.return_type}' pour '{name}'.",
                        function.line,
                    )
                signature = tuple(p.value_type for p in function.parameters)
                if signature in signatures:
                    self._error(
                        f"Surcharge dupliquée pour '{name}' avec les mêmes types de paramètres.",
                        function.line,
                    )
                signatures.add(signature)
                scope = {p.name: p.value_type for p in function.parameters}
                for parameter in function.parameters:
                    if parameter.default_value is not None:
                        actual = self._infer(parameter.default_value, scope, function.line)
                        if actual is not None and not self._assignable(actual, parameter.value_type):
                            self._error(
                                f"Valeur par défaut incompatible pour le paramètre "
                                f"'{parameter.name}' : '{actual}' au lieu de "
                                f"'{parameter.value_type}'.",
                                function.line,
                            )
                self._analyze_statements(
                    function.body, scope, expected_return=function.return_type
                )

    def _is_subtype(self, child: str, parent: str) -> bool:
        if child == parent:
            return True
        pending = list(self.types.get(child, TypeDeclaration("", [], 0)).base_types)
        seen: set[str] = set()
        while pending:
            current = pending.pop()
            if current == parent:
                return True
            if current not in seen and current in self.types:
                seen.add(current)
                pending.extend(self.types[current].base_types)
        return False

    def _is_numeric_type(self, value_type: str | None) -> bool:
        return value_type == "$" or value_type in _FIXED_WIDTH_INTEGER_TYPES

    def _assignable(self, actual: str, expected: str) -> bool:
        if actual == expected:
            return True
        if actual == "$" and expected in _FIXED_WIDTH_INTEGER_TYPES:
            return True
        return actual in self.types and expected in self.types and self._is_subtype(actual, expected)

    def _properties_for(self, type_name: str) -> dict[str, str]:
        result: dict[str, str] = {}
        declaration = self.types[type_name]
        for parent in declaration.base_types:
            result.update(self._properties_for(parent))
        result.update({p.name: p.value_type for p in declaration.properties})
        return result

    def _infer(self, expression: Expression, scope: dict[str, str], line: int) -> str | None:
        if isinstance(expression, NumberLiteral):
            return "$"
        if isinstance(expression, TextLiteral):
            return "@"
        if isinstance(expression, BooleanLiteral):
            return "Boolean"
        if isinstance(expression, VariableReference):
            if self._strict_variable_names and expression.name not in scope:
                self._error(f"Variable inconnue : '{expression.name}'.", line)
            return scope.get(expression.name)
        if isinstance(expression, ListLiteral):
            for item in expression.elements:
                self._infer(item, scope, line)
            return "List"
        if isinstance(expression, ObjectLiteral):
            if expression.type_name not in self.types:
                self._error(f"Type inconnu '{expression.type_name}' dans un objet.", line)
            expected = self._properties_for(expression.type_name)
            supplied: set[str] = set()
            for name, value in expression.properties:
                if name in supplied:
                    self._error(f"Propriété fournie deux fois : '{name}'.", line)
                supplied.add(name)
                if name not in expected:
                    self._error(
                        f"Propriété inconnue '{name}' pour le type '{expression.type_name}'.",
                        line,
                    )
                actual = self._infer(value, scope, line)
                if actual is not None and not self._assignable(actual, expected[name]):
                    self._error(
                        f"Type incompatible pour la propriété '{name}' : "
                        f"'{actual}' au lieu de '{expected[name]}'.",
                        line,
                    )
            missing = set(expected) - supplied
            if missing:
                self._error(
                    f"Propriété(s) obligatoire(s) manquante(s) pour "
                    f"'{expression.type_name}' : {', '.join(sorted(missing))}.",
                    line,
                )
            return expression.type_name
        if isinstance(expression, IndexExpression):
            collection = self._infer(expression.collection, scope, line)
            index = self._infer(expression.index, scope, line)
            if collection is not None and collection != "List":
                self._error("L'indexation attend une liste.", line)
            if index is not None and not self._is_numeric_type(index):
                self._error("L'index d'une liste doit être un nombre entier.", line)
            return None
        if isinstance(expression, UnaryExpression):
            operand = self._infer(expression.operand, scope, line)
            expected = "Boolean" if expression.operator == "not" else "$"
            if operand is not None and (operand != expected if expression.operator == "not" else not self._is_numeric_type(operand)):
                self._error(
                    f"L'opérateur '{expression.operator}' attend "
                    f"'{expected}', pas '{operand}'.",
                    line,
                )
            return expected
        if isinstance(expression, BinaryExpression):
            left = self._infer(expression.left, scope, line)
            right = self._infer(expression.right, scope, line)
            operator = expression.operator
            if operator in ("and", "or"):
                if left is not None and right is not None:
                    if left != "Boolean" or right != "Boolean":
                        self._error(f"L'opérateur '{operator}' attend deux booléens.", line)
                    return "Boolean"
                return None
            if operator in ("==", "==="):
                if operator == "===":
                    for value in (left, right):
                        if value is not None and value not in self.types:
                            self._error("L'opérateur '===' attend deux objets.", line)
                return "Boolean"
            if left is None or right is None:
                return None
            if operator == "+" and left == right == "@":
                return "@"
            if not self._is_numeric_type(left) or not self._is_numeric_type(right):
                self._error(
                    f"L'opérateur '{operator}' attend deux nombres"
                    + (" ou deux textes pour '+'." if operator == "+" else "."),
                    line,
                )
            return left if left == right and self._is_numeric_type(left) else "$"
        if isinstance(expression, CallExpression):
            for argument in expression.arguments:
                self._infer(argument.value, scope, line)
            if expression.name in ("native_region", "native_region_size", "native_region_read", "native_region_write", "native_region_free"):
                counts = {"native_region": 2, "native_region_size": 1, "native_region_read": 3, "native_region_write": 3, "native_region_free": 1}
                expected = counts[expression.name]
                if len(expression.arguments) != expected or any(arg.name is not None for arg in expression.arguments):
                    self._error(f"'{expression.name}' attend {expected} argument(s) positionnel(s).", line)
                if expression.name == "native_region":
                    size_type = self._infer(expression.arguments[0].value, scope, line)
                    if size_type is not None and not self._is_numeric_type(size_type):
                        self._error("La taille d'une région native doit être un entier.", line)
                    mode = expression.arguments[1].value
                    if not isinstance(mode, TextLiteral) or mode.value not in ("read_write", "read_only", "write_only"):
                        self._error("Permission native invalide.", line)
                    return "NativeRegion"
                region_type = self._infer(expression.arguments[0].value, scope, line)
                if region_type is not None and region_type != "NativeRegion":
                    self._error("L'argument doit être une région mémoire native.", line)
                if expression.name == "native_region_size":
                    return "$"
                if expression.name == "native_region_free":
                    return "Boolean"
                offset_type = self._infer(expression.arguments[1].value, scope, line)
                if offset_type is not None and not self._is_numeric_type(offset_type):
                    self._error("L'offset natif doit être un entier.", line)
                if expression.name == "native_region_read":
                    length_type = self._infer(expression.arguments[2].value, scope, line)
                    if length_type is not None and not self._is_numeric_type(length_type):
                        self._error("La longueur native doit être un entier.", line)
                    return "List"
                bytes_type = self._infer(expression.arguments[2].value, scope, line)
                if bytes_type is not None and bytes_type != "List":
                    self._error("Les données natives doivent être une liste d'octets.", line)
                return "$"
            if expression.name in ("buffer_read_int", "buffer_write_int"):
                if len(expression.arguments) != 4 or any(argument.name is not None for argument in expression.arguments):
                    self._error(f"'{expression.name}' attend 4 arguments positionnels.", line)
                buffer_type = self._infer(expression.arguments[0].value, scope, line)
                if buffer_type is not None and buffer_type != "List":
                    self._error("Le premier argument doit être une liste d'octets.", line)
                offset_type = self._infer(expression.arguments[1].value, scope, line)
                if offset_type is not None and not self._is_numeric_type(offset_type):
                    self._error("L'offset du tampon doit être un entier.", line)
                if expression.name == "buffer_read_int":
                    type_expression = expression.arguments[2].value
                    if not isinstance(type_expression, TextLiteral) or type_expression.value not in _FIXED_WIDTH_INTEGER_TYPES:
                        self._error("Le type cible doit être un entier de largeur fixe.", line)
                    result_type = type_expression.value
                else:
                    value_type = self._infer(expression.arguments[2].value, scope, line)
                    if value_type not in _FIXED_WIDTH_INTEGER_TYPES:
                        self._error("La valeur à écrire doit être un entier de largeur fixe.", line)
                    result_type = "$"
                endian_expression = expression.arguments[3].value
                if not isinstance(endian_expression, TextLiteral) or endian_expression.value not in ("little", "big"):
                    self._error("L'ordre des octets doit être <@little> ou <@big>.", line)
                return result_type
            if expression.name in ("buffer_size", "buffer_read", "buffer_write", "buffer_append"):
                counts = {"buffer_size": 1, "buffer_read": 3, "buffer_write": 3, "buffer_append": 2}
                expected_count = counts[expression.name]
                if len(expression.arguments) != expected_count or any(
                    argument.name is not None for argument in expression.arguments
                ):
                    self._error(
                        f"'{expression.name}' attend {expected_count} argument(s) positionnel(s).",
                        line,
                    )
                buffer_type = self._infer(expression.arguments[0].value, scope, line)
                if buffer_type is not None and buffer_type != "List":
                    self._error(f"Le premier argument de '{expression.name}' doit être une liste d'octets.", line)
                if expression.name == "buffer_size":
                    return "$"
                offset_index = 1
                offset_type = self._infer(expression.arguments[offset_index].value, scope, line)
                if offset_type is not None and not self._is_numeric_type(offset_type):
                    self._error("L'offset du tampon doit être un entier.", line)
                if expression.name == "buffer_read":
                    length_type = self._infer(expression.arguments[2].value, scope, line)
                    if length_type is not None and not self._is_numeric_type(length_type):
                        self._error("La longueur à lire doit être un entier.", line)
                    return "List"
                bytes_index = 2 if expression.name == "buffer_write" else 1
                bytes_type = self._infer(expression.arguments[bytes_index].value, scope, line)
                if bytes_type is not None and bytes_type != "List":
                    self._error("Les octets doivent être fournis dans une liste.", line)
                return "$"
            if expression.name in ("to_le_bytes", "to_be_bytes", "from_le_bytes", "from_be_bytes"):
                expected_count = 1 if expression.name in ("to_le_bytes", "to_be_bytes") else 2
                if len(expression.arguments) != expected_count or any(
                    argument.name is not None for argument in expression.arguments
                ):
                    self._error(
                        f"'{expression.name}' attend {expected_count} argument(s) positionnel(s).",
                        line,
                    )
                if expression.name in ("to_le_bytes", "to_be_bytes"):
                    source_type = self._infer(expression.arguments[0].value, scope, line)
                    if source_type not in _FIXED_WIDTH_INTEGER_TYPES:
                        self._error(f"'{expression.name}' exige un entier de largeur fixe.", line)
                    return "List"
                list_type = self._infer(expression.arguments[0].value, scope, line)
                type_expression = expression.arguments[1].value
                if list_type is not None and list_type != "List":
                    self._error(
                        f"Le premier argument de '{expression.name}' doit être une liste d'octets.",
                        line,
                    )
                if not isinstance(type_expression, TextLiteral) or type_expression.value not in _FIXED_WIDTH_INTEGER_TYPES:
                    self._error(
                        f"Le type cible de '{expression.name}' doit être un entier de largeur fixe.",
                        line,
                    )
                return type_expression.value
            if expression.name in ("byte_swap", "bit_and", "bit_or", "bit_xor", "bit_not", "shift_left", "shift_right", "bit_test", "bit_set", "bit_clear", "bit_toggle", "extract_bits", "insert_bits"):
                counts = {
                    "byte_swap": 1,
                    "bit_not": 1,
                    "bit_and": 2, "bit_or": 2, "bit_xor": 2,
                    "shift_left": 2, "shift_right": 2,
                    "bit_test": 2, "bit_set": 2, "bit_clear": 2, "bit_toggle": 2,
                    "extract_bits": 3, "insert_bits": 4,
                }
                expected_count = counts[expression.name]
                if len(expression.arguments) != expected_count or any(
                    argument.name is not None for argument in expression.arguments
                ):
                    self._error(
                        f"'{expression.name}' attend {expected_count} argument(s) positionnel(s).",
                        line,
                    )
                left_type = self._infer(expression.arguments[0].value, scope, line)
                if left_type not in _FIXED_WIDTH_INTEGER_TYPES:
                    self._error(
                        f"'{expression.name}' exige un premier argument entier de largeur fixe.",
                        line,
                    )
                if expression.name in ("byte_swap", "bit_not"):
                    return left_type
                if expression.name in ("bit_test", "bit_set", "bit_clear", "bit_toggle"):
                    index_type = self._infer(expression.arguments[1].value, scope, line)
                    if index_type is not None and not self._is_numeric_type(index_type):
                        self._error("L'index du bit doit être un entier.", line)
                    return "Boolean" if expression.name == "bit_test" else left_type
                if expression.name in ("extract_bits", "insert_bits"):
                    offset_type = self._infer(expression.arguments[1].value, scope, line)
                    width_type = self._infer(expression.arguments[2].value, scope, line)
                    for label, value_type in (("décalage", offset_type), ("largeur", width_type)):
                        if value_type is not None and not self._is_numeric_type(value_type):
                            self._error(f"Le {label} du champ doit être un entier.", line)
                    if expression.name == "insert_bits":
                        field_type = self._infer(expression.arguments[3].value, scope, line)
                        if field_type is not None and not self._assignable(field_type, left_type):
                            self._error(
                                f"La valeur insérée doit utiliser le type '{left_type}'.",
                                line,
                            )
                    return left_type
                right_type = self._infer(expression.arguments[1].value, scope, line)
                if expression.name in ("shift_left", "shift_right"):
                    if right_type is not None and not self._is_numeric_type(right_type):
                        self._error("Le nombre de bits de décalage doit être un entier.", line)
                    return left_type
                if right_type is not None and not self._assignable(right_type, left_type):
                    self._error(
                        f"Les deux arguments de '{expression.name}' doivent utiliser le type '{left_type}'.",
                        line,
                    )
                return left_type
            if expression.name in ("ref", "ref_const", "ref_as", "ref_const_as"):
                is_typed = expression.name in ("ref_as", "ref_const_as")
                expected_count = 2 if is_typed else 1
                if (
                    len(expression.arguments) != expected_count
                    or any(argument.name is not None for argument in expression.arguments)
                    or not isinstance(expression.arguments[0].value, VariableReference)
                ):
                    self._error(f"'{expression.name}' attend une variable et éventuellement un type.", line)
                name = expression.arguments[0].value.name
                if self._strict_variable_names and name not in scope:
                    self._error(f"Variable inconnue : '{name}'.", line)
                if is_typed:
                    type_expression = expression.arguments[1].value
                    if (
                        not isinstance(type_expression, TextLiteral)
                        or (
                            type_expression.value not in _FIXED_WIDTH_INTEGER_TYPES
                            and type_expression.value not in self.types
                        )
                    ):
                        self._error("Le type pointé doit être un entier de largeur fixe ou un type structuré NOVA.", line)
                    pointee = type_expression.value
                    actual_variable_type = scope.get(name)
                    if actual_variable_type is not None and not self._assignable(actual_variable_type, pointee):
                        self._error(
                            f"Type de variable incompatible avec le pointeur '{pointee}'.",
                            line,
                        )
                    prefix = "ConstPointer_" if expression.name == "ref_const_as" else "Pointer_"
                    return prefix + pointee
                return "ConstPointer" if expression.name == "ref_const" else "Pointer"
            if expression.name == "field_ref":
                if (
                    len(expression.arguments) != 2
                    or any(argument.name is not None for argument in expression.arguments)
                    or not isinstance(expression.arguments[1].value, TextLiteral)
                ):
                    self._error("'field_ref' attend un pointeur et un nom de champ.", line)
                pointer_type = self._infer(expression.arguments[0].value, scope, line)
                if pointer_type is None or not (
                    pointer_type.startswith("Pointer_") or pointer_type.startswith("ConstPointer_")
                ):
                    self._error("'field_ref' attend un pointeur typé vers une structure.", line)
                if pointer_type.startswith("ConstPointer_"):
                    is_readonly = True
                    owner_type = pointer_type[len("ConstPointer_"):]
                else:
                    is_readonly = False
                    owner_type = pointer_type[len("Pointer_"):]
                if owner_type not in self.types:
                    self._error("'field_ref' attend un pointeur vers une structure NOVA.", line)
                field_name = expression.arguments[1].value.value
                properties = self._properties_for(owner_type)
                if field_name not in properties:
                    self._error(
                        f"Champ inconnu '{field_name}' dans la structure '{owner_type}'.",
                        line,
                    )
                field_type = properties[field_name]
                if field_type not in _FIXED_WIDTH_INTEGER_TYPES and field_type not in self.types:
                    self._error(
                        f"Le champ '{field_name}' n'a pas de type adressable par un pointeur typé.",
                        line,
                    )
                prefix = "ConstPointer_" if is_readonly else "Pointer_"
                return prefix + field_type
            if expression.name == "deref":
                if len(expression.arguments) != 1 or expression.arguments[0].name is not None:
                    self._error("'deref' attend une référence.", line)
                pointer_type = self._infer(expression.arguments[0].value, scope, line)
                if pointer_type not in ("Pointer", "ConstPointer") and not (
                    pointer_type is not None and (pointer_type.startswith("Pointer_") or pointer_type.startswith("ConstPointer_"))
                ):
                    self._error("'deref' attend une valeur de type Pointer ou ConstPointer (pointeur).", line)
                if pointer_type and pointer_type.startswith("Pointer_"):
                    return pointer_type[8:]
                if pointer_type and pointer_type.startswith("ConstPointer_"):
                    return pointer_type[13:]
                return None
            if expression.name == "store":
                if len(expression.arguments) != 2 or any(
                    argument.name is not None for argument in expression.arguments
                ):
                    self._error("'store' attend une référence et une valeur.", line)
                pointer_expression = expression.arguments[0].value
                pointer_type = self._infer(pointer_expression, scope, line)
                if pointer_type != "Pointer" and not (pointer_type and pointer_type.startswith("Pointer_")):
                    self._error("'store' attend une valeur de type Pointer en premier argument (pointeur modifiable).", line)
                actual = self._infer(expression.arguments[1].value, scope, line)
                if pointer_type and pointer_type.startswith("Pointer_"):
                    pointee_type = pointer_type[8:]
                    if actual is not None and not self._assignable(actual, pointee_type):
                        self._error(
                            f"Type incompatible avec le type pointé '{pointee_type}'.",
                            line,
                        )
                if (
                    isinstance(pointer_expression, CallExpression)
                    and pointer_expression.name == "ref"
                    and pointer_expression.arguments
                    and isinstance(pointer_expression.arguments[0].value, VariableReference)
                ):
                    target_name = pointer_expression.arguments[0].value.name
                    expected = scope.get(target_name)
                    if expected is not None and actual is not None and not self._assignable(actual, expected):
                        self._error(
                            f"Type incompatible pour l'écriture via la référence '{target_name}'.",
                            line,
                        )
                return "Nothing"
            if expression.name in ("size_of", "align_of", "offset_of", "field_size_of", "field_align_of"):
                expected_count = 1 if expression.name in ("size_of", "align_of") else 2
                if len(expression.arguments) != expected_count or any(
                    argument.name is not None
                    or not isinstance(argument.value, TextLiteral)
                    for argument in expression.arguments
                ):
                    self._error(
                        f"'{expression.name}' attend {expected_count} nom(s) de type/champ "
                        "sous forme de texte.",
                        line,
                    )
                type_name = expression.arguments[0].value.value
                if type_name not in self.types:
                    self._error(f"Type inconnu '{type_name}' dans '{expression.name}'.", line)
                if expression.name in ("offset_of", "field_size_of", "field_align_of"):
                    field_name = expression.arguments[1].value.value
                    if field_name not in self._properties_for(type_name):
                        self._error(
                            f"Champ inconnu '{field_name}' dans le type '{type_name}'.",
                            line,
                        )
                return "u64"
            # Call resolution (including overloads and methods) is validated by
            # the runtime until the semantic model has full call binding.
            return None
        return None

    def _analyze_statements(
        self, statements: list[Statement], scope: dict[str, str],
        expected_return: str | None,
    ) -> None:
        for statement in statements:
            if isinstance(statement, Assignment):
                actual = self._infer(statement.value, scope, statement.line)
                previous = scope.get(statement.name)
                if previous is not None and actual is not None and not self._assignable(actual, previous):
                    self._error(
                        f"Type incompatible pour '{statement.name}' : "
                        f"'{actual}' au lieu de '{previous}'.",
                        statement.line,
                    )
                if actual is not None:
                    scope[statement.name] = previous or actual
            elif isinstance(statement, ConstantDeclaration):
                actual = self._infer(statement.value, scope, statement.line)
                if actual is not None:
                    if statement.name in scope:
                        self._error(f"Nom déjà déclaré : '{statement.name}'.", statement.line)
                    scope[statement.name] = actual
            elif isinstance(statement, ResultStatement):
                actual = self._infer(statement.value, scope, statement.line)
                if expected_return is not None and actual is not None and not self._assignable(actual, expected_return):
                    self._error(
                        f"Type de retour incompatible : '{actual}' au lieu de '{expected_return}'.",
                        statement.line,
                    )
            elif isinstance(statement, IfStatement):
                condition = self._infer(statement.condition, scope, statement.line)
                if condition is not None and condition != "Boolean":
                    self._error("La condition de 'if' doit être booléenne.", statement.line)
                self._analyze_statements(statement.then_body, dict(scope), expected_return)
                self._analyze_statements(statement.else_body, dict(scope), expected_return)
            elif isinstance(statement, WhileStatement):
                condition = self._infer(statement.condition, scope, statement.line)
                if condition is not None and condition != "Boolean":
                    self._error("La condition de 'while' doit être booléenne.", statement.line)
                self._analyze_statements(statement.body, dict(scope), expected_return)
            elif isinstance(statement, RepeatStatement):
                count = self._infer(statement.count, scope, statement.line)
                if count is not None and not self._is_numeric_type(count):
                    self._error("Le nombre de répétitions doit être numérique.", statement.line)
                self._analyze_statements(statement.body, dict(scope), expected_return)
            elif isinstance(statement, ForEachStatement):
                self._infer(statement.collection, scope, statement.line)
                nested = dict(scope)
                nested[statement.variable] = None
                self._analyze_statements(statement.body, nested, expected_return)
            elif isinstance(statement, AddElementStatement):
                if self._strict_variable_names and statement.name not in scope:
                    self._error(f"Liste inconnue : '{statement.name}'.", statement.line)
                for value in statement.values:
                    self._infer(value, scope, statement.line)
            elif isinstance(statement, ObjectMutationStatement):
                if self._strict_variable_names and statement.name not in scope:
                    self._error(f"Objet inconnu : '{statement.name}'.", statement.line)
                object_type = scope.get(statement.name)
                if object_type in self.types:
                    expected = self._properties_for(object_type)
                    seen: set[str] = set()
                    for name, value in statement.properties:
                        if name in seen:
                            self._error(f"Propriété modifiée deux fois : '{name}'.", statement.line)
                        seen.add(name)
                        if name not in expected:
                            self._error(f"Propriété inconnue '{name}' pour '{object_type}'.", statement.line)
                        actual = self._infer(value, scope, statement.line)
                        if actual is not None and not self._assignable(actual, expected[name]):
                            self._error(
                                f"Type incompatible pour la propriété '{name}' : "
                                f"'{actual}' au lieu de '{expected[name]}'.",
                                statement.line,
                            )
            elif isinstance(statement, CheckStatement):
                self._analyze_statements(statement.check_body, dict(scope), expected_return)
                self._analyze_statements(statement.error_body, dict(scope), expected_return)
            elif isinstance(statement, ExpressionStatement):
                self._infer(statement.expression, scope, 1)
            elif isinstance(statement, DeleteStatement):
                if self._strict_variable_names and statement.name not in scope:
                    self._error(f"Variable inconnue : '{statement.name}'.", statement.line)
                scope.pop(statement.name, None)
            elif isinstance(statement, (BreakStatement, SkipStatement, GlobalDeclaration)):
                continue
            elif isinstance(statement, (FunctionDeclaration, TypeDeclaration, ExportStatement)):
                continue
