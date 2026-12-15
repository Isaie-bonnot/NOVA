import unittest

from nova.errors import NovaRuntimeError
from nova.runner import run_source


class InterpreterTests(unittest.TestCase):
    def test_assigns_and_prints_values(self):
        output = []
        run_source("message = <@Salut>\nprint(message)", output.append)
        self.assertEqual(output, ["Salut"])

    def test_respects_arithmetic_precedence(self):
        output = []
        run_source("answer = <$2> + <$3> * <$4>\nprint(answer)", output.append)
        self.assertEqual(output, [14])

    def test_keeps_variable_type_fixed(self):
        with self.assertRaisesRegex(NovaRuntimeError, "type de la variable"):
            run_source("value = <$2>\nvalue = <@deux>")


if __name__ == "__main__":
    unittest.main()
