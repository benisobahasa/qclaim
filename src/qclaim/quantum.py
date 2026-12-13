"""Small NumPy reference simulator: gates, states, circuits.

Conventions
-----------
* A state's amplitude labels are *printed* bitstrings, e.g. "01". The vector
  index of label b is int(b, 2).
* ``msb_first`` (textbook): circuit qubit 0 is the LEFTMOST bit of the label.
* ``lsb_first`` (Qiskit-style): circuit qubit 0 is the RIGHTMOST bit.
Only the mapping from circuit qubit index to label position differs.
"""

from __future__ import annotations

import re

import numpy as np

from .claims import ClaimError
from .safeeval import parse_complex

MAX_QUBITS = 4
_R2 = 1 / np.sqrt(2)

GATES_1Q = {
    "i": np.eye(2, dtype=complex),
    "x": np.array([[0, 1], [1, 0]], dtype=complex),
    "y": np.array([[0, -1j], [1j, 0]], dtype=complex),
    "z": np.array([[1, 0], [0, -1]], dtype=complex),
    "h": np.array([[1, 1], [1, -1]], dtype=complex) * _R2,
    "s": np.array([[1, 0], [0, 1j]], dtype=complex),
    "sdg": np.array([[1, 0], [0, -1j]], dtype=complex),
    "t": np.array([[1, 0], [0, np.exp(1j * np.pi / 4)]], dtype=complex),
    "tdg": np.array([[1, 0], [0, np.exp(-1j * np.pi / 4)]], dtype=complex),
}
GATES_2Q = {
    # matrix index order is (first qubit argument, second qubit argument)
    "cx": np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1], [0, 0, 1, 0]], dtype=complex),
    "cz": np.diag([1, 1, 1, -1]).astype(complex),
    "swap": np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], dtype=complex),
}
ALIASES = {"cnot": "cx", "id": "i"}
ALL_GATES = {**GATES_1Q, **GATES_2Q}


def canonical_gate(name: str) -> str:
    key = str(name).lower()
    key = ALIASES.get(key, key)
    if key not in ALL_GATES:
        raise ClaimError(f"unsupported gate {name!r}")
    return key


def gate_matrix(name: str) -> np.ndarray:
    return ALL_GATES[canonical_gate(name)]


# ---------------------------------------------------------------- states

def _named_state(name: str) -> np.ndarray | None:
    key = name.strip().replace(" ", "").lower()
    named = {
        "|+>": np.array([1, 1], dtype=complex) * _R2,
        "|->": np.array([1, -1], dtype=complex) * _R2,
        "|+i>": np.array([1, 1j], dtype=complex) * _R2,
        "|-i>": np.array([1, -1j], dtype=complex) * _R2,
        "|phi+>": np.array([1, 0, 0, 1], dtype=complex) * _R2,
        "|phi->": np.array([1, 0, 0, -1], dtype=complex) * _R2,
        "|psi+>": np.array([0, 1, 1, 0], dtype=complex) * _R2,
        "|psi->": np.array([0, 1, -1, 0], dtype=complex) * _R2,
    }
    if key in named:
        return named[key]
    match = re.fullmatch(r"\|([01]+)>", key)
    if match:
        bits = match.group(1)
        if len(bits) > MAX_QUBITS:
            raise ClaimError(f"at most {MAX_QUBITS} qubits are supported")
        vec = np.zeros(2 ** len(bits), dtype=complex)
        vec[int(bits, 2)] = 1
        return vec
    return None


def parse_state(spec) -> np.ndarray:
    """Parse a state spec (named ket string or {bitstring: amplitude}) to a vector.

    The vector is NOT normalised: normalisation is itself something claims assert.
    """
    if isinstance(spec, str):
        vec = _named_state(spec)
        if vec is None:
            raise ClaimError(f"unknown named state {spec!r}")
        return vec
    if not isinstance(spec, dict) or not spec:
        raise ClaimError("state must be a named ket string or a non-empty object")
    lengths = {len(k) for k in spec}
    if len(lengths) != 1 or not all(set(k) <= {"0", "1"} for k in spec):
        raise ClaimError("state keys must be bitstrings of equal length")
    n = lengths.pop()
    if n == 0 or n > MAX_QUBITS:
        raise ClaimError(f"between 1 and {MAX_QUBITS} qubits are supported")
    vec = np.zeros(2 ** n, dtype=complex)
    for label, amp in spec.items():
        vec[int(label, 2)] = parse_complex(amp)
    return vec


def num_qubits(vec: np.ndarray) -> int:
    n = int(round(np.log2(len(vec))))
    return n


