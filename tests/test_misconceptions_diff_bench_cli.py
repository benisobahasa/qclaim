import io
import contextlib
import json
import tempfile
import unittest
from pathlib import Path

from helpers import ROOT

from qclaim import claim_diff, load_claims
from qclaim.bench import run_bench
from qclaim.cli import main
from qclaim.misconceptions import entanglement_vs_classical_correlation, superposition_vs_mixture

SEED = ROOT / "benchmark" / "seed_claims.json"
EX = ROOT / "examples"


class MisconceptionTests(unittest.TestCase):
    def test_superposition_is_not_a_mixture(self):
        r = superposition_vs_mixture()
        self.assertAlmostEqual(r["pure_plus_P0_computational"], 0.5)
        self.assertAlmostEqual(r["mixed_P0_computational"], 0.5)
        self.assertAlmostEqual(r["pure_plus_P0_after_H"], 1.0)
        self.assertAlmostEqual(r["mixed_P0_after_H"], 0.5)

    def test_entanglement_is_not_classical_correlation(self):
        r = entanglement_vs_classical_correlation()
        self.assertAlmostEqual(r["bell_phi_plus_chsh_max"], 2 * 2 ** 0.5)
        self.assertEqual(r["classical_bound"], 2.0)
        self.assertAlmostEqual(r["product_plus_zero_chsh_max"], 2.0)


class DiffTests(unittest.TestCase):
    def test_bad_simplification_is_caught(self):
        rep = claim_diff(load_claims(EX / "original_passage.json"),
                         load_claims(EX / "bad_simplification.json"))
        self.assertFalse(rep["ok"])
        self.assertEqual(rep["dropped"], ["o3"])
        self.assertTrue(any("t2" in e and "REFUTED" in e for e in rep["errors"]))

    def test_good_simplification_passes(self):
        rep = claim_diff(load_claims(EX / "original_passage.json"),
                         load_claims(EX / "good_simplification.json"))
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["dropped"], [])
        self.assertEqual(rep["added"], [])

    def test_added_unsupported_claim_is_an_error(self):
        orig = load_claims(EX / "original_passage.json")
        extra = load_claims(EX / "good_simplification.json")
        from qclaim import Claim
        extra.append(Claim.from_dict({"id": "t9", "type": "entanglement_status",
                                      "data": {"state": "|00>", "entangled": True}}))
        rep = claim_diff(orig, extra)
        self.assertFalse(rep["ok"])
        self.assertEqual(rep["added"], ["t9"])


class BenchTests(unittest.TestCase):
    def test_seed_claims_all_verified_and_mutants_detected(self):
        rep = run_bench(SEED)
        self.assertEqual(rep["false_refutations"], [])
        self.assertEqual(rep["unexpected_verdicts"], [])
        self.assertEqual(rep["totals"]["verified"], rep["totals"]["claims"])
        # Known equivalent mutants: the mutated claim is still true. Pinned so that a
        # change in this list is noticed and reviewed rather than ignored.
        survivors = sorted(s["id"] for s in rep["surviving_mutants"])
        self.assertEqual(survivors, ["c3-x0~sign_flip_output", "c4-half~flip_outcome",
                                     "c7-xy-yx-strict~gate_swap"])
        self.assertGreaterEqual(rep["totals"]["detected"], 45)


class CliTests(unittest.TestCase):
    def _run(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_check_seed_ok(self):
        code, out, _ = self._run(["check", str(SEED)])
        self.assertEqual(code, 0)
        self.assertIn("VERIFIED=28", out)

    def test_check_fails_on_refuted(self):
        bad = {"claims": [{"id": "x", "type": "born_probability",
                           "data": {"state": "|+>", "outcome": "0", "probability": "1/sqrt(2)"}}]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text(json.dumps(bad))
            code, out, _ = self._run(["check", str(path)])
        self.assertEqual(code, 1)
        self.assertIn("REFUTED", out)

    def test_diff_exit_codes(self):
        code, _, _ = self._run(["diff", str(EX / "original_passage.json"), str(EX / "bad_simplification.json")])
        self.assertEqual(code, 1)
        code, _, _ = self._run(["diff", str(EX / "original_passage.json"), str(EX / "good_simplification.json")])
        self.assertEqual(code, 0)

    def test_missing_file(self):
        code, _, err = self._run(["check", "does-not-exist.json"])
        self.assertEqual(code, 2)
        self.assertIn("error", err)

    def test_demo(self):
        code, out, _ = self._run(["demo"])
        self.assertEqual(code, 0)
        self.assertIn("pure_plus_P0_after_H", out)


if __name__ == "__main__":
    unittest.main()
