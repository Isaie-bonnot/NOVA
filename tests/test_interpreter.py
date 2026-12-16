import unittest
from pathlib import Path

from nova.lexer import Lexer, LexerError
from nova.parser import Parser, ParserError
from nova.runtime import Runtime, RuntimeErrorNOVA


class InterpreterTests(unittest.TestCase):
    def run_source(self, source: str):
        tokens = Lexer(source).tokenize()
        statements = Parser(tokens).parse()
        return Runtime().execute(statements)


    def test_fixed_width_unsigned_integer_accepts_in_range_values(self):
        source = """fn lire_registre(valeur: u32) returns u32 {
    result valeur
}
sortie = lire_registre(<$4294967295>)"""
        result = self.run_source(source)
        self.assertEqual(result["sortie"], 4294967295)

    def test_fixed_width_unsigned_integer_rejects_negative_values(self):
        source = """fn lire_registre(valeur: u32) returns u32 {
    result valeur
}
sortie = lire_registre(<$-1>)"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Type incorrect"):
            self.run_source(source)

    def test_fixed_width_unsigned_integer_rejects_overflow(self):
        source = """fn lire_registre(valeur: u8) returns u8 {
    result valeur
}
sortie = lire_registre(<$256>)"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Type incorrect"):
            self.run_source(source)

    def test_fixed_width_signed_integer_accepts_negative_values(self):
        source = """fn temperature(valeur: i16) returns i16 {
    result valeur
}
sortie = temperature(<$-32768>)"""
        result = self.run_source(source)
        self.assertEqual(result["sortie"], -32768)

    def test_fixed_width_integer_object_properties_are_range_checked(self):
        source = """type Device {
    id: u16
}
d = Device {
    id = <$65536>
}"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Type incorrect"):
            self.run_source(source)

    def test_typed_pointer_reads_and_writes_structured_value(self):
        source = """type Registre {
    code: u32
}
type RegistreEtendu extends Registre {
    actif: @
}
registre = RegistreEtendu {
    code = <$12>
    actif = <@oui>
}
pointer = ref_as(registre, <@Registre>)
avant = get(deref(pointer), <@code>)
autre = Registre {
    code = <$99>
}
store(pointer, autre)
apres = get(deref(pointer), <@code>)"""
        result = self.run_source(source)
        self.assertEqual(result["avant"], 12)
        self.assertEqual(result["apres"], 99)

    def test_typed_pointer_rejects_unrelated_structured_value(self):
        source = """type Registre {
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
store(pointer, autre)"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "type pointé"):
            self.run_source(source)

    def test_fixed_width_bitwise_operations(self):
        source = """fn combine(flags: u32) returns u32 {
    result bit_or(bit_and(flags, <$15>), <$32>)
}
resultat = combine(<$11>)"""
        result = self.run_source(source)
        self.assertEqual(result["resultat"], 43)

    def test_byte_swap_preserves_fixed_width_and_reverses_bytes(self):
        source = """fn swap(value: u32) returns u32 {
    result byte_swap(value)
}
resultat = swap(<$305419896>)"""
        result = self.run_source(source)
        self.assertEqual(result["resultat"], 2018915346)

    def test_byte_swap_handles_signed_fixed_width_values(self):
        source = """fn swap(value: i16) returns i16 {
    result byte_swap(value)
}
resultat = swap(<$-2>)"""
        result = self.run_source(source)
        self.assertEqual(result["resultat"], -257)

    def test_integer_to_little_and_big_endian_bytes(self):
        source = """fn reverse_le(value: u32) returns u32 {
    result from_be_bytes(to_le_bytes(value), <@u32>)
}
fn reverse_be(value: u32) returns u32 {
    result from_le_bytes(to_be_bytes(value), <@u32>)
}
little = reverse_le(<$305419896>)
big = reverse_be(<$305419896>)"""
        result = self.run_source(source)
        self.assertEqual(result["little"], 2018915346)
        self.assertEqual(result["big"], 2018915346)

    def test_integer_from_little_and_big_endian_bytes(self):
        source = """little = list { <$120>, <$86>, <$52>, <$18> }
big = list { <$18>, <$52>, <$86>, <$120> }
a = from_le_bytes(little, <@u32>)
b = from_be_bytes(big, <@u32>)"""
        result = self.run_source(source)
        self.assertEqual(result["a"], 305419896)
        self.assertEqual(result["b"], 305419896)

    def test_signed_integer_byte_conversion(self):
        source = """fn decode_reversed(value: i16) returns i16 {
    result from_le_bytes(to_be_bytes(value), <@i16>)
}
decoded = decode_reversed(<$-2>)"""
        result = self.run_source(source)
        self.assertEqual(result["decoded"], -257)

    def test_from_bytes_rejects_wrong_length_and_invalid_octets(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "exactement 4 octet"):
            self.run_source("bytes = list { <$1> }\nvalue = from_le_bytes(bytes, <@u32>)")
        with self.assertRaisesRegex(RuntimeErrorNOVA, "entre 0 et 255"):
            self.run_source("bytes = list { <$256> }\nvalue = from_le_bytes(bytes, <@u8>)")

    def test_byte_swap_rejects_generic_integer(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "type entier fixe"):
            self.run_source("resultat = byte_swap(<$1>)")

    def test_fixed_width_bit_not_uses_declared_width(self):
        source = """fn invert(flags: u8) returns u8 {
    result bit_not(flags)
}
resultat = invert(<$0>)"""
        result = self.run_source(source)
        self.assertEqual(result["resultat"], 255)

    def test_fixed_width_shift_operations(self):
        source = """fn move(flags: u16) returns u16 {
    result shift_right(shift_left(flags, <$3>), <$1>)
}
resultat = move(<$5>)"""
        result = self.run_source(source)
        self.assertEqual(result["resultat"], 20)

    def test_bit_test_set_clear_and_toggle(self):
        source = """fn update(value: u8) returns u8 {
    result bit_clear(bit_toggle(bit_set(value, <$2>), <$1>), <$1>)
}
resultat = update(<$1>)
present = bit_test(resultat, <$2>)"""
        result = self.run_source(source)
        self.assertEqual(result["resultat"], 5)
        self.assertTrue(result["present"])

    def test_extract_and_insert_bit_fields(self):
        source = """fn update(value: u16) returns u16 {
    result insert_bits(value, <$4>, <$3>, <$5>)
}
updated = update(<$0>)
extrait = extract_bits(updated, <$4>, <$3>)"""
        result = self.run_source(source)
        self.assertEqual(result["updated"], 80)
        self.assertEqual(result["extrait"], 5)

    def test_insert_bit_field_rejects_value_that_does_not_fit(self):
        source = """fn update(value: u8) returns u8 {
    result insert_bits(value, <$2>, <$2>, <$4>)
}
updated = update(<$0>)"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "dépasse la capacité"):
            self.run_source(source)

    def test_bit_field_rejects_range_outside_integer_width(self):
        source = """fn update(value: u8) returns u8 {
    result extract_bits(value, <$7>, <$2>)
}
updated = update(<$0>)"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "largeur du champ"):
            self.run_source(source)

    def test_bitwise_operations_update_struct_register_field(self):
        source = """type Register {
    flags: u8
}
register = Register {
    flags = <$5>
}
pointer = ref_as(register, <@Register>)
flags_pointer = field_ref(pointer, <@flags>)
flags = deref(flags_pointer)
updated = bit_xor(bit_or(flags, <$8>), <$1>)
store(flags_pointer, updated)
resultat = get(register, <@flags>)"""
        result = self.run_source(source)
        self.assertEqual(result["resultat"], 12)

    def test_unsigned_right_shift_does_not_sign_extend(self):
        source = """fn move(value: u8) returns u8 {
    result shift_right(value, <$1>)
}
resultat = move(<$128>)"""
        result = self.run_source(source)
        self.assertEqual(result["resultat"], 64)

    def test_signed_right_shift_is_arithmetic(self):
        source = """fn move(value: i8) returns i8 {
    result shift_right(value, <$1>)
}
resultat = move(<$-4>)"""
        result = self.run_source(source)
        self.assertEqual(result["resultat"], -2)

    def test_shift_rejects_count_outside_width(self):
        source = """fn move(value: u8) returns u8 {
    result shift_left(value, <$8>)
}
resultat = move(<$1>)"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "décalage"):
            self.run_source(source)

    def test_field_pointer_reads_and_writes_struct_field(self):
        source = """type Registre {
    code: u32
}
registre = Registre {
    code = <$12>
}
pointer = ref_as(registre, <@Registre>)
code_pointer = field_ref(pointer, <@code>)
avant = deref(code_pointer)
store(code_pointer, <$42>)
apres = get(registre, <@code>)"""
        result = self.run_source(source)
        self.assertEqual(result["avant"], 12)
        self.assertEqual(result["apres"], 42)

    def test_field_pointer_supports_nested_structures(self):
        source = """type Interne {
    code: u16
}
type Externe {
    interne: Interne
}
objet = Externe {
    interne = Interne {
        code = <$7>
    }
}
outer_pointer = ref_as(objet, <@Externe>)
inner_pointer = field_ref(outer_pointer, <@interne>)
code_pointer = field_ref(inner_pointer, <@code>)
store(code_pointer, <$33>)
resultat = get(get(objet, <@interne>), <@code>)"""
        result = self.run_source(source)
        self.assertEqual(result["resultat"], 33)

    def test_typed_pointer_reads_and_writes_fixed_width_value(self):
        source = """value = <$10>
pointer = ref_as(value, <@u8>)
before = deref(pointer)
store(pointer, <$200>)
after = deref(pointer)"""
        result = self.run_source(source)
        self.assertEqual(result["before"], 10)
        self.assertEqual(result["after"], 200)

    def test_typed_pointer_rejects_out_of_range_write(self):
        source = """value = <$10>
pointer = ref_as(value, <@u8>)
store(pointer, <$300>)"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "dépasse les limites"):
            self.run_source(source)

    def test_const_reference_can_read_constant(self):
        source = """const value = <$5>
pointer = ref_const(value)
observed = deref(pointer)"""
        self.assertEqual(self.run_source(source)["observed"], 5)

    def test_const_reference_rejects_write(self):
        source = """value = <$5>
pointer = ref_const(value)
store(pointer, <$8>)"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "lecture seule"):
            self.run_source(source)

    def test_const_reference_can_be_passed_to_const_pointer_parameter(self):
        source = """fn read(pointer: ConstPointer) returns $ {
    result deref(pointer)
}
const value = <$12>
observed = read(ref_const(value))"""
        self.assertEqual(self.run_source(source)["observed"], 12)

    def test_reference_reads_and_writes_variable(self):
        source = """value = <$10>
pointer = ref(value)
before = deref(pointer)
store(pointer, <$25>)
after = value"""
        result = self.run_source(source)
        self.assertEqual(result["before"], 10)
        self.assertEqual(result["after"], 25)

    def test_reference_aliases_original_variable(self):
        source = """value = <$4>
pointer = ref(value)
store(pointer, <$9>)
value = value + <$1>
observed = deref(pointer)"""
        self.assertEqual(self.run_source(source)["observed"], 10)

    def test_reference_rejects_non_variable_target(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "directement le nom d'une variable"):
            self.run_source("pointer = ref(<$5>)")

    def test_reference_rejects_constant_target(self):
        source = """const value = <$5>
pointer = ref(value)"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "constante 'value'"):
            self.run_source(source)

    def test_reference_rejects_incompatible_write(self):
        source = """value = <$5>
pointer = ref(value)
store(pointer, <@wrong>)"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Type incompatible"):
            self.run_source(source)

    def test_reference_rejects_deleted_target(self):
        source = """value = <$5>
pointer = ref(value)
delete value
observed = deref(pointer)"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "n'existe plus"):
            self.run_source(source)

    def test_reference_to_local_variable_expires_after_function(self):
        source = """fn make_pointer() returns Pointer {
    local = <$5>
    result ref(local)
}
pointer = make_pointer()
value = deref(pointer)"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "portée de 'local' n'est plus active"):
            self.run_source(source)

    def test_function_can_receive_pointer_parameter(self):
        source = """fn update(pointer: Pointer) returns Nothing {
    store(pointer, <$12>)
}
value = <$3>
update(ref(value))
observed = value"""
        self.assertEqual(self.run_source(source)["observed"], 12)

    def test_size_of_uses_natural_field_alignment(self):
        source = """type Header {
    tag: u8
    flags: u32
    length: u64
}
taille = size_of(<@Header>)
alignement = align_of(<@Header>)
decalage_flags = offset_of(<@Header>, <@flags>)
decalage_length = offset_of(<@Header>, <@length>)"""
        result = self.run_source(source)
        self.assertEqual(result["taille"], 16)
        self.assertEqual(result["alignement"], 8)
        self.assertEqual(result["decalage_flags"], 4)
        self.assertEqual(result["decalage_length"], 8)

    def test_memory_layout_supports_nested_custom_types(self):
        source = """type Pair {
    first: u16
    second: u16
}
type Packet {
    marker: u8
    pair: Pair
    checksum: u32
}
taille = size_of(<@Packet>)
offset = offset_of(<@Packet>, <@checksum>)"""
        result = self.run_source(source)
        self.assertEqual(result["taille"], 12)
        self.assertEqual(result["offset"], 8)

    def test_memory_layout_reports_field_size_and_alignment(self):
        source = """type Pair {
    first: u16
    second: u32
}
field_size = field_size_of(<@Pair>, <@second>)
field_alignment = field_align_of(<@Pair>, <@second>)"""
        result = self.run_source(source)
        self.assertEqual(result["field_size"], 4)
        self.assertEqual(result["field_alignment"], 4)

    def test_memory_layout_reports_nested_field_size_and_alignment(self):
        source = """type Inner {
    value: u64
}
type Outer {
    header: u8
    data: Inner
}
field_size = field_size_of(<@Outer>, <@data>)
field_alignment = field_align_of(<@Outer>, <@data>)"""
        result = self.run_source(source)
        self.assertEqual(result["field_size"], 8)
        self.assertEqual(result["field_alignment"], 8)

    def test_memory_layout_rejects_unspecified_dynamic_field_types(self):
        source = """type InvalidHeader {
    name: @
}
taille = size_of(<@InvalidHeader>)"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "disposition mémoire n'est pas définie"):
            self.run_source(source)

    def test_memory_layout_rejects_recursive_types(self):
        source = """type Recursive {
    next: Recursive
}
taille = size_of(<@Recursive>)"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Disposition mémoire récursive"):
            self.run_source(source)

    def test_memory_layout_rejects_unknown_field(self):
        source = """type Header {
    tag: u8
}
offset = offset_of(<@Header>, <@missing>)"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Champ inconnu 'missing'"):
            self.run_source(source)

    def test_function_returns_number(self):
        source = """fn additionner(a: $, b: $) returns $ {
    result a + b
}
total = additionner(<$4>, <$6>)"""
        result = self.run_source(source)
        self.assertEqual(result["total"], 10)

    def test_function_local_assignment_does_not_change_global(self):
        source = """valeur = <$10>
fn modifier() returns $ {
    valeur = <$99>
    result valeur
}
sortie = modifier()"""
        result = self.run_source(source)
        self.assertEqual(result["valeur"], 10)
        self.assertEqual(result["sortie"], 99)

    def test_nothing_function_cannot_be_assigned(self):
        source = """fn initialiser() returns Nothing {
    valeur = <$8>
}
sortie = initialiser()"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "ne peut pas être utilisée comme valeur"):
            self.run_source(source)

    def test_function_parameters_are_locally_scoped(self):
        source = """valeur = <$100>