def is_normalized(vec: np.ndarray, tol: float) -> bool:
    return abs(float(np.vdot(vec, vec).real) - 1.0) <= tol


def label(index: int, n: int) -> str:
    return format(index, f"0{n}b")


# -------------------------------------------------------------- circuits

def parse_circuit(spec) -> tuple[int, list[tuple[str, tuple[int, ...]]]]:
    if not isinstance(spec, dict) or "qubits" not in spec or "gates" not in spec:
        raise ClaimError("circuit must be an object with 'qubits' and 'gates'")
    n = spec["qubits"]
    if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= MAX_QUBITS:
        raise ClaimError(f"circuit.qubits must be an integer in 1..{MAX_QUBITS}")
    gates = []
    for item in spec["gates"]:
        if not isinstance(item, (list, tuple)) or len(item) < 2:
            raise ClaimError("each gate must be [name, qubit, ...]")
        name = canonical_gate(item[0])
        qubits = tuple(item[1:])
        arity = 2 if name in GATES_2Q else 1
        if len(qubits) != arity:
            raise ClaimError(f"gate {name} expects {arity} qubit argument(s)")
        if not all(isinstance(q, int) and not isinstance(q, bool) and 0 <= q < n for q in qubits):
            raise ClaimError(f"gate {name} has an out-of-range qubit index")
        if len(set(qubits)) != len(qubits):
            raise ClaimError(f"gate {name} repeats a qubit")
        gates.append((name, qubits))
    return n, gates


def _axis(q: int, n: int, order: str) -> int:
    if order == "msb_first":
        return q
    if order == "lsb_first":
        return n - 1 - q
    raise ClaimError("qubit order must be resolved to msb_first or lsb_first")


def apply_circuit(vec: np.ndarray, n: int, gates, order: str) -> np.ndarray:
    if len(vec) != 2 ** n:
        raise ClaimError("state size does not match the circuit's qubit count")
    psi = vec.reshape((2,) * n)
    for name, qubits in gates:
        axes = [_axis(q, n, order) for q in qubits]
        if len(qubits) == 1:
            out = np.tensordot(GATES_1Q[name], psi, axes=([1], [axes[0]]))
            psi = np.moveaxis(out, 0, axes[0])
        else:
            u = ALL_GATES[name].reshape(2, 2, 2, 2)
            out = np.tensordot(u, psi, axes=([2, 3], axes))
            psi = np.moveaxis(out, [0, 1], axes)
    return psi.reshape(-1)


def circuit_unitary(n: int, gates, order: str = "msb_first") -> np.ndarray:
    dim = 2 ** n
    cols = []
    for k in range(dim):
        basis = np.zeros(dim, dtype=complex)
        basis[k] = 1
        cols.append(apply_circuit(basis, n, gates, order))
    return np.stack(cols, axis=1)


def probabilities(vec: np.ndarray) -> dict[str, float]:
    n = num_qubits(vec)
    return {label(i, n): float(abs(a) ** 2) for i, a in enumerate(vec)}


# ------------------------------------------------ entanglement / nonlocality

PAULI = {
    "x": GATES_1Q["x"],
    "y": GATES_1Q["y"],
    "z": GATES_1Q["z"],
}


def schmidt_coefficients(vec: np.ndarray) -> np.ndarray:
    if num_qubits(vec) != 2:
        raise ClaimError("Schmidt analysis is implemented for 2-qubit pure states only")
    return np.linalg.svd(vec.reshape(2, 2), compute_uv=False)


def chsh_max(vec: np.ndarray) -> float:
    """Maximum CHSH value over all measurement settings (Horodecki criterion).

    S_max = 2 * sqrt(l1 + l2), where l1 >= l2 are the two largest eigenvalues
    of T^T T and T_ij = <psi| sigma_i (x) sigma_j |psi>.
    """
    if num_qubits(vec) != 2:
        raise ClaimError("CHSH analysis is implemented for 2-qubit pure states only")
    t = np.zeros((3, 3))
    for i, a in enumerate(PAULI.values()):
        for j, b in enumerate(PAULI.values()):
            t[i, j] = float(np.vdot(vec, np.kron(a, b) @ vec).real)
    eig = np.sort(np.linalg.eigvalsh(t.T @ t))[::-1]
    return float(2 * np.sqrt(eig[0] + eig[1]))


def classical_chsh_bound() -> int:
    """Brute-force the maximum CHSH value over deterministic local strategies."""
    best = 0
    for a0 in (-1, 1):
        for a1 in (-1, 1):
            for b0 in (-1, 1):
                for b1 in (-1, 1):
                    best = max(best, abs(a0 * b0 + a0 * b1 + a1 * b0 - a1 * b1))
    return best
