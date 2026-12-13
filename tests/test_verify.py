import unittest

from helpers import Verdict, v

PLUS = {"0": "1/sqrt(2)", "1": "1/sqrt(2)"}


class VerifierTests(unittest.TestCase):
    # C1
    def test_normalization(self):
        self.assertEqual(v("state_normalization", {"state": PLUS}).verdict, Verdict.VERIFIED)
        r = v("state_normalization", {"state": {"0": "1", "1": "1"}, "normalized": True})
        self.assertEqual(r.verdict, Verdict.REFUTED)
        self.assertAlmostEqual(r.details["norm_squared"], 2.0)

    # C2
    def test_gate_matrix(self):
        h = [["1/sqrt(2)", "1/sqrt(2)"], ["1/sqrt(2)", "-1/sqrt(2)"]]
        self.assertEqual(v("gate_matrix", {"gate": "H", "matrix": h}).verdict, Verdict.VERIFIED)
        not_unitary = [["1", "1"], ["1", "-1"]]
        r = v("gate_matrix", {"gate": "H", "matrix": not_unitary})
        self.assertEqual(r.verdict, Verdict.REFUTED)
        self.assertIn("not unitary", r.message)
        self.assertEqual(v("gate_matrix", {"gate": "X", "matrix": [[0, -1], [1, 0]]}).verdict,
                         Verdict.REFUTED)

    def test_gate_matrix_global_phase_policy(self):
        neg_x = [[0, -1], [-1, 0]]
        self.assertEqual(v("gate_matrix", {"gate": "X", "matrix": neg_x}).verdict, Verdict.VERIFIED)
        strict = v("gate_matrix", {"gate": "X", "matrix": neg_x}, {"global_phase": "strict"})
        self.assertEqual(strict.verdict, Verdict.REFUTED)

    # C3
    def test_gate_action(self):
        circ = {"qubits": 1, "gates": [["h", 0]]}
        self.assertEqual(v("gate_action", {"circuit": circ, "input": "|0>", "output": "|+>"}).verdict,
                         Verdict.VERIFIED)
        r = v("gate_action", {"circuit": circ, "input": "|0>", "output": "|->"})
        self.assertEqual(r.verdict, Verdict.REFUTED)  # relative-phase error
        r = v("gate_action", {"circuit": circ, "input": "|0>", "output": "|0>"})
        self.assertEqual(r.verdict, Verdict.REFUTED)

    def test_gate_action_global_phase(self):
        circ = {"qubits": 1, "gates": [["x", 0]]}
        data = {"circuit": circ, "input": "|0>", "output": {"1": "-1"}}
        self.assertEqual(v("gate_action", data).verdict, Verdict.VERIFIED)
        self.assertEqual(v("gate_action", data, {"global_phase": "strict"}).verdict, Verdict.REFUTED)

    def test_gate_action_unnormalized_output(self):
        circ = {"qubits": 1, "gates": [["h", 0]]}
        r = v("gate_action", {"circuit": circ, "input": "|0>", "output": {"0": "1", "1": "1"}})
        self.assertEqual(r.verdict, Verdict.REFUTED)

    # C4
    def test_born_probability(self):
        ok = v("born_probability", {"state": PLUS, "outcome": "0", "probability": "1/2"})
        self.assertEqual(ok.verdict, Verdict.VERIFIED)

    def test_amplitude_mistaken_for_probability(self):
        r = v("born_probability", {"state": PLUS, "outcome": "0", "probability": "1/sqrt(2)"})
        self.assertEqual(r.verdict, Verdict.REFUTED)
        self.assertIn("confusion", r.message)

    def test_rounded_amplitude_is_still_named_as_confusion(self):
        for rounded in ["0.707", "0.7071", "0.71"]:
            with self.subTest(rounded=rounded):
                r = v("born_probability", {"state": PLUS, "outcome": "0", "probability": rounded})
                self.assertEqual(r.verdict, Verdict.REFUTED)
                self.assertIn("confusion", r.message)

    def test_unrelated_wrong_probability_has_no_confusion_hint(self):
        r = v("born_probability", {"state": PLUS, "outcome": "0", "probability": "0.9"})
        self.assertEqual(r.verdict, Verdict.REFUTED)
        self.assertNotIn("confusion", r.message)

    def test_invalid_probability_values(self):
        for bad in ["-1/sqrt(2)", "i/2", "1.5"]:
            with self.subTest(bad=bad):
                r = v("born_probability", {"state": PLUS, "outcome": "0", "probability": bad})
                self.assertEqual(r.verdict, Verdict.REFUTED)

    def test_unnormalized_state_is_ambiguous_not_verified(self):
        r = v("born_probability", {"state": {"0": "1", "1": "1"}, "outcome": "0", "probability": "1/2"})
        self.assertEqual(r.verdict, Verdict.AMBIGUOUS)

    def test_non_computational_basis_not_checkable(self):
        r = v("born_probability", {"state": PLUS, "outcome": "0", "probability": "1", "basis": "x"})
        self.assertEqual(r.verdict, Verdict.NOT_CHECKABLE)

    # C5
    def test_distribution_and_conventions(self):
        circ = {"qubits": 2, "gates": [["x", 0]]}
        # asymmetric circuit + no stated convention -> convention dependent
        r = v("circuit_output_distribution", {"circuit": circ, "probabilities": {"10": "1"}})
        self.assertEqual(r.verdict, Verdict.CONVENTION_DEPENDENT)
        self.assertTrue(r.details["holds_msb_first"])
        self.assertFalse(r.details["holds_lsb_first"])
        ok = v("circuit_output_distribution", {"circuit": circ, "probabilities": {"01": "1"}},
               {"qubit_order": "lsb_first"})
        self.assertEqual(ok.verdict, Verdict.VERIFIED)
        wrong = v("circuit_output_distribution", {"circuit": circ, "probabilities": {"01": "1"}},
                  {"qubit_order": "msb_first"})
        self.assertEqual(wrong.verdict, Verdict.REFUTED)
        self.assertIn("would hold under lsb_first", wrong.message)

    def test_bell_distribution_is_convention_independent(self):
        circ = {"qubits": 2, "gates": [["h", 0], ["cx", 0, 1]]}
        r = v("circuit_output_distribution", {"circuit": circ, "probabilities": {"00": "1/2", "11": "1/2"}})
        self.assertEqual(r.verdict, Verdict.VERIFIED)
        bad = v("circuit_output_distribution", {"circuit": circ, "probabilities": {"00": "1/2", "01": "1/2"}})
        self.assertEqual(bad.verdict, Verdict.REFUTED)

    def test_unlisted_outcome_and_partial(self):
        circ = {"qubits": 2, "gates": [["h", 0], ["cx", 0, 1]]}
        r = v("circuit_output_distribution", {"circuit": circ, "probabilities": {"00": "1/2"}})
        self.assertEqual(r.verdict, Verdict.REFUTED)
        r = v("circuit_output_distribution", {"circuit": circ, "probabilities": {"00": "1/2"}, "partial": True})
        self.assertEqual(r.verdict, Verdict.VERIFIED)

    # C6
    def test_entanglement(self):
        self.assertEqual(v("entanglement_status", {"state": "|phi+>", "entangled": True}).verdict,
                         Verdict.VERIFIED)
        self.assertEqual(v("entanglement_status", {"state": "|phi+>", "entangled": False}).verdict,
                         Verdict.REFUTED)
        prod = {"00": "1/sqrt(2)", "10": "1/sqrt(2)"}
        self.assertEqual(v("entanglement_status", {"state": prod, "entangled": True}).verdict,
                         Verdict.REFUTED)

    def test_entanglement_scope(self):
        r = v("entanglement_status", {"state": {"000": 1}, "entangled": False})
        self.assertEqual(r.verdict, Verdict.NOT_CHECKABLE)

    # C7
    def test_circuit_identity(self):
        data = {"lhs": {"qubits": 1, "gates": [["h", 0], ["x", 0], ["h", 0]]},
                "rhs": {"qubits": 1, "gates": [["z", 0]]}}
        self.assertEqual(v("circuit_identity", data).verdict, Verdict.VERIFIED)
        wrong = {"lhs": data["lhs"], "rhs": {"qubits": 1, "gates": [["x", 0]]}}
        self.assertEqual(v("circuit_identity", wrong).verdict, Verdict.REFUTED)

    def test_circuit_identity_phase_policy(self):
        data = {"lhs": {"qubits": 1, "gates": [["y", 0], ["x", 0]]},
                "rhs": {"qubits": 1, "gates": [["x", 0], ["y", 0]]}, "equal": True}
        self.assertEqual(v("circuit_identity", data, {"global_phase": "ignore"}).verdict,
                         Verdict.VERIFIED)
        self.assertEqual(v("circuit_identity", data, {"global_phase": "strict"}).verdict,
                         Verdict.REFUTED)

    # C8
    def test_global_phase_equivalence(self):
        neg = {"0": "-1/sqrt(2)", "1": "-1/sqrt(2)"}
        self.assertEqual(v("global_phase_equivalence", {"state_a": PLUS, "state_b": neg}).verdict,
                         Verdict.VERIFIED)
        r = v("global_phase_equivalence", {"state_a": "|+>", "state_b": "|->"})
        self.assertEqual(r.verdict, Verdict.REFUTED)  # relative phase matters

    # EXT
    def test_chsh(self):
        self.assertEqual(v("chsh_violation", {"state": "|phi+>", "violates": True}).verdict,
                         Verdict.VERIFIED)
        self.assertEqual(v("chsh_violation", {"state": "|phi+>", "violates": False}).verdict,
                         Verdict.REFUTED)

    # robustness
    def test_malformed_and_unknown(self):
        self.assertEqual(v("not_a_class", {}).verdict, Verdict.NOT_CHECKABLE)
        self.assertEqual(v("state_normalization", {}).verdict, Verdict.AMBIGUOUS)
        r = v("state_normalization", {"state": {"0": "__import__('os')", "1": "0"}})
        self.assertEqual(r.verdict, Verdict.AMBIGUOUS)
        r = v("gate_action", {"circuit": {"qubits": 1, "gates": [["foo", 0]]}, "input": "|0>", "output": "|0>"})
        self.assertEqual(r.verdict, Verdict.AMBIGUOUS)
        r = v("state_normalization", {"state": PLUS}, {"qubit_order": "sideways"})
        self.assertEqual(r.verdict, Verdict.AMBIGUOUS)


if __name__ == "__main__":
    unittest.main()