fn doubler(valeur: $) returns $ {
    result valeur * <$2>
}
sortie = doubler(<$7>)"""
        result = self.run_source(source)
        self.assertEqual(result["valeur"], 100)
        self.assertEqual(result["sortie"], 14)

    def test_recursive_function(self):
        source = """fn factorielle(n: $) returns $ {
    if n == <$0> {
        result <$1>
    }
    result n * factorielle(n - <$1>)
}
sortie = factorielle(<$5>)"""
        result = self.run_source(source)
        self.assertEqual(result["sortie"], 120)

    def test_equality_compares_values(self):
        result = self.run_source("""egal = <$5> == <$5>
different = <@a> == <@b>""")
        self.assertIs(result["egal"], True)
        self.assertIs(result["different"], False)

    def test_function_rejects_wrong_argument_type(self):
        source = """fn doubler(n: $) returns $ {
    result n * <$2>
}
sortie = doubler(<@sept>)"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Type incorrect"):
            self.run_source(source)

    def test_function_rejects_wrong_return_type(self):
        source = """fn nom() returns @ {
    result <$42>
}
sortie = nom()"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Type incorrect"):
            self.run_source(source)

    def test_function_requires_result_when_value_is_declared(self):
        source = """fn rien() returns $ {
    valeur = <$1>
}
sortie = rien()"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "doit renvoyer"):
            self.run_source(source)

    def test_nothing_function_can_be_called_as_statement(self):
        source = """fn initialiser() returns Nothing {
    valeur = <$8>
}
initialiser()"""
        result = self.run_source(source)
        self.assertEqual(result, {})

    def test_function_argument_count_is_checked(self):
        source = """fn additionner(a: $, b: $) returns $ {
    result a + b
}
sortie = additionner(<$1>)"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "attend 2 argument"):
            self.run_source(source)

    def test_functions_can_be_called_before_their_declaration(self):
        source = """sortie = carre(<$4>)
