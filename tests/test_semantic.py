import unittest

from nova.lexer import Lexer
from nova.parser import Parser
from nova.semantic import SemanticAnalyzer, SemanticError


class SemanticAnalyzerTests(unittest.TestCase):
    def analyze(self, source: str) -> None:
        statements = Parser(Lexer(source).tokenize()).parse()
        SemanticAnalyzer().analyze(statements)

    def test_accepts_valid_custom_types_and_functions(self):
        self.analyze("""type Animal {
    nom: @
}
type Chien extends Animal {
    race: @
}
fn identifier(animal: Animal) returns @ {
    result <@ok>
}
fn Chien.presenter() returns @ {
    result <@chien>
}""")

    def test_rejects_unknown_parent_type(self):
        with self.assertRaisesRegex(SemanticError, "Type parent inconnu"):
            self.analyze("type Enfant extends Absent {\n}")

    def test_rejects_unknown_property_type(self):
        with self.assertRaisesRegex(SemanticError, "Type inconnu 'Inconnu'"):
            self.analyze("type Profil {\n    valeur: Inconnu\n}")

    def test_rejects_unknown_parameter_type(self):
        with self.assertRaisesRegex(SemanticError, "paramètre 'valeur'"):
            self.analyze("fn traiter(valeur: Inconnu) returns $ {\n}")

    def test_rejects_unknown_return_type(self):
        with self.assertRaisesRegex(SemanticError, "Type de retour inconnu"):
            self.analyze("fn traiter() returns Inconnu {\n}")

    def test_rejects_inheritance_cycles_before_execution(self):
        source = """type A extends B {
}
type B extends A {
}"""
        with self.assertRaisesRegex(SemanticError, "Cycle d'héritage"):
            self.analyze(source)

    def test_rejects_duplicate_function_signatures(self):
        source = """fn calculer(n: $) returns $ {
    result n
}
fn calculer(valeur: $) returns $ {
    result valeur
}"""
        with self.assertRaisesRegex(SemanticError, "Surcharge dupliquée"):
            self.analyze(source)

    def test_allows_overloads_with_different_parameter_types(self):
        self.analyze("""fn afficher(n: $) returns @ {
    result <@nombre>
}
fn afficher(texte: @) returns @ {
    result texte
}""")

    def test_allows_module_qualified_function_names(self):
        self.analyze("""fn outils.calculer(n: $) returns $ {
    result n
}""")

    def test_accepts_fixed_width_integer_types_for_system_interfaces(self):
        self.analyze("""type RegisterSnapshot {
    flags: u64
    status: u32
    delta: i16
}
fn read_status(address: u64) returns u32 {
    result <$0>
}""")

    def test_rejects_unknown_fixed_width_integer_type(self):
        with self.assertRaisesRegex(SemanticError, "Type inconnu 'u128'"):
            self.analyze("fn lire(adresse: u128) returns $ {\n    result <$0>\n}")

    def test_byte_array_conversion_types_are_checked(self):
        self.analyze("""fn encode(value: u32) returns u32 {
    result from_le_bytes(to_le_bytes(value), <@u32>)
}
bytes = list { <$1>, <$2>, <$3>, <$4> }
decoded = from_be_bytes(bytes, <@u32>)""")

    def test_byte_array_encoding_rejects_generic_integer(self):
        with self.assertRaisesRegex(SemanticError, "entier de largeur fixe"):
            self.analyze("bytes = to_le_bytes(<$1>)")

    def test_byte_array_decoding_rejects_unknown_target_type(self):
        with self.assertRaisesRegex(SemanticError, "type cible"):
            self.analyze("bytes = list { <$1> }\nvalue = from_be_bytes(bytes, <@u128>)")

    def test_byte_swap_requires_fixed_width_integer(self):
        self.analyze("""fn swap(value: u32) returns u32 {
    result byte_swap(value)
}""")

    def test_byte_swap_rejects_generic_integer(self):
        with self.assertRaisesRegex(SemanticError, "entier de largeur fixe"):
            self.analyze("resultat = byte_swap(<$1>)")

    def test_accepts_arithmetic_on_fixed_width_integers(self):
        self.analyze("fn incrementer(compteur: u64) returns u64 {\n    result compteur + <$1>\n}")

    def test_const_reference_is_statically_read_only(self):
        self.analyze("""const value = <$4>
pointer = ref_const(value)
observed = deref(pointer)""")

    def test_const_pointer_cannot_be_used_with_store(self):
        with self.assertRaisesRegex(SemanticError, "type Pointer en premier argument"):
            self.analyze("""value = <$4>
pointer = ref_const(value)
store(pointer, <$8>)""")

    def test_typed_pointer_accepts_custom_structures(self):
        self.analyze("""type Registre {
    code: u32
}
registre = Registre {
    code = <$12>
}
pointer = ref_as(registre, <@Registre>)
fn lire(pointer: Pointer_Registre) returns Registre {
    result deref(pointer)
}
copie = lire(pointer)""")

    def test_typed_pointer_rejects_unrelated_structures(self):
        with self.assertRaisesRegex(SemanticError, "Type incompatible avec le type pointé"):
            self.analyze("""type Registre {
    code: u32
}
type Autre {
    code: u32
}
registre = Registre {
    code = <$12>
}
pointer = ref_as(registre, <@Registre>)
autre = Autre {
    code = <$99>
}
store(pointer, autre)""")

    def test_bit_field_helpers_are_statically_typed(self):
        self.analyze("""fn update(value: u32) returns u32 {
    result insert_bits(bit_set(value, <$1>), <$4>, <$3>, <$5>)
}
fn has_flag(value: u32) returns Boolean {
    result bit_test(value, <$1>)
}""")

    def test_insert_bits_rejects_incompatible_field_type(self):
        with self.assertRaisesRegex(SemanticError, "La valeur insérée doit utiliser le type 'u32'"):
            self.analyze("""fn update(value: u32, field: u16) returns u32 {
    result insert_bits(value, <$0>, <$4>, field)
}""")

    def test_bit_test_rejects_text_index(self):
        with self.assertRaisesRegex(SemanticError, "L'index du bit doit être un entier"):
            self.analyze("""fn test(value: u8) returns Boolean {
    result bit_test(value, <@one>)
}""")

    def test_fixed_width_bitwise_operations_are_statically_typed(self):
        self.analyze("""fn combine(flags: u32, mask: u32) returns u32 {
    result bit_or(bit_and(flags, mask), bit_not(mask))
}""")

    def test_shift_rejects_non_numeric_count(self):
        with self.assertRaisesRegex(SemanticError, "nombre de bits de décalage"):
            self.analyze("""fn move(value: u8) returns u8 {
    result shift_left(value, <@many>)
}""")

    def test_bitwise_operations_reject_generic_numbers(self):
        with self.assertRaisesRegex(SemanticError, "entier de largeur fixe"):
            self.analyze("resultat = bit_not(<$3>)")

    def test_bitwise_operations_reject_mixed_widths(self):
        with self.assertRaisesRegex(SemanticError, "doivent utiliser le type 'u32'"):
            self.analyze("""fn combine(a: u32, b: u16) returns u32 {
    result bit_and(a, b)
}""")

    def test_field_pointer_infers_field_type(self):
        self.analyze("""type Registre {
    code: u32
}
registre = Registre {
    code = <$12>
}
pointer = ref_as(registre, <@Registre>)
code_pointer = field_ref(pointer, <@code>)
fn lire(pointer: Pointer_u32) returns u32 {
    result deref(pointer)
}
valeur = lire(code_pointer)""")

    def test_field_pointer_rejects_unknown_field(self):
        with self.assertRaisesRegex(SemanticError, "Champ inconnu 'absent'"):
            self.analyze("""type Registre {
    code: u32
}
registre = Registre {
    code = <$12>
}
pointer = ref_as(registre, <@Registre>)
missing = field_ref(pointer, <@absent>)""")

    def test_const_field_pointer_is_read_only(self):
        with self.assertRaisesRegex(SemanticError, "type Pointer en premier argument"):
            self.analyze("""type Registre {
    code: u32
}
const registre = Registre {
    code = <$12>
}
pointer = ref_const_as(registre, <@Registre>)
code_pointer = field_ref(pointer, <@code>)
store(code_pointer, <$4>)""")

    def test_typed_pointer_preserves_pointee_type(self):
        self.analyze("""value = <$4>
pointer = ref_as(value, <@u32>)
fn read(pointer: Pointer_u32) returns u32 {
    result deref(pointer)
}
observed = read(pointer)""")

    def test_typed_pointer_rejects_incompatible_store(self):
        with self.assertRaisesRegex(SemanticError, "Type incompatible avec le type pointé"):
            self.analyze("""value = <$4>
pointer = ref_as(value, <@u32>)
store(pointer, <@wrong>)""")

    def test_typed_pointer_rejects_incompatible_variable_type(self):
        with self.assertRaisesRegex(SemanticError, "Type de variable incompatible"):
            self.analyze("""value = <@text>
pointer = ref_as(value, <@u32>)""")

    def test_pointer_reference_builtins_are_statically_typed(self):
        self.analyze("""value = <$4>
pointer = ref(value)
store(pointer, <$8>)
observed = deref(pointer)""")

    def test_pointer_reference_rejects_unknown_variable(self):
        with self.assertRaisesRegex(SemanticError, "Variable inconnue : 'missing'"):
            self.analyze("pointer = ref(missing)")

    def test_pointer_store_rejects_incompatible_value(self):
        with self.assertRaisesRegex(SemanticError, "Type incompatible pour l'écriture"):
            self.analyze("""value = <$4>
store(ref(value), <@wrong>)""")

    def test_pointer_dereference_rejects_non_pointer(self):
        with self.assertRaisesRegex(SemanticError, "deref' attend une valeur de type Pointer"):
            self.analyze("value = deref(<$3>)")

    def test_memory_layout_builtins_are_statically_typed(self):
        self.analyze("""type Header {
    tag: u8
    flags: u32
}
size = size_of(<@Header>)
alignment = align_of(<@Header>)
offset = offset_of(<@Header>, <@flags>)""")

    def test_field_layout_builtins_are_statically_typed(self):
        self.analyze("""type Header {
    tag: u8
    flags: u32
}
field_size = field_size_of(<@Header>, <@flags>)
field_alignment = field_align_of(<@Header>, <@flags>)""")

    def test_field_layout_builtins_reject_unknown_field(self):
        with self.assertRaisesRegex(SemanticError, "Champ inconnu 'missing'"):
            self.analyze("""type Header {
    tag: u8
}
size = field_size_of(<@Header>, <@missing>)""")

    def test_memory_layout_rejects_unknown_type(self):
        with self.assertRaisesRegex(SemanticError, "Type inconnu 'Missing'"):
            self.analyze('size = size_of(<@Missing>)')

    def test_memory_layout_rejects_unknown_field(self):
        with self.assertRaisesRegex(SemanticError, "Champ inconnu 'missing'"):
            self.analyze("""type Header {
    tag: u8
}
offset = offset_of(<@Header>, <@missing>)""")

    def test_rejects_duplicate_type_declarations(self):
        with self.assertRaisesRegex(SemanticError, "Type déjà déclaré"):
            self.analyze("type Profil {\n}\ntype Profil {\n}")


    def test_rejects_numeric_operand_for_logical_operator(self):
        with self.assertRaisesRegex(SemanticError, "deux booléens"):
            self.analyze("valeur = <$1> and true")

    def test_rejects_non_boolean_if_condition(self):
        with self.assertRaisesRegex(SemanticError, "condition de 'if'"):
            self.analyze("if <$1> {\n    valeur = <$2>\n}")

    def test_rejects_incompatible_function_return_literal(self):
        source = "fn calculer() returns $ {\n    result <@pas un nombre>\n}"
        with self.assertRaisesRegex(SemanticError, "Type de retour incompatible"):
            self.analyze(source)

    def test_rejects_object_with_unknown_property(self):
        source = "type Profil {\n    age: $\n}\np = Profil {\n    nom = <@Ada>\n    age = <$14>\n}"
        with self.assertRaisesRegex(SemanticError, "Propriété inconnue 'nom'"):
            self.analyze(source)

    def test_rejects_object_property_type_mismatch(self):
        source = "type Profil {\n    age: $\n}\np = Profil {\n    age = <@quatorze>\n}"
        with self.assertRaisesRegex(SemanticError, "Type incompatible pour la propriété 'age'"):
            self.analyze(source)

    def test_rejects_assignment_type_change(self):
        with self.assertRaisesRegex(SemanticError, "Type incompatible pour 'valeur'"):
            self.analyze("valeur = <$1>\nvaleur = <@texte>")

    def test_accepts_child_object_where_parent_type_is_expected(self):
        self.analyze("type Animal {\n    nom: @\n}\ntype Chien extends Animal {\n    race: @\n}\nfn traiter(animal: Animal) returns Animal {\n    result animal\n}")


    def test_rejects_unknown_top_level_variable(self):
        with self.assertRaisesRegex(SemanticError, "Variable inconnue : 'absente'"):
            self.analyze("resultat = absente")

    def test_rejects_unknown_variable_in_expression(self):
        with self.assertRaisesRegex(SemanticError, "Variable inconnue : 'manquante'"):
            self.analyze("resultat = <$2> + manquante")

    def test_rejects_deleting_unknown_variable(self):
        with self.assertRaisesRegex(SemanticError, "Variable inconnue : 'fantome'"):
            self.analyze("delete fantome")

    def test_rejects_mutating_unknown_object(self):
        source = "profil {\n    age = <$14>\n}"
        with self.assertRaisesRegex(SemanticError, "Objet inconnu : 'profil'"):
            self.analyze(source)

    def test_rejects_adding_to_unknown_list(self):
        source = "nombres {\n    add = <$1>\n}"
        with self.assertRaisesRegex(SemanticError, "Liste inconnue : 'nombres'"):
            self.analyze(source)

    def test_function_parameters_remain_validated_in_their_scope(self):
        self.analyze("fn doubler(n: $) returns $ {\n    result n * <$2>\n}")


if __name__ == "__main__":
    unittest.main()
