import unittest

import numpy as np

from qclaim.quantum import (ALL_GATES, apply_circuit, chsh_max, circuit_unitary,
                            classical_chsh_bound, parse_circuit, parse_state,
                            probabilities, schmidt_coefficients)
from qclaim.claims import ClaimError


class SimulatorTests(unittest.TestCase):
    def test_all_gates_unitary(self):
        for name, u in ALL_GATES.items():
            with self.subTest(gate=name):
                self.assertTrue(np.allclose(u.conj().T @ u, np.eye(len(u))))

    def test_qubit_order_conventions(self):
        n, gates = parse_circuit({"qubits": 2, "gates": [["x", 0]]})
        zero = parse_state("|00>")
        msb = probabilities(apply_circuit(zero, n, gates, "msb_first"))
        lsb = probabilities(apply_circuit(zero, n, gates, "lsb_first"))
        self.assertAlmostEqual(msb["10"], 1.0)
        self.assertAlmostEqual(lsb["01"], 1.0)

    def test_bell_state(self):
        n, gates = parse_circuit({"qubits": 2, "gates": [["h", 0], ["cx", 0, 1]]})
        out = apply_circuit(parse_state("|00>"), n, gates, "msb_first")
        self.assertTrue(np.allclose(out, parse_state("|phi+>")))

    def test_cnot_control_target_order(self):
        # control = first argument. With control on qubit 1 (msb_first), |01> -> |11>.
        n, gates = parse_circuit({"qubits": 2, "gates": [["cx", 1, 0]]})
        out = apply_circuit(parse_state("|01>"), n, gates, "msb_first")
        self.assertTrue(np.allclose(out, parse_state("|11>")))

    def test_hxh_equals_z(self):
        u = circuit_unitary(1, [("h", (0,)), ("x", (0,)), ("h", (0,))])
        self.assertTrue(np.allclose(u, ALL_GATES["z"]))

    def test_schmidt_and_chsh(self):
        self.assertAlmostEqual(schmidt_coefficients(parse_state("|phi+>"))[1], 2 ** -0.5)
        self.assertAlmostEqual(chsh_max(parse_state("|phi+>")), 2 * 2 ** 0.5)
        self.assertAlmostEqual(chsh_max(parse_state("|00>")), 2.0)
        self.assertEqual(classical_chsh_bound(), 2)

    def test_invalid_inputs(self):
        with self.assertRaises(ClaimError):
            parse_circuit({"qubits": 1, "gates": [["h", 3]]})
        with self.assertRaises(ClaimError):
            parse_circuit({"qubits": 2, "gates": [["cx", 0, 0]]})
        with self.assertRaises(ClaimError):
            parse_circuit({"qubits": 1, "gates": [["foo", 0]]})
        with self.assertRaises(ClaimError):
            parse_circuit({"qubits": 9, "gates": []})
        with self.assertRaises(ClaimError):
            parse_state({"0": 1, "11": 1})


if __name__ == "__main__":
    unittest.main()