fn carre(n: $) returns $ {
    result n * n
}"""
        result = self.run_source(source)
        self.assertEqual(result["sortie"], 16)

    def test_list_literal_and_indexing(self):
        source = """nombres = list { <$2>, <$4>, <$6> }
premier = nombres{0}
dernier = nombres{2}"""
        result = self.run_source(source)
        self.assertEqual(result["nombres"], [2, 4, 6])
        self.assertEqual(result["premier"], 2)
        self.assertEqual(result["dernier"], 6)

    def test_list_add_block(self):
        source = """nombres = list { <$1>, <$2> }
nombres {
    add = <$3>
    add = <$4>
}
dernier = nombres{3}"""
        result = self.run_source(source)
        self.assertEqual(result["nombres"], [1, 2, 3, 4])
        self.assertEqual(result["dernier"], 4)

    def test_heterogeneous_list_is_supported_in_bootstrap(self):
        result = self.run_source("valeurs = list { <$1>, <@deux>, true }")
        self.assertEqual(result["valeurs"], [1, "deux", True])

    def test_empty_list(self):
        result = self.run_source("valeurs = list {}")
        self.assertEqual(result["valeurs"], [])

    def test_list_index_must_be_integer(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "doit être un entier"):
            self.run_source("valeurs = list { <$1> }\nitem = valeurs{true}")

    def test_list_index_must_be_in_range(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "hors limites"):
            self.run_source("valeurs = list { <$1> }\nitem = valeurs{2}")

    def test_add_requires_existing_list(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Liste inconnue"):
            self.run_source("""manquante {
    add = <$1>
}""")

    def test_loop_iterates_over_a_list(self):
        source = """nombres = list { <$1>, <$2>, <$3> }
