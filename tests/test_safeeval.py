import math
import unittest

from qclaim.claims import ClaimError
from qclaim.safeeval import parse_complex


class SafeEvalTests(unittest.TestCase):
    def test_numbers_and_expressions(self):
        self.assertAlmostEqual(parse_complex("1/sqrt(2)").real, 1 / math.sqrt(2))
        self.assertAlmostEqual(parse_complex("i/sqrt(2)").imag, 1 / math.sqrt(2))
        self.assertEqual(parse_complex("-1"), -1)
        self.assertEqual(parse_complex([0.5, -0.5]), 0.5 - 0.5j)
        self.assertAlmostEqual(abs(parse_complex("exp(i*pi)") + 1), 0)

    def test_rejects_unsafe_input(self):
        for bad in ["__import__('os').system('echo hi')", "().__class__", "open('x')",
                    "a + 1", "2**1000", "sqrt(2, 3)", "", "x" * 500, "1/0", "lambda: 1"]:
            with self.subTest(bad=bad):
                with self.assertRaises(ClaimError):
                    parse_complex(bad)

    def test_rejects_booleans(self):
        with self.assertRaises(ClaimError):
            parse_complex(True)


if __name__ == "__main__":
    unittest.main()
