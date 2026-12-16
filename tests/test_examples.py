"""Smoke tests ensuring the published NOVA examples remain executable."""
import unittest
from pathlib import Path

from nova.modules import load_program
from nova.runtime import Runtime


ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
ENTRYPOINTS = [
    *sorted(EXAMPLES.glob("*.nova")),
    EXAMPLES / "modules" / "main.nova",
]


class ExampleSmokeTests(unittest.TestCase):
    def test_all_documented_entrypoints_execute(self):
        for entrypoint in ENTRYPOINTS:
            with self.subTest(example=entrypoint.relative_to(ROOT)):
                statements = load_program(entrypoint)
                Runtime().execute(statements)


if __name__ == "__main__":
    unittest.main()