somme = <$0>
loop element in nombres {
    somme = somme + element
}"""
        result = self.run_source(source)
        self.assertEqual(result["somme"], 6)
        self.assertNotIn("element", result)

    def test_skip_skips_current_iteration(self):
        source = """nombres = list { <$1>, <$2>, <$3>, <$4> }
somme = <$0>
loop element in nombres {
    if element == <$2> {
        skip
    }
    somme = somme + element
}"""
        result = self.run_source(source)
        self.assertEqual(result["somme"], 8)

    def test_break_exits_current_loop(self):
        source = """nombres = list { <$1>, <$2>, <$3>, <$4> }
somme = <$0>
loop element in nombres {
    if element == <$3> {
        break
    }
    somme = somme + element
}"""
        result = self.run_source(source)
        self.assertEqual(result["somme"], 3)

    def test_break_works_in_times_loop(self):
        source = """compteur = <$0>
times <$8> {
    compteur = compteur + <$1>
    if compteur == <$3> {
        break
    }
}"""
        result = self.run_source(source)
        self.assertEqual(result["compteur"], 3)

    def test_break_outside_loop_is_rejected(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "break.*boucle"):
            self.run_source("break")

    def test_skip_outside_loop_is_rejected(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "skip.*boucle"):
            self.run_source("skip")

    def test_loop_requires_a_list(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "doit être une liste"):
            self.run_source("""nombre = <$7>
loop element in nombre {
    resultat = element
}""")

    def test_function_has_its_own_loop_control_scope(self):
        source = """nombres = list { <$1> }
