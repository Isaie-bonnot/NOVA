"""Parser for NOVA statements and expressions."""
from dataclasses import dataclass, field

from .lexer import Token, TokenKind


@dataclass(frozen=True)
class BooleanLiteral:
    value: bool


@dataclass(frozen=True)
class NullLiteral:
    pass


@dataclass(frozen=True)
class NumberLiteral:
    value: int | float


@dataclass(frozen=True)
class TextLiteral:
    value: str


@dataclass(frozen=True)
class VariableReference:
    name: str


@dataclass(frozen=True)
class ListLiteral:
    elements: list["Expression"]


@dataclass(frozen=True)
class ObjectLiteral:
    type_name: str
    properties: list[tuple[str, "Expression"]]


@dataclass(frozen=True)
class IndexExpression:
    collection: "Expression"
    index: "Expression"


@dataclass(frozen=True)
class PropertyDeclaration:
    name: str
    value_type: str


@dataclass(frozen=True)
class TypeDeclaration:
    name: str
    properties: list[PropertyDeclaration]
    line: int
    base_types: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class CallArgument:
    name: str | None
    value: "Expression"


@dataclass(frozen=True)
class CallExpression:
    name: str
    arguments: list[CallArgument]


@dataclass(frozen=True)
class UnaryExpression:
    operator: str
    operand: "Expression"


@dataclass(frozen=True)
class BinaryExpression:
    left: "Expression"
    operator: str
    right: "Expression"


Expression = BooleanLiteral | NullLiteral | NumberLiteral | TextLiteral | VariableReference | ListLiteral | ObjectLiteral | IndexExpression | CallExpression | UnaryExpression | BinaryExpression


@dataclass(frozen=True)
class Parameter:
    name: str
    value_type: str
    default_value: Expression | None = None


@dataclass(frozen=True)
class FunctionDeclaration:
    name: str
    parameters: list[Parameter]
    return_type: str
    body: list["Statement"]
    line: int


@dataclass(frozen=True)
class ResultStatement:
    value: Expression
    line: int


@dataclass(frozen=True)
class Assignment:
    name: str
    value: Expression
    line: int


@dataclass(frozen=True)
class RepeatStatement:
    count: Expression
    body: list["Statement"]
    line: int


@dataclass(frozen=True)
class WhileStatement:
    condition: Expression
    body: list["Statement"]
    line: int


@dataclass(frozen=True)
class IfStatement:
    condition: Expression
    then_body: list["Statement"]
    else_body: list["Statement"]
    line: int


@dataclass(frozen=True)
class ExpressionStatement:
    expression: Expression


@dataclass(frozen=True)
class AddElementStatement:
    name: str
    values: list[Expression]
    line: int


@dataclass(frozen=True)
class ForEachStatement:
    variable: str
    collection: Expression
    body: list["Statement"]
    line: int


@dataclass(frozen=True)
class BreakStatement:
    line: int


@dataclass(frozen=True)
class SkipStatement:
    line: int


@dataclass(frozen=True)
class ConstantDeclaration:
    name: str
    value: Expression
    line: int


@dataclass(frozen=True)
class GlobalDeclaration:
    name: str
    line: int


@dataclass(frozen=True)
class DeleteStatement:
    name: str
    line: int


@dataclass(frozen=True)
class ObjectMutationStatement:
    name: str
    properties: list[tuple[str, Expression]]
    line: int


@dataclass(frozen=True)
class CheckStatement:
    check_body: list["Statement"]
    error_body: list["Statement"]
    line: int


@dataclass(frozen=True)
class ImportStatement:
    module: str
    line: int


@dataclass(frozen=True)
class ExportStatement:
    declaration: FunctionDeclaration
    line: int


Statement = Assignment | IfStatement | RepeatStatement | WhileStatement | FunctionDeclaration | ResultStatement | ExpressionStatement | AddElementStatement | ForEachStatement | BreakStatement | SkipStatement | ConstantDeclaration | GlobalDeclaration | DeleteStatement | TypeDeclaration | ObjectMutationStatement | CheckStatement | ImportStatement | ExportStatement


class ParserError(ValueError):
    """Raised when tokens do not match the NOVA grammar."""