fn invalide() returns Nothing {
    break
}
loop element in nombres {
    invalide()
}"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "break.*boucle"):
            self.run_source(source)

    def test_loop_inside_function_can_read_global_list(self):
        source = """nombres = list { <$2>, <$3>, <$4> }
fn calculer() returns $ {
    total = <$0>
    loop element in nombres {
        total = total + element
    }
    result total
}
sortie = calculer()"""
        result = self.run_source(source)
        self.assertEqual(result["sortie"], 9)

    def test_constant_can_be_read(self):
        result = self.run_source("const TAUX = <$20>\nprix = TAUX")
        self.assertEqual(result["prix"], 20)

    def test_constant_cannot_be_modified(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Impossible de modifier la constante"):
            self.run_source("const TAUX = <$20>\nTAUX = <$25>")

    def test_constant_cannot_be_deleted(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Impossible de supprimer la constante"):
            self.run_source("const TAUX = <$20>\ndelete TAUX")

    def test_duplicate_constant_is_rejected(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "existe déjà"):
            self.run_source("const MODE = <@production>\nconst MODE = <@test>")

    def test_global_declaration_allows_function_to_update_global(self):
        source = """score = <$1>
fn modifier() returns Nothing {
    global score
    score = <$2>
}
modifier()"""
        result = self.run_source(source)
        self.assertEqual(result["score"], 2)

    def test_function_assignment_stays_local_without_global(self):
        source = """score = <$1>
fn modifier() returns Nothing {
    score = <$2>
}
modifier()"""
        result = self.run_source(source)
        self.assertEqual(result["score"], 1)

    def test_global_cannot_be_declared_at_top_level(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "que dans une fonction"):
            self.run_source("global score")

    def test_global_cannot_shadow_parameter(self):
        source = """fn modifier(score: $) returns Nothing {
    global score
}
modifier(<$1>)"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "existe déjà localement"):
            self.run_source(source)

    def test_delete_removes_variable(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Variable inconnue"):
            self.run_source("score = <$1>\ndelete score\nresultat = score")

    def test_delete_unknown_variable_is_rejected(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Variable inconnue"):
            self.run_source("delete manquante")

    def test_function_must_declare_global_before_deleting_global(self):
        source = """score = <$1>
fn supprimer() returns Nothing {
    delete score
}
supprimer()"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "avec 'global'"):
            self.run_source(source)

    def test_function_can_delete_declared_global(self):
        source = """score = <$1>
fn supprimer() returns Nothing {
    global score
    delete score
}
supprimer()
resultat = score"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Variable inconnue"):
            self.run_source(source)

    def test_function_can_delete_local_variable(self):
        source = """fn supprimer() returns $ {
    valeur = <$5>
    delete valeur
    valeur = <$8>
    result valeur
}
sortie = supprimer()"""
        result = self.run_source(source)
        self.assertEqual(result["sortie"], 8)

    def test_custom_object_creation_and_get(self):
        source = """type Utilisateur {
    nom: @
    age: $
}
utilisateur = Utilisateur {
    nom = <@Isaie>
    age = <$15>
}
nom = get(utilisateur, <@nom>)
age = get(utilisateur, <@age>)"""
        result = self.run_source(source)
        self.assertEqual(result["nom"], "Isaie")
        self.assertEqual(result["age"], 15)

    def test_object_property_can_be_modified(self):
        source = """type Utilisateur {
    nom: @
    age: $
}
utilisateur = Utilisateur {
    nom = <@Isaie>
    age = <$15>
}
utilisateur {
    age = <$16>
}
age = get(utilisateur, <@age>)"""
        result = self.run_source(source)
        self.assertEqual(result["age"], 16)

    def test_object_creation_requires_all_properties(self):
        source = """type Utilisateur {
    nom: @
    age: $
}
utilisateur = Utilisateur {
    nom = <@Isaie>
}"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "manquante"):
            self.run_source(source)

    def test_object_creation_rejects_unknown_property(self):
        source = """type Utilisateur {
    nom: @
}
utilisateur = Utilisateur {
    nom = <@Isaie>
    taille = <$170>
}"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Propriété inconnue"):
            self.run_source(source)

    def test_object_property_type_is_checked(self):
        source = """type Utilisateur {
    age: $
}
utilisateur = Utilisateur {
    age = <@quinze>
}"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Type incorrect"):
            self.run_source(source)

    def test_object_mutation_checks_property_type(self):
        source = """type Utilisateur {
    age: $
}
utilisateur = Utilisateur {
    age = <$15>
}
utilisateur {
    age = <@quinze>
}"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Type incorrect"):
            self.run_source(source)

    def test_get_rejects_unknown_property(self):
        source = """type Utilisateur {
    nom: @
}
utilisateur = Utilisateur {
    nom = <@Isaie>
}
inconnu = get(utilisateur, <@age>)"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Propriété inconnue"):
            self.run_source(source)

    def test_get_requires_text_property_name(self):
        source = """type Utilisateur {
    nom: @
}
utilisateur = Utilisateur {
    nom = <@Isaie>
}
inconnu = get(utilisateur, <$1>)"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "doit être du texte"):
            self.run_source(source)

    def test_nested_custom_object_types(self):
        source = """type Adresse {
    rue: @
}
type Utilisateur {
    adresse: Adresse
}
utilisateur = Utilisateur {
    adresse = Adresse {
        rue = <@Rue Nova>
    }
}
rue = get(get(utilisateur, <@adresse>), <@rue>)"""
        result = self.run_source(source)
        self.assertEqual(result["rue"], "Rue Nova")

    def test_custom_object_types_work_in_function_signatures(self):
        source = """type Utilisateur {
    nom: @
}
fn obtenir_nom(personne: Utilisateur) returns @ {
    result get(personne, <@nom>)
}
utilisateur = Utilisateur {
    nom = <@Isaie>
}
nom = obtenir_nom(utilisateur)"""
        result = self.run_source(source)
        self.assertEqual(result["nom"], "Isaie")

    def test_value_equality_and_object_identity(self):
        source = """type Utilisateur {
    nom: @
}
premier = Utilisateur {
    nom = <@Isaie>
}
meme_reference = premier
copie = Utilisateur {
    nom = <@Isaie>
}
valeurs_egales = premier == copie
identite_meme = premier === meme_reference
identite_differente = premier === copie"""
        result = self.run_source(source)
        self.assertIs(result["valeurs_egales"], True)
        self.assertIs(result["identite_meme"], True)
        self.assertIs(result["identite_differente"], False)

    def test_identity_operator_rejects_non_objects(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "attend deux objets"):
            self.run_source("egal = <$1> === <$1>")

    def test_unknown_custom_type_is_rejected(self):
        source = """type Utilisateur {
    adresse: Adresse
}"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Type inconnu"):
            self.run_source(source)

    def test_object_mutation_requires_object_value(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "n'est pas un objet"):
            self.run_source("""valeur = <$1>
valeur {
    nom = <@test>
}""")

    def test_check_catches_runtime_error(self):
        source = """check {
    resultat = <$10> / <$0>
} error {
    message = error_message
}"""
        result = self.run_source(source)
        self.assertIn("Division par zéro", result["message"])
        self.assertNotIn("error_message", result)

    def test_check_skips_error_block_when_successful(self):
        source = """check {
    resultat = <$10> / <$2>
} error {
    erreur = <@non>
}"""
        result = self.run_source(source)
        self.assertEqual(result["resultat"], 5)
        self.assertNotIn("erreur", result)

    def test_check_catches_function_runtime_error(self):
        source = """fn diviser(a: $, b: $) returns $ {
    result a / b
}
check {
    resultat = diviser(<$8>, <$0>)
} error {
    message = error_message
}"""
        result = self.run_source(source)
        self.assertIn("Division par zéro", result["message"])

    def test_check_restores_previous_error_message(self):
        source = """error_message = <@ancienne>
check {
    resultat = <$1> / <$0>
} error {
    copie = error_message
}"""
        result = self.run_source(source)
        self.assertEqual(result["copie"], "Division par zéro.")
        self.assertEqual(result["error_message"], "ancienne")

    def test_error_block_errors_are_not_silently_swallowed(self):
        source = """check {
    resultat = <$1> / <$0>
} error {
    inconnu = variable_absente
}"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Variable inconnue"):
            self.run_source(source)

    def test_function_overloads_by_parameter_type(self):
        source = """fn convertir(valeur: $) returns @ {
    result <@nombre>
}
fn convertir(valeur: @) returns @ {
    result valeur
}
a = convertir(<$5>)
b = convertir(<@texte>)"""
        result = self.run_source(source)
        self.assertEqual(result["a"], "nombre")
        self.assertEqual(result["b"], "texte")

    def test_function_default_parameter(self):
        source = """fn multiplier(a: $, b: $ = <$2>) returns $ {
    result a * b
}
a = multiplier(<$3>)
b = multiplier(<$3>, <$4>)"""
        result = self.run_source(source)
        self.assertEqual(result["a"], 6)
        self.assertEqual(result["b"], 12)

    def test_named_arguments_can_be_reordered(self):
        source = """fn soustraire(a: $, b: $) returns $ {
    result a - b
}
resultat = soustraire(b = <$2>, a = <$9>)"""
        result = self.run_source(source)
        self.assertEqual(result["resultat"], 7)

    def test_named_arguments_can_skip_default_parameter(self):
        source = """fn additionner(a: $, b: $ = <$2>, c: $ = <$3>) returns $ {
    result a + b + c
}
resultat = additionner(a = <$1>, c = <$10>)"""
        result = self.run_source(source)
        self.assertEqual(result["resultat"], 13)

    def test_default_parameter_can_reference_previous_parameter(self):
        source = """fn doubler(a: $, b: $ = a) returns $ {
    result a + b
}
resultat = doubler(<$6>)"""
        result = self.run_source(source)
        self.assertEqual(result["resultat"], 12)

    def test_duplicate_function_signature_is_rejected(self):
        source = """fn convertir(valeur: $) returns $ {
    result valeur
}
fn convertir(autre: $) returns $ {
    result autre
}"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "surcharge.*existe déjà"):
            self.run_source(source)

    def test_named_argument_unknown_name_is_rejected(self):
        source = """fn convertir(valeur: $) returns $ {
    result valeur
}
sortie = convertir(inconnu = <$1>)"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Arguments invalides"):
            self.run_source(source)

    def test_named_argument_duplicate_is_rejected(self):
        source = """fn additionner(a: $, b: $) returns $ {
    result a + b
}
sortie = additionner(a = <$1>, a = <$2>)"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Arguments invalides"):
            self.run_source(source)

    def test_missing_required_argument_is_rejected(self):
        source = """fn additionner(a: $, b: $) returns $ {
    result a + b
}
sortie = additionner(<$1>)"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "attend 2 argument"):
            self.run_source(source)

    def test_positional_argument_after_named_is_rejected(self):
        source = """fn additionner(a: $, b: $) returns $ {
    result a + b
}
sortie = additionner(a = <$1>, <$2>)"""
        with self.assertRaisesRegex(ParserError, "arguments positionnels"):
            self.run_source(source)

    def test_overload_selects_by_custom_object_type(self):
        source = """type Utilisateur {
    nom: @
}
type Produit {
    nom: @
}
fn nommer(valeur: Utilisateur) returns @ {
    result <@utilisateur>
}
fn nommer(valeur: Produit) returns @ {
    result <@produit>
}
utilisateur = Utilisateur {
    nom = <@Isaie>
}
produit = Produit {
    nom = <@NOVA>
}
a = nommer(utilisateur)
b = nommer(produit)"""
        result = self.run_source(source)
        self.assertEqual(result["a"], "utilisateur")
        self.assertEqual(result["b"], "produit")

    def test_boolean_literals(self):
        result = self.run_source("actif = true\narchive = false")
        self.assertIs(result["actif"], True)
        self.assertIs(result["archive"], False)

    def test_boolean_operators(self):
        result = self.run_source("a = true and not false\nb = false or true")
        self.assertIs(result["a"], True)
        self.assertIs(result["b"], True)

    def test_boolean_operator_rejects_numbers(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "booléens"):
            self.run_source("resultat = true and <$1>")

    def test_if_executes_true_branch(self):
        source = """if true {
    choix = <@oui>
} else {
    choix = <@non>
}"""
        result = self.run_source(source)
        self.assertEqual(result["choix"], "oui")

    def test_else_executes_false_branch(self):
        source = """if false {
    choix = <@oui>
} else {
    choix = <@non>
}"""
        result = self.run_source(source)
        self.assertEqual(result["choix"], "non")

    def test_if_condition_must_be_boolean(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "doit être booléenne"):
            self.run_source("""if <$1> {
    valeur = <$2>
}""")

    def test_nested_if(self):
        source = """if true {
    if false {
        valeur = <$1>
    } else {
        valeur = <$2>
    }
}"""
        result = self.run_source(source)
        self.assertEqual(result["valeur"], 2)

    def test_times_repeats_block(self):
        source = """compteur = <$0>
times <$3> {
    compteur = compteur + <$1>
}"""
        result = self.run_source(source)
        self.assertEqual(result["compteur"], 3)

    def test_times_requires_non_negative_integer(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "entier positif"):
            self.run_source("""times <$1.5> {
    valeur = <$1>
}""")

    def test_while_repeats_until_false(self):
        source = """compteur = <$0>
continuer = true
while continuer {
    compteur = compteur + <$1>
    continuer = false
}"""
        result = self.run_source(source)
        self.assertEqual(result["compteur"], 1)
        self.assertIs(result["continuer"], False)

    def test_while_condition_must_be_boolean(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "while.*booléenne"):
            self.run_source("""while <$1> {
    valeur = <$1>
}""")

    def test_text_and_number_assignments(self):
        result = self.run_source("nom = <@NOVA>\nage = <$14>")
        self.assertEqual(result["nom"], "NOVA")
        self.assertEqual(result["age"], 14)

    def test_variable_type_cannot_change(self):
        with self.assertRaises(RuntimeErrorNOVA):
            self.run_source("score = <$10>\nscore = <@dix>")

    def test_empty_source(self):
        self.assertEqual(self.run_source(""), {})

    def test_arithmetic_and_precedence(self):
        result = self.run_source("total = <$2> + <$3> * <$4>")
        self.assertEqual(result["total"], 14)

    def test_parentheses_override_precedence(self):
        result = self.run_source("total = (<$2> + <$3>) * <$4>")
        self.assertEqual(result["total"], 20)

    def test_unary_minus(self):
        result = self.run_source("temperature = -<$5>")
        self.assertEqual(result["temperature"], -5)

    def test_single_line_comment(self):
        result = self.run_source("# commentaire #\nvaleur = <$7>")
        self.assertEqual(result["valeur"], 7)

    def test_comment_marker_inside_text_literal(self):
        result = self.run_source("message = <@hello # NOVA #>")
        self.assertEqual(result["message"], "hello # NOVA #")

    def test_multiline_comment(self):
        result = self.run_source("#! début\ncommentaire\nfin !#\nvaleur = <$8>")
        self.assertEqual(result["valeur"], 8)

    def test_unclosed_multiline_comment(self):
        with self.assertRaisesRegex(LexerError, "non terminé"):
            Lexer("#! commentaire ouvert").tokenize()

    def test_variable_reference(self):
        result = self.run_source("prix = <$12>\ntotal = prix * <$3>")
        self.assertEqual(result["total"], 36)

    def test_unknown_variable(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Variable inconnue"):
            self.run_source("total = inconnu + <$1>")

    def test_division_by_zero(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Division par zéro"):
            self.run_source("resultat = <$10> / <$0>")


    def test_object_method_receives_implicit_self(self):
        source = """type Utilisateur {
    nom: @
}
fn Utilisateur.saluer() returns @ {
    result get(self, <@nom>)
}
utilisateur = Utilisateur {
    nom = <@Isaie>
}
salutation = utilisateur.saluer()"""
        result = self.run_source(source)
        self.assertEqual(result["salutation"], "Isaie")

    def test_object_methods_can_be_overloaded(self):
        source = """type Calculatrice {
    valeur: $
}
fn Calculatrice.ajouter(nombre: $) returns $ {
    result get(self, <@valeur>) + nombre
}
fn Calculatrice.ajouter(texte: @) returns @ {
    result texte
}
calculatrice = Calculatrice {
    valeur = <$5>
}
nombre = calculatrice.ajouter(<$3>)
texte = calculatrice.ajouter(<@NOVA>)"""
        result = self.run_source(source)
        self.assertEqual(result["nombre"], 8)
        self.assertEqual(result["texte"], "NOVA")

    def test_method_requires_matching_receiver_type(self):
        source = """type Utilisateur {
    nom: @
}
type Produit {
    nom: @
}
fn Utilisateur.saluer() returns @ {
    result get(self, <@nom>)
}
produit = Produit {
    nom = <@NOVA>
}
sortie = produit.saluer()"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Méthode inconnue"):
            self.run_source(source)

    def test_method_cannot_declare_self_parameter(self):
        source = """type Utilisateur {
    nom: @
}
fn Utilisateur.saluer(self: Utilisateur) returns @ {
    result get(self, <@nom>)
}"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "reçoit déjà son objet"):
            self.run_source(source)

    def test_single_inheritance_includes_parent_properties(self):
        source = """type Personne {
    nom: @
}
type Administrateur extends Personne {
    niveau: $
}
admin = Administrateur {
    nom = <@Isaie>
    niveau = <$3>
}
nom = get(admin, <@nom>)
admin {
    nom = <@Nova>
}
nouveau_nom = get(admin, <@nom>)"""
        result = self.run_source(source)
        self.assertEqual(result["nom"], "Isaie")
        self.assertEqual(result["nouveau_nom"], "Nova")

    def test_subtype_is_accepted_where_parent_type_is_expected(self):
        source = """type Animal {
    nom: @
}
type Chien extends Animal {
    race: @
}
fn identifier(animal: Animal) returns @ {
    result get(animal, <@nom>)
}
chien = Chien {
    nom = <@Rex>
    race = <@Berger>
}
nom = identifier(chien)"""
        result = self.run_source(source)
        self.assertEqual(result["nom"], "Rex")

    def test_child_inherits_parent_methods(self):
        source = """type Animal {
    nom: @
}
type Chien extends Animal {
    race: @
}
fn Animal.present() returns @ {
    result get(self, <@nom>)
}
chien = Chien {
    nom = <@Rex>
    race = <@Berger>
}
nom = chien.present()"""
        result = self.run_source(source)
        self.assertEqual(result["nom"], "Rex")

    def test_inheritance_cycle_is_rejected(self):
        source = """type Premier extends Second {
}
type Second extends Premier {
}"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Cycle d'héritage"):
            self.run_source(source)

    def test_inherited_property_cannot_be_redeclared(self):
        source = """type Parent {
    nom: @
}
type Enfant extends Parent {
    nom: @
}"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "existe déjà dans les types parents"):
            self.run_source(source)

    def test_unknown_parent_type_is_rejected(self):
        source = """type Enfant extends Inconnu {
}"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Type parent inconnu"):
            self.run_source(source)

    def test_multiple_inheritance_combines_parent_properties(self):
        source = """type Identifiable {
    id: $
}
type Nommable {
    nom: @
}
type Utilisateur extends Identifiable, Nommable {
    actif: @
}
utilisateur = Utilisateur {
    id = <$42>
    nom = <@Isaie>
    actif = <@oui>
}
id = get(utilisateur, <@id>)
nom = get(utilisateur, <@nom>)"""
        result = self.run_source(source)
        self.assertEqual(result["id"], 42)
        self.assertEqual(result["nom"], "Isaie")

    def test_multiple_inheritance_deduplicates_same_typed_property(self):
        source = """type A {
    identifiant: $
}
type B {
    identifiant: $
}
type C extends A, B {
}
objet = C {
    identifiant = <$7>
}
valeur = get(objet, <@identifiant>)"""
        result = self.run_source(source)
        self.assertEqual(result["valeur"], 7)

    def test_multiple_inheritance_rejects_property_type_conflict(self):
        source = """type A {
    valeur: $
}
type B {
    valeur: @
}
type C extends A, B {
}"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Conflit d'héritage"):
            self.run_source(source)

    def test_multiple_inheritance_method_resolution_is_left_to_right(self):
        source = """type A {
    valeur: @
}
type B {
    valeur: @
}
type Gauche extends A {
}
type Droite extends B {
}
type C extends Gauche, Droite {
}
fn A.lire() returns @ {
    result <@A>
}
fn B.lire() returns @ {
    result <@B>
}
objet = C {
    valeur = <@x>
}
resultat = objet.lire()"""
        result = self.run_source(source)
        self.assertEqual(result["resultat"], "A")

    def test_child_method_overrides_parent_method(self):
        source = """type Parent {
    nom: @
}
type Enfant extends Parent {
}
fn Parent.lire() returns @ {
    result <@parent>
}
fn Enfant.lire() returns @ {
    result <@enfant>
}
objet = Enfant {
    nom = <@x>
}
resultat = objet.lire()"""
        result = self.run_source(source)
        self.assertEqual(result["resultat"], "enfant")

    def test_inheritance_example_runs(self):
        example_path = (
            Path(__file__).resolve().parents[1] / "examples" / "inheritance.nova"
        )
        source = example_path.read_text(encoding="utf-8")
        result = self.run_source(source)
        self.assertEqual(result["identifiant"], 42)
        self.assertEqual(result["role"], "administrateur")


    def test_object_mutation_is_atomic_when_a_property_type_fails(self):
        source = """type Profil {
    nom: @
    age: $
}
profil = Profil {
    nom = <@ancien>
    age = <$14>
}
check {
    profil {
        nom = <@nouveau>
        age = <@incorrect>
    }
} error {
}
nom = get(profil, <@nom>)
age = get(profil, <@age>)"""
        result = self.run_source(source)
        self.assertEqual(result["nom"], "ancien")
        self.assertEqual(result["age"], 14)


    def test_overload_prefers_most_specific_inherited_type(self):
        source = """type Animal {
}
type Chien extends Animal {
}
fn nommer(animal: Animal) returns @ {
    result <@animal>
}
fn nommer(chien: Chien) returns @ {
    result <@chien>
}
chien = Chien {
}
resultat = nommer(chien)"""
        result = self.run_source(source)
        self.assertEqual(result["resultat"], "chien")

    def test_overloads_for_incomparable_parent_types_remain_ambiguous(self):
        source = """type A {
}
type B {
}
type C extends A, B {
}
fn nommer(a: A) returns @ {
    result <@A>
}
fn nommer(b: B) returns @ {
    result <@B>
}
objet = C {
}
resultat = nommer(objet)"""
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Appel ambigu"):
            self.run_source(source)


    def test_text_concatenation(self):
        result = self.run_source("message = <@Nova> + <@OS>")
        self.assertEqual(result["message"], "NovaOS")

    def test_text_concatenation_rejects_mixed_types(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "deux textes"):
            self.run_source("message = <@Nova> + <$1>")


    def test_binary_buffer_read_write_append_and_size(self):
        source = """buffer = list { <$1>, <$2>, <$3>, <$4> }