class Parser:
    def __init__(self, tokens: list[Token]) -> None:
        self.tokens = tokens
        self.position = 0
        self._allow_object_literals = True
        self._allow_named_index = True

    def parse(self) -> list[Statement]:
        statements = self._parse_statements(TokenKind.EOF)
        self._expect(TokenKind.EOF, "Fin de fichier attendue.")
        return statements

    def _parse_statements(self, end_kind: TokenKind) -> list[Statement]:
        statements: list[Statement] = []
        while self._current().kind not in (end_kind, TokenKind.EOF):
            if self._match(TokenKind.NEWLINE):
                continue

            kind = self._current().kind
            if kind is TokenKind.IF:
                statements.append(self._parse_if())
            elif kind is TokenKind.TIMES:
                statements.append(self._parse_times())
            elif kind is TokenKind.WHILE:
                statements.append(self._parse_while())
            elif kind is TokenKind.LOOP:
                statements.append(self._parse_for_each())
            elif kind is TokenKind.BREAK:
                statements.append(self._parse_loop_control(TokenKind.BREAK))
            elif kind is TokenKind.SKIP:
                statements.append(self._parse_loop_control(TokenKind.SKIP))
            elif kind is TokenKind.CONST:
                statements.append(self._parse_constant())
            elif kind is TokenKind.GLOBAL:
                statements.append(self._parse_global())
            elif kind is TokenKind.DELETE:
                statements.append(self._parse_delete())
            elif kind is TokenKind.TYPE:
                statements.append(self._parse_type_declaration())
            elif kind is TokenKind.CHECK:
                statements.append(self._parse_check())
            elif kind is TokenKind.IMPORT:
                statements.append(self._parse_import())
            elif kind is TokenKind.EXPORT:
                statements.append(self._parse_export())
            elif kind is TokenKind.FN:
                statements.append(self._parse_function())
            elif kind is TokenKind.RESULT:
                statements.append(self._parse_result())
            elif (
                kind is TokenKind.IDENTIFIER
                and self.tokens[self.position + 1].kind is TokenKind.LEFT_BRACE
            ):
                if self._is_add_block_ahead():
                    statements.append(self._parse_add_elements())
                else:
                    statements.append(self._parse_object_mutation())
            elif (
                kind is TokenKind.IDENTIFIER
                and self._is_call_statement_ahead()
            ):
                expression = self._parse_expression()
                if not isinstance(expression, CallExpression):
                    raise ParserError("Seul un appel de fonction peut être une instruction isolée.")
                if self._current().kind not in (
                    TokenKind.NEWLINE, TokenKind.EOF, TokenKind.RIGHT_BRACE
                ):
                    token = self._current()
                    raise ParserError(
                        f"Fin de ligne attendue à la ligne {token.line}, colonne {token.column}."
                    )
                statements.append(ExpressionStatement(expression))
            else:
                statements.append(self._parse_assignment())

        return statements

    def _is_call_statement_ahead(self) -> bool:
        lookahead = self.position + 1
        while (
            lookahead + 1 < len(self.tokens)
            and self.tokens[lookahead].kind is TokenKind.DOT
            and self.tokens[lookahead + 1].kind is TokenKind.IDENTIFIER
        ):
            lookahead += 2
        return self.tokens[lookahead].kind is TokenKind.LEFT_PAREN

    def _parse_constant(self) -> ConstantDeclaration:
        keyword = self._expect(TokenKind.CONST, "Mot-clé 'const' attendu.")
        name = self._expect(TokenKind.IDENTIFIER, "Nom de constante attendu.")
        self._expect(TokenKind.EQUALS, "Signe '=' attendu après le nom de constante.")
        value = self._parse_expression()
        self._expect_line_end("Fin de ligne attendue après la constante.")
        return ConstantDeclaration(name.value, value, keyword.line)

    def _parse_global(self) -> GlobalDeclaration:
        keyword = self._expect(TokenKind.GLOBAL, "Mot-clé 'global' attendu.")
        name = self._expect(TokenKind.IDENTIFIER, "Nom de variable globale attendu.")
        self._expect_line_end("Fin de ligne attendue après 'global'.")
        return GlobalDeclaration(name.value, keyword.line)

    def _parse_delete(self) -> DeleteStatement:
        keyword = self._expect(TokenKind.DELETE, "Mot-clé 'delete' attendu.")
        name = self._expect(TokenKind.IDENTIFIER, "Nom de variable à supprimer attendu.")
        self._expect_line_end("Fin de ligne attendue après 'delete'.")
        return DeleteStatement(name.value, keyword.line)

    def _expect_line_end(self, message: str) -> None:
        if self._current().kind not in (
            TokenKind.NEWLINE, TokenKind.EOF, TokenKind.RIGHT_BRACE
        ):
            token = self._current()
            raise ParserError(
                f"{message} Ligne {token.line}, colonne {token.column}."
            )

    def _parse_for_each(self) -> ForEachStatement:
        keyword = self._expect(TokenKind.LOOP, "Mot-clé 'loop' attendu.")
        variable = self._expect(TokenKind.IDENTIFIER, "Nom de variable de boucle attendu.")
        self._expect(TokenKind.IN, "Mot-clé 'in' attendu après la variable de boucle.")
        collection = self._expect(TokenKind.IDENTIFIER, "Nom de collection attendu.")
        body = self._parse_block("après la collection de 'loop'")
        return ForEachStatement(
            variable.value, VariableReference(collection.value), body, keyword.line
        )

    def _parse_loop_control(self, kind: TokenKind) -> BreakStatement | SkipStatement:
        token = self._expect(kind, "Instruction de contrôle de boucle attendue.")
        if self._current().kind not in (
            TokenKind.NEWLINE, TokenKind.EOF, TokenKind.RIGHT_BRACE
        ):
            current = self._current()
            raise ParserError(
                f"Fin de ligne attendue à la ligne {current.line}, colonne {current.column}."
            )
        if kind is TokenKind.BREAK:
            return BreakStatement(token.line)
        return SkipStatement(token.line)

    def _is_add_block_ahead(self) -> bool:
        lookahead = self.position + 2
        while self.tokens[lookahead].kind is TokenKind.NEWLINE:
            lookahead += 1
        return self.tokens[lookahead].kind is TokenKind.ADD

    def _parse_add_elements(self) -> AddElementStatement:
        name = self._expect(TokenKind.IDENTIFIER, "Nom de liste attendu.")
        self._expect(TokenKind.LEFT_BRACE, "Accolade ouvrante attendue après le nom de liste.")
        self._skip_newlines()
        values: list[Expression] = []

        while self._current().kind is not TokenKind.RIGHT_BRACE:
            self._expect(TokenKind.ADD, "Mot-clé 'add' attendu dans le bloc de liste.")
            self._expect(TokenKind.EQUALS, "Signe '=' attendu après 'add'.")
            values.append(self._parse_expression())
            if self._current().kind is TokenKind.NEWLINE:
                self._skip_newlines()
            elif self._current().kind is not TokenKind.RIGHT_BRACE:
                token = self._current()
                raise ParserError(
                    f"Fin de ligne attendue à la ligne {token.line}, colonne {token.column}."
                )

        self._expect(TokenKind.RIGHT_BRACE, "Accolade fermante attendue après le bloc de liste.")
        return AddElementStatement(name.value, values, name.line)

    def _parse_list_literal(self) -> ListLiteral:
        self._expect(TokenKind.LIST, "Mot-clé 'list' attendu.")
        self._expect(TokenKind.LEFT_BRACE, "Accolade ouvrante attendue après 'list'.")
        self._skip_newlines()
        elements: list[Expression] = []

        while self._current().kind is not TokenKind.RIGHT_BRACE:
            elements.append(self._parse_expression())
            if self._match(TokenKind.COMMA):
                self._skip_newlines()
            elif self._current().kind is TokenKind.NEWLINE:
                self._skip_newlines()
            elif self._current().kind is not TokenKind.RIGHT_BRACE:
                token = self._current()
                raise ParserError(
                    f"Virgule ou fin de ligne attendue à la ligne {token.line}, colonne {token.column}."
                )

        self._expect(TokenKind.RIGHT_BRACE, "Accolade fermante attendue après les éléments de liste.")
        return ListLiteral(elements)

    def _parse_import(self) -> ImportStatement:
        keyword = self._expect(TokenKind.IMPORT, "Mot-clé 'import' attendu.")
        module = self._expect(TokenKind.IDENTIFIER, "Nom de module attendu.")
        self._expect_line_end("Fin de ligne attendue après import.")
        return ImportStatement(module.value, keyword.line)

    def _parse_export(self) -> ExportStatement:
        keyword = self._expect(TokenKind.EXPORT, "Mot-clé 'export' attendu.")
        if self._current().kind is not TokenKind.FN:
            token = self._current()
            raise ParserError(
                f"Pour le moment, seul 'export fn' est pris en charge "
                f"(ligne {token.line}, colonne {token.column})."
            )
        declaration = self._parse_function()
        return ExportStatement(declaration, keyword.line)

    def _parse_check(self) -> CheckStatement:
        keyword = self._expect(TokenKind.CHECK, "Mot-clé 'check' attendu.")
        check_body = self._parse_block("après 'check'")
        self._skip_newlines()
        self._expect(TokenKind.ERROR, "Bloc 'error' attendu après le bloc 'check'.")
        error_body = self._parse_block("après 'error'")
        return CheckStatement(check_body, error_body, keyword.line)

    def _parse_type_declaration(self) -> TypeDeclaration:
        keyword = self._expect(TokenKind.TYPE, "Mot-clé 'type' attendu.")
        name = self._expect(TokenKind.IDENTIFIER, "Nom de type attendu.")
        base_types: list[str] = []
        if self._match(TokenKind.EXTENDS):
            while True:
                parent = self._expect(
                    TokenKind.IDENTIFIER, "Nom du type parent attendu après 'extends'."
                ).value
                if parent in base_types:
                    raise ParserError(f"Type parent déclaré deux fois : '{parent}'.")
                base_types.append(parent)
                if not self._match(TokenKind.COMMA):
                    break
        self._expect(TokenKind.LEFT_BRACE, "Accolade ouvrante attendue après le nom du type.")
        self._skip_newlines()
        properties: list[PropertyDeclaration] = []

        while self._current().kind is not TokenKind.RIGHT_BRACE:
            property_name = self._expect(TokenKind.IDENTIFIER, "Nom de propriété attendu.")
            self._expect(TokenKind.COLON, "':' attendu après le nom de propriété.")
            property_type = self._parse_type(allow_custom=True)
            if any(item.name == property_name.value for item in properties):
                raise ParserError(f"Propriété dupliquée : '{property_name.value}'.")
            properties.append(PropertyDeclaration(property_name.value, property_type))
            if self._current().kind is TokenKind.NEWLINE:
                self._skip_newlines()
            elif self._current().kind is not TokenKind.RIGHT_BRACE:
                token = self._current()
                raise ParserError(
                    f"Fin de ligne attendue à la ligne {token.line}, colonne {token.column}."
                )

        self._expect(TokenKind.RIGHT_BRACE, "Accolade fermante attendue après les propriétés.")
        return TypeDeclaration(name.value, properties, keyword.line, base_types)

    def _parse_object_mutation(self) -> ObjectMutationStatement:
        name = self._expect(TokenKind.IDENTIFIER, "Nom d'objet attendu.")
        self._expect(TokenKind.LEFT_BRACE, "Accolade ouvrante attendue après le nom de l'objet.")
        self._skip_newlines()
        properties: list[tuple[str, Expression]] = []

        while self._current().kind is not TokenKind.RIGHT_BRACE:
            property_name = self._expect(TokenKind.IDENTIFIER, "Nom de propriété attendu.")
            self._expect(TokenKind.EQUALS, "Signe '=' attendu après le nom de propriété.")
            properties.append((property_name.value, self._parse_expression()))
            if self._current().kind is TokenKind.NEWLINE:
                self._skip_newlines()
            elif self._current().kind is not TokenKind.RIGHT_BRACE:
                token = self._current()
                raise ParserError(
                    f"Fin de ligne attendue à la ligne {token.line}, colonne {token.column}."
                )

        self._expect(TokenKind.RIGHT_BRACE, "Accolade fermante attendue après les propriétés.")
        return ObjectMutationStatement(name.value, properties, name.line)

    def _parse_function(self) -> FunctionDeclaration:
        keyword = self._expect(TokenKind.FN, "Mot-clé 'fn' attendu.")
        name = self._expect(TokenKind.IDENTIFIER, "Nom de fonction attendu.")
        function_name = name.value
        if self._match(TokenKind.DOT):
            owner_method = self._expect(
                TokenKind.IDENTIFIER, "Nom de méthode attendu après le point."
            )
            function_name += "." + owner_method.value
            if self._current().kind is TokenKind.DOT:
                token = self._current()
                raise ParserError(
                    f"Une méthode doit utiliser la forme Type.methode "
                    f"(ligne {token.line}, colonne {token.column})."
                )
        self._expect(TokenKind.LEFT_PAREN, "Parenthèse ouvrante attendue après le nom.")
        parameters: list[Parameter] = []

        if self._current().kind is not TokenKind.RIGHT_PAREN:
            while True:
                parameter = self._expect(TokenKind.IDENTIFIER, "Nom de paramètre attendu.")
                self._expect(TokenKind.COLON, "':' attendu après le paramètre.")
                value_type = self._parse_type(allow_custom=True)
                default_value = None
                if self._match(TokenKind.EQUALS):
                    default_value = self._parse_expression()
                if any(existing.name == parameter.value for existing in parameters):
                    raise ParserError(f"Paramètre dupliqué : '{parameter.value}'.")
                if default_value is None and any(
                    existing.default_value is not None for existing in parameters
                ):
                    raise ParserError(
                        "Les paramètres obligatoires doivent précéder les paramètres avec valeur par défaut."
                    )
                parameters.append(Parameter(parameter.value, value_type, default_value))
                if not self._match(TokenKind.COMMA):
                    break

        self._expect(TokenKind.RIGHT_PAREN, "Parenthèse fermante attendue.")
        self._expect(TokenKind.RETURNS, "Mot-clé 'returns' attendu après les paramètres.")
        return_type = self._parse_type(allow_nothing=True, allow_custom=True)
        body = self._parse_block("après la signature de fonction")
        return FunctionDeclaration(function_name, parameters, return_type, body, keyword.line)

    def _parse_call_arguments(self) -> list[CallArgument]:
        arguments: list[CallArgument] = []
        named_arguments_started = False
        if self._current().kind is not TokenKind.RIGHT_PAREN:
            while True:
                argument_name: str | None = None
                if (
                    self._current().kind is TokenKind.IDENTIFIER
                    and self.tokens[self.position + 1].kind is TokenKind.EQUALS
                ):
                    argument_name = self._expect(
                        TokenKind.IDENTIFIER, "Nom d'argument attendu."
                    ).value
                    self._expect(TokenKind.EQUALS, "Signe '=' attendu après le nom d'argument.")
                    named_arguments_started = True
                elif named_arguments_started:
                    token = self._current()
                    raise ParserError(
                        f"Les arguments positionnels doivent précéder les arguments nommés "
                        f"(ligne {token.line}, colonne {token.column})."
                    )
                arguments.append(CallArgument(argument_name, self._parse_expression()))
                if not self._match(TokenKind.COMMA):
                    break
        self._expect(TokenKind.RIGHT_PAREN, "Parenthèse fermante attendue après les arguments.")
        return arguments

    def _parse_type(
        self, allow_nothing: bool = False, allow_custom: bool = False
    ) -> str:
        if self._match(TokenKind.TYPE_NUMBER):
            value_type = "$"
        elif self._match(TokenKind.TYPE_TEXT):
            value_type = "@"
        elif allow_nothing and self._current().kind is TokenKind.IDENTIFIER and self._current().value == "Nothing":
            self.position += 1
            value_type = "Nothing"
        elif allow_custom and self._current().kind is TokenKind.IDENTIFIER:
            value_type = self._expect(TokenKind.IDENTIFIER, "Nom de type attendu.").value
        else:
            token = self._current()
            raise ParserError(f"Type attendu à la ligne {token.line}, colonne {token.column}.")
        while self._match(TokenKind.STAR):
            if value_type == "Nothing":
                token = self.tokens[self.position - 1]
                raise ParserError(f"Nothing ne peut pas être un type pointé (ligne {token.line}, colonne {token.column}).")
            value_type += "*"
        return value_type

    def _parse_result(self) -> ResultStatement:
        keyword = self._expect(TokenKind.RESULT, "Mot-clé 'result' attendu.")
        value = self._parse_expression()
        if self._current().kind not in (
            TokenKind.NEWLINE, TokenKind.EOF, TokenKind.RIGHT_BRACE
        ):
            token = self._current()
            raise ParserError(
                f"Fin de ligne attendue à la ligne {token.line}, colonne {token.column}."
            )
        return ResultStatement(value, keyword.line)

    def _parse_times(self) -> RepeatStatement:
        keyword = self._expect(TokenKind.TIMES, "Mot-clé 'times' attendu.")
        count = self._parse_control_expression()
        body = self._parse_block("après 'times'")
        return RepeatStatement(count, body, keyword.line)

    def _parse_while(self) -> WhileStatement:
        keyword = self._expect(TokenKind.WHILE, "Mot-clé 'while' attendu.")
        condition = self._parse_control_expression()
        body = self._parse_block("après 'while'")
        return WhileStatement(condition, body, keyword.line)

    def _parse_block(self, context: str) -> list[Statement]:
        self._expect(TokenKind.LEFT_BRACE, f"Accolade ouvrante '{{' attendue {context}.")
        self._skip_newlines()
        body = self._parse_statements(TokenKind.RIGHT_BRACE)
        self._expect(TokenKind.RIGHT_BRACE, "Accolade fermante '}' attendue.")
        return body

    def _parse_if(self) -> IfStatement:
        keyword = self._expect(TokenKind.IF, "Mot-clé 'if' attendu.")
        condition = self._parse_control_expression()
        self._expect(TokenKind.LEFT_BRACE, "Accolade ouvrante '{' attendue après la condition.")
        self._skip_newlines()
        then_body = self._parse_statements(TokenKind.RIGHT_BRACE)
        self._expect(TokenKind.RIGHT_BRACE, "Accolade fermante '}' attendue.")
        self._skip_newlines()
        else_body: list[Statement] = []
        if self._match(TokenKind.ELSE):
            self._expect(TokenKind.LEFT_BRACE, "Accolade ouvrante '{' attendue après 'else'.")
            self._skip_newlines()
            else_body = self._parse_statements(TokenKind.RIGHT_BRACE)
            self._expect(TokenKind.RIGHT_BRACE, "Accolade fermante '}' attendue.")
        return IfStatement(condition, then_body, else_body, keyword.line)

    def _skip_newlines(self) -> None:
        while self._match(TokenKind.NEWLINE):
            pass

    def _parse_assignment(self) -> Assignment:
        name = self._expect(TokenKind.IDENTIFIER, "Nom de variable attendu.")
        self._expect(TokenKind.EQUALS, "Signe '=' attendu après le nom.")
        expression = self._parse_expression()
        if self._current().kind not in (
            TokenKind.NEWLINE, TokenKind.EOF, TokenKind.RIGHT_BRACE
        ):
            token = self._current()
            raise ParserError(
                f"Fin de ligne attendue à la ligne {token.line}, colonne {token.column}."
            )
        return Assignment(name.value, expression, name.line)

    def _parse_control_expression(self) -> Expression:
        previous_object_mode = self._allow_object_literals
        previous_named_index = self._allow_named_index
        self._allow_object_literals = False
        self._allow_named_index = False
        try:
            return self._parse_expression()
        finally:
            self._allow_object_literals = previous_object_mode
            self._allow_named_index = previous_named_index

    def _parse_expression(self) -> Expression:
        return self._parse_or()

    def _parse_or(self) -> Expression:
        expression = self._parse_and()
        while self._match(TokenKind.OR):
            expression = BinaryExpression(expression, "or", self._parse_and())
        return expression

    def _parse_and(self) -> Expression:
        expression = self._parse_equality()
        while self._match(TokenKind.AND):
            expression = BinaryExpression(expression, "and", self._parse_equality())
        return expression

    def _parse_equality(self) -> Expression:
        expression = self._parse_addition()
        while self._current().kind in (TokenKind.EQUAL_EQUAL, TokenKind.IDENTITY_EQUAL):
            operator = self._current().value
            self.position += 1
            expression = BinaryExpression(expression, operator, self._parse_addition())
        return expression

    def _parse_addition(self) -> Expression:
        expression = self._parse_multiplication()
        while self._current().kind in (TokenKind.PLUS, TokenKind.MINUS):
            operator = self._current().value
            self.position += 1
            expression = BinaryExpression(expression, operator, self._parse_multiplication())
        return expression

    def _parse_multiplication(self) -> Expression:
        expression = self._parse_unary()
        while self._current().kind in (TokenKind.STAR, TokenKind.SLASH):
            operator = self._current().value
            self.position += 1
            expression = BinaryExpression(expression, operator, self._parse_unary())
        return expression

    def _parse_unary(self) -> Expression:
        if self._match(TokenKind.NOT):
            return UnaryExpression("not", self._parse_unary())
        if self._current().kind in (TokenKind.PLUS, TokenKind.MINUS):
            operator = self._current().value
            self.position += 1
            return UnaryExpression(operator, self._parse_unary())
        return self._parse_primary()

    def _is_object_literal_ahead(self) -> bool:
        if self._current().kind is not TokenKind.LEFT_BRACE:
            return False
        lookahead = self.position + 1
        while self.tokens[lookahead].kind is TokenKind.NEWLINE:
            lookahead += 1
        if self.tokens[lookahead].kind is TokenKind.RIGHT_BRACE:
            return True
        return (
            self.tokens[lookahead].kind is TokenKind.IDENTIFIER
            and lookahead + 1 < len(self.tokens)
            and self.tokens[lookahead + 1].kind is TokenKind.EQUALS
        )

    def _parse_object_literal(self, type_name: str) -> ObjectLiteral:
        self._expect(TokenKind.LEFT_BRACE, "Accolade ouvrante attendue après le nom du type.")
        self._skip_newlines()
        properties: list[tuple[str, Expression]] = []

        while self._current().kind is not TokenKind.RIGHT_BRACE:
            property_name = self._expect(TokenKind.IDENTIFIER, "Nom de propriété attendu.")
            self._expect(TokenKind.EQUALS, "Signe '=' attendu après le nom de propriété.")
            properties.append((property_name.value, self._parse_expression()))
            if self._current().kind is TokenKind.NEWLINE:
                self._skip_newlines()
            elif self._current().kind is not TokenKind.RIGHT_BRACE:
                token = self._current()
                raise ParserError(
                    f"Fin de ligne attendue à la ligne {token.line}, colonne {token.column}."
                )

        self._expect(TokenKind.RIGHT_BRACE, "Accolade fermante attendue après les propriétés.")
        return ObjectLiteral(type_name, properties)

    def _parse_primary(self) -> Expression:
        token = self._current()
        if token.kind is TokenKind.LIST:
            return self._parse_list_literal()
        if self._match(TokenKind.NULL):
            return NullLiteral()
        if token.kind is TokenKind.IDENTIFIER and token.value in ("true", "false"):
            self.position += 1
            return BooleanLiteral(token.value == "true")
        if self._match(TokenKind.NUMBER):
            number = float(token.value) if any(char in token.value for char in ".eE") else int(token.value)
            return NumberLiteral(number)
        if self._match(TokenKind.TEXT):
            return TextLiteral(token.value)
        if self._match(TokenKind.IDENTIFIER):
            qualified_name = token.value
            while self._match(TokenKind.DOT):
                part = self._expect(
                    TokenKind.IDENTIFIER, "Nom attendu après le point du module."
                )
                qualified_name += "." + part.value
            if qualified_name != token.value:
                self._expect(
                    TokenKind.LEFT_PAREN,
                    "Un nom qualifié de module doit être suivi d'un appel.",
                )
                return CallExpression(qualified_name, self._parse_call_arguments())
            if self._allow_object_literals and self._is_object_literal_ahead():
                return self._parse_object_literal(token.value)
            next_index_kind = self.tokens[self.position + 1].kind
            if (
                self._current().kind is TokenKind.LEFT_BRACE
                and (
                    next_index_kind in (TokenKind.INDEX_NUMBER, TokenKind.NUMBER)
                    or (
                        self._allow_named_index
                        and next_index_kind is TokenKind.IDENTIFIER
                    )
                )
            ):
                self.position += 1
                if self._current().kind is TokenKind.INDEX_NUMBER:
                    index_token = self._current()
                    self.position += 1
                    index = NumberLiteral(int(index_token.value))
                else:
                    index = self._parse_expression()
                self._expect(TokenKind.RIGHT_BRACE, "Accolade fermante attendue après l'index.")
                return IndexExpression(VariableReference(token.value), index)
            if self._match(TokenKind.LEFT_PAREN):
                return CallExpression(qualified_name, self._parse_call_arguments())
            if qualified_name != token.value:
                raise ParserError("Un nom de module doit désigner un appel de fonction.")
            return VariableReference(token.value)
        if self._match(TokenKind.LEFT_PAREN):
            expression = self._parse_expression()
            self._expect(TokenKind.RIGHT_PAREN, "Parenthèse fermante ')' attendue.")
            return expression
        raise ParserError(
            f"Expression attendue à la ligne {token.line}, colonne {token.column}."
        )

    def _current(self) -> Token:
        return self.tokens[self.position]

    def _match(self, kind: TokenKind) -> bool:
        if self._current().kind is kind:
            self.position += 1
            return True
        return False

    def _expect(self, kind: TokenKind, message: str) -> Token:
        token = self._current()
        if token.kind is not kind:
            raise ParserError(f"{message} Ligne {token.line}, colonne {token.column}.")
        self.position += 1
        return token