initial = buffer_size(buffer)
zone = buffer_read(buffer, <$1>, <$2>)
ecrits = buffer_write(buffer, <$1>, list { <$9>, <$8> })
buffer_append(buffer, list { <$5>, <$6> })
final = buffer_size(buffer)
octet = buffer{2}"""
        result = self.run_source(source)
        self.assertEqual(result["initial"], 4)
        self.assertEqual(result["zone"], [2, 3])
        self.assertEqual(result["ecrits"], 2)
        self.assertEqual(result["buffer"], [1, 9, 8, 4, 5, 6])
        self.assertEqual(result["final"], 6)
        self.assertEqual(result["octet"], 8)

    def test_binary_buffer_rejects_out_of_bounds_read_and_write(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Lecture du tampon hors limites"):
            self.run_source("buffer = list { <$1>, <$2> }\nzone = buffer_read(buffer, <$1>, <$2>)")
        with self.assertRaisesRegex(RuntimeErrorNOVA, "Écriture du tampon hors limites"):
            self.run_source("buffer = list { <$1>, <$2> }\nbuffer_write(buffer, <$1>, list { <$3>, <$4> })")

    def test_binary_buffer_rejects_invalid_bytes(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "octet compris entre 0 et 255"):
            self.run_source("buffer = list { <$1> }\nbuffer_append(buffer, list { <$256> })")
        with self.assertRaisesRegex(RuntimeErrorNOVA, "tampon contient"):
            self.run_source("buffer = list { <$300> }\nsize = buffer_size(buffer)")

    def test_binary_buffer_rejects_invalid_offsets_and_lengths(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "offset du tampon"):
            self.run_source("buffer = list { <$1> }\nzone = buffer_read(buffer, <$-1>, <$1>)")
        with self.assertRaisesRegex(RuntimeErrorNOVA, "longueur à lire"):
            self.run_source("buffer = list { <$1> }\nzone = buffer_read(buffer, <$0>, <$-1>)")


    def test_native_memory_region_allocate_read_write_and_free(self):
        source = """region = native_region(<$8>, <@read_write>)
size = native_region_size(region)
written = native_region_write(region, <$2>, list { <$65>, <$66>, <$67> })
data = native_region_read(region, <$2>, <$3>)
released = native_region_free(region)"""
        result = self.run_source(source)
        self.assertEqual(result["size"], 8)
        self.assertEqual(result["written"], 3)
        self.assertEqual(result["data"], [65, 66, 67])
        self.assertTrue(result["released"])

    def test_native_memory_region_enforces_permissions_and_bounds(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "permission de lecture"):
            self.run_source("region = native_region(<$4>, <@write_only>)\ndata = native_region_read(region, <$0>, <$1>)")
        with self.assertRaisesRegex(RuntimeErrorNOVA, "permission d'écriture"):
            self.run_source("region = native_region(<$4>, <@read_only>)\nnative_region_write(region, <$0>, list { <$1> })")
        with self.assertRaisesRegex(RuntimeErrorNOVA, "hors limites"):
            self.run_source("region = native_region(<$4>, <@read_write>)\nnative_region_write(region, <$3>, list { <$1>, <$2> })")

    def test_native_memory_region_rejects_use_after_free_and_invalid_size(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "déjà été libérée"):
            self.run_source("region = native_region(<$4>, <@read_write>)\nnative_region_free(region)\nnative_region_size(region)")
        with self.assertRaisesRegex(RuntimeErrorNOVA, "strictement positif"):
            self.run_source("region = native_region(<$0>, <@read_write>)")

    def test_binary_buffer_integer_read_write_endianness(self):
        source = """fn value_u32() returns u32 {
result <$305419896>
}
buffer = list { <$0>, <$0>, <$0>, <$0>, <$0>, <$0> }
written = buffer_write_int(buffer, <$1>, value_u32(), <@little>)
little = buffer_read_int(buffer, <$1>, <@u32>, <@little>)
buffer_write_int(buffer, <$1>, value_u32(), <@big>)
big = buffer_read_int(buffer, <$1>, <@u32>, <@big>)
octets = buffer_read(buffer, <$1>, <$4>)"""
        result = self.run_source(source)
        self.assertEqual(result["written"], 4)
        self.assertEqual(result["little"], 305419896)
        self.assertEqual(result["big"], 305419896)
        self.assertEqual(result["octets"], [18, 52, 86, 120])

    def test_binary_buffer_integer_signed_round_trip(self):
        source = """fn value_i16() returns i16 {
result <$-123>
}
buffer = list { <$0>, <$0> }
buffer_write_int(buffer, <$0>, value_i16(), <@little>)
decoded = buffer_read_int(buffer, <$0>, <@i16>, <@little>)"""
        result = self.run_source(source)
        self.assertEqual(result["decoded"], -123)

    def test_binary_buffer_integer_rejects_bad_type_endian_and_bounds(self):
        with self.assertRaisesRegex(RuntimeErrorNOVA, "ordre des octets"):
            self.run_source("buffer = list { <$0> }\nbuffer_read_int(buffer, <$0>, <@u8>, <@middle>)")
        with self.assertRaisesRegex(RuntimeErrorNOVA, "hors limites"):
            self.run_source("buffer = list { <$0> }\nbuffer_read_int(buffer, <$0>, <@u16>, <@little>)")


if __name__ == "__main__":
    unittest.main()
