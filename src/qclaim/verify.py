"""Verification of claims by execution on the NumPy reference simulator."""

from __future__ import annotations

from typing import Callable

import numpy as np

from .claims import Claim, ClaimError, Result, Verdict
from .quantum import (
    apply_circuit,
    chsh_max,
    circuit_unitary,
    gate_matrix,
    is_normalized,
    num_qubits,
    parse_circuit,
    parse_state,
    probabilities,
    schmidt_coefficients,
)
from .safeeval import parse_complex

CLAIM_CLASSES = {
    "state_normalization": "C1",
    "gate_matrix": "C2",
    "gate_action": "C3",
    "born_probability": "C4",
    "circuit_output_distribution": "C5",
    "entanglement_status": "C6",
    "circuit_identity": "C7",
    "global_phase_equivalence": "C8",
    "chsh_violation": "EXT",
}

_ENT_TOL = 1e-7


def _R(claim: Claim, verdict: Verdict, message: str, **details) -> Result:
    return Result(claim.id, verdict, message, details)


def _bool(data: dict, key: str, default: bool) -> bool:
    value = data.get(key, default)
    if not isinstance(value, bool):
        raise ClaimError(f"{key!r} must be true or false")
    return value


def _need(data: dict, *keys: str) -> None:
    for key in keys:
        if key not in data:
            raise ClaimError(f"claim data is missing {key!r}")


def _both_orders(claim: Claim, check: Callable[[str], tuple[bool, str, dict]]) -> Result:
    """Run ``check(order)`` under the stated or both qubit-order conventions."""
    stated = claim.conv()["qubit_order"]
    if stated != "unspecified":
        ok, msg, det = check(stated)
        other = "lsb_first" if stated == "msb_first" else "msb_first"
        ok_other, _, _ = check(other)
        det = dict(det, convention=stated, holds_under_other_convention=ok_other)
        if ok:
            return _R(claim, Verdict.VERIFIED, f"{msg} (under {stated}).", **det)
        hint = f" It would hold under {other}." if ok_other else ""
        return _R(claim, Verdict.REFUTED, f"{msg} (under {stated}).{hint}", **det)
    ok_m, msg_m, det_m = check("msb_first")
    ok_l, msg_l, det_l = check("lsb_first")
    if ok_m and ok_l:
        return _R(claim, Verdict.VERIFIED, f"{msg_m} (holds under either qubit-order convention).",
                  **det_m)
    if ok_m != ok_l:
        good = "msb_first (textbook)" if ok_m else "lsb_first (Qiskit-style)"
        return _R(claim, Verdict.CONVENTION_DEPENDENT,
                  f"Holds only under {good}; the text does not state a convention.",
                  holds_msb_first=ok_m, holds_lsb_first=ok_l)
    return _R(claim, Verdict.REFUTED, f"{msg_m} (fails under both qubit-order conventions).",
              **det_m)


def _require_normalized(claim: Claim, vec: np.ndarray, what: str, tol: float) -> Result | None:
    if not is_normalized(vec, tol):
        norm2 = float(np.vdot(vec, vec).real)
        return _R(claim, Verdict.AMBIGUOUS,
                  f"{what} is not normalized (sum of |amplitude|^2 = {norm2:.6g}); "
                  "this check needs a normalized state.", norm_squared=norm2)
    return None


# ------------------------------------------------------------------ C1

def _state_normalization(claim: Claim) -> Result:
    d, tol = claim.data, claim.conv()["tolerance"]
    _need(d, "state")
    asserted = _bool(d, "normalized", True)
    vec = parse_state(d["state"])
    norm2 = float(np.vdot(vec, vec).real)
    actual = abs(norm2 - 1.0) <= tol
    if actual == asserted:
        word = "normalized" if actual else "not normalized"
        return _R(claim, Verdict.VERIFIED, f"State is {word} (sum of |amplitude|^2 = {norm2:.12g}).",
                  norm_squared=norm2)
    if asserted:
        return _R(claim, Verdict.REFUTED,
                  f"State is not normalized: sum of |amplitude|^2 = {norm2:.12g}, not 1.",
                  norm_squared=norm2)
    return _R(claim, Verdict.REFUTED, "State is normalized, but the claim says it is not.",
              norm_squared=norm2)


# ------------------------------------------------------------------ C2

def _gate_matrix(claim: Claim) -> Result:
    d, conv = claim.data, claim.conv()
    tol = conv["tolerance"]
    _need(d, "gate", "matrix")
    ref = gate_matrix(d["gate"])
    rows = d["matrix"]
    if not isinstance(rows, list) or not all(isinstance(r, list) for r in rows):
        raise ClaimError("matrix must be a list of rows")
    mat = np.array([[parse_complex(x) for x in r] for r in rows], dtype=complex)
    if mat.shape != ref.shape:
        return _R(claim, Verdict.REFUTED,
                  f"Matrix has shape {mat.shape}, but gate {d['gate']} is {ref.shape}.")
    unitary = np.allclose(mat.conj().T @ mat, np.eye(len(mat)), atol=1e-8)
    if not unitary:
        return _R(claim, Verdict.REFUTED,
                  "Stated matrix is not unitary, so it cannot be a quantum gate.", unitary=False)
    if np.allclose(mat, ref, atol=1e-8):
        return _R(claim, Verdict.VERIFIED, f"Matrix equals the reference {d['gate']} gate.",
                  unitary=True)
    idx = np.unravel_index(np.argmax(np.abs(ref)), ref.shape)
    phase = mat[idx] / ref[idx]
    if abs(abs(phase) - 1) < 1e-8 and np.allclose(mat, phase * ref, atol=1e-8):
        if conv["global_phase"] == "ignore":
            return _R(claim, Verdict.VERIFIED,
                      f"Matrix equals {d['gate']} up to a global phase (allowed by convention).",
                      unitary=True, phase=complex(phase))
        return _R(claim, Verdict.REFUTED,
                  f"Matrix differs from {d['gate']} by a global phase and phases are strict.",
                  unitary=True, phase=complex(phase))
    return _R(claim, Verdict.REFUTED, f"Matrix does not match the reference {d['gate']} gate.",
              unitary=True)


# ------------------------------------------------------------------ C3

def _gate_action(claim: Claim) -> Result:
    d, conv = claim.data, claim.conv()
    tol = conv["tolerance"]
    _need(d, "circuit", "input", "output")
    n, gates = parse_circuit(d["circuit"])
    vin, vout = parse_state(d["input"]), parse_state(d["output"])
    if len(vin) != 2 ** n or len(vout) != 2 ** n:
        raise ClaimError("input/output state size does not match circuit.qubits")
    bad = _require_normalized(claim, vin, "Input state", tol)
    if bad:
        return bad
    if not is_normalized(vout, 1e-8):
        return _R(claim, Verdict.REFUTED,
                  "Stated output is not normalized, but unitary evolution preserves norm.",
                  norm_squared=float(np.vdot(vout, vout).real))

    def check(order: str):
        actual = apply_circuit(vin, n, gates, order)
        fid = float(abs(np.vdot(vout, actual)) ** 2)
        if np.allclose(actual, vout, atol=1e-8):
            return True, "Circuit maps the input to the stated output", {"fidelity": fid}
        if fid > 1 - 1e-8:
            if conv["global_phase"] == "ignore":
                return True, "Output matches up to a global phase (allowed by convention)", {
                    "fidelity": fid}
            return False, "Output differs only by a global phase, and phases are strict", {
                "fidelity": fid}
        return False, f"Circuit output does not match the stated output (fidelity {fid:.6g})", {
            "fidelity": fid}

    return _both_orders(claim, check)


# ------------------------------------------------------------------ C4

def _born_probability(claim: Claim) -> Result:
    d, tol = claim.data, claim.conv()["tolerance"]
    _need(d, "state", "outcome", "probability")
    if d.get("basis", "computational") != "computational":
        return _R(claim, Verdict.NOT_CHECKABLE, "Only the computational basis is supported.")
    vec = parse_state(d["state"])
    n = num_qubits(vec)
    outcome = str(d["outcome"])
    if len(outcome) != n or not set(outcome) <= {"0", "1"}:
        return _R(claim, Verdict.AMBIGUOUS,
                  f"Outcome {outcome!r} is not a {n}-bit string for this state.")
    bad = _require_normalized(claim, vec, "State", tol)
    if bad:
        return bad
    amp = vec[int(outcome, 2)]
    p = float(abs(amp) ** 2)
    stated = parse_complex(d["probability"])
    if abs(stated.imag) > 1e-12 or stated.real < -1e-12 or stated.real > 1 + 1e-9:
        return _R(claim, Verdict.REFUTED,
                  f"{d['probability']!r} is not a valid probability. Probabilities are real numbers "
                  "in [0, 1]; amplitudes may be negative or complex.", true_probability=p)
    s = stated.real
    if abs(s - p) <= 1e-8:
        return _R(claim, Verdict.VERIFIED,
                  f"P({outcome}) = |amplitude|^2 = {p:.12g}.", true_probability=p)
    # Prose usually rounds (0.707 for 1/sqrt(2)), so this hint tolerates rounding; it only
    # affects the explanation, never the verdict, and is skipped when |amp| and |amp|^2 are close.
    if abs(s - abs(amp)) <= 5e-3 and abs(abs(amp) - p) > 1e-2:
        return _R(claim, Verdict.REFUTED,
                  f"Stated value is about |amplitude| = {abs(amp):.6g}, not the probability "
                  f"|amplitude|^2 = {p:.6g}: amplitude/probability confusion.",
                  true_probability=p, stated=s)
    return _R(claim, Verdict.REFUTED,
              f"P({outcome}) is {p:.12g}, not {s:.12g}.", true_probability=p, stated=s)


# ------------------------------------------------------------------ C5

def _circuit_output_distribution(claim: Claim) -> Result:
    d, tol = claim.data, claim.conv()["tolerance"]
    _need(d, "circuit", "probabilities")
    n, gates = parse_circuit(d["circuit"])
    vin = parse_state(d["input"]) if "input" in d else parse_state("|" + "0" * n + ">")
    if len(vin) != 2 ** n:
        raise ClaimError("input state size does not match circuit.qubits")
    bad = _require_normalized(claim, vin, "Input state", tol)
    if bad:
        return bad
    partial = _bool(d, "partial", False)
    asserted: dict[str, float] = {}
    for key, val in d["probabilities"].items():
        if len(key) != n or not set(key) <= {"0", "1"}:
            return _R(claim, Verdict.AMBIGUOUS, f"Outcome {key!r} is not an {n}-bit string.")
        c = parse_complex(val)
        if abs(c.imag) > 1e-12 or c.real < -1e-12 or c.real > 1 + 1e-9:
            return _R(claim, Verdict.REFUTED, f"{val!r} for outcome {key} is not a valid probability.")
        asserted[key] = c.real

    def check(order: str):
        actual = probabilities(apply_circuit(vin, n, gates, order))
        for key in sorted(set(asserted) | set(actual)):
            p = actual.get(key, 0.0)
            if key in asserted:
                if abs(asserted[key] - p) > 1e-8:
                    return False, (f"P({key}) is {p:.6g}, not {asserted[key]:.6g}"), {
                        "actual": actual}
            elif not partial and p > 1e-8:
                return False, (f"Outcome {key} occurs with probability {p:.6g} "
                               "but the claim lists no such outcome"), {"actual": actual}
        return True, "Output distribution matches the claim", {"actual": actual}

    return _both_orders(claim, check)


# ------------------------------------------------------------------ C6

def _entanglement_status(claim: Claim) -> Result:
    d, tol = claim.data, claim.conv()["tolerance"]
    _need(d, "state", "entangled")
    asserted = _bool(d, "entangled", True)
    vec = parse_state(d["state"])
    if num_qubits(vec) != 2:
        return _R(claim, Verdict.NOT_CHECKABLE, "Only 2-qubit pure states are supported.")
    bad = _require_normalized(claim, vec, "State", tol)
    if bad:
        return bad
    s = schmidt_coefficients(vec)
    entangled = bool(s[1] > _ENT_TOL)
    det = {"schmidt_coefficients": [float(x) for x in s],
           "concurrence": float(2 * s[0] * s[1])}
    if entangled == asserted:
        word = "entangled" if entangled else "a product state"
        return _R(claim, Verdict.VERIFIED,
                  f"State is {word} (Schmidt coefficients {s[0]:.6g}, {s[1]:.6g}).", **det)
    word = "entangled" if entangled else "a product state"
    return _R(claim, Verdict.REFUTED,
              f"State is {word} (Schmidt coefficients {s[0]:.6g}, {s[1]:.6g}).", **det)


# ------------------------------------------------------------------ C7

def _circuit_identity(claim: Claim) -> Result:
    d, conv = claim.data, claim.conv()
    _need(d, "lhs", "rhs")
    asserted = _bool(d, "equal", True)
    n1, g1 = parse_circuit(d["lhs"])
    n2, g2 = parse_circuit(d["rhs"])
    if n1 != n2:
        raise ClaimError("lhs and rhs must act on the same number of qubits")
    # Equality of circuits is invariant under relabelling both sides identically,
    # so qubit-order conventions cannot change the verdict here.
    ua, ub = circuit_unitary(n1, g1), circuit_unitary(n2, g2)
    exact = bool(np.allclose(ua, ub, atol=1e-8))
    overlap = abs(np.trace(ua.conj().T @ ub)) / (2 ** n1)
    up_to_phase = bool(overlap > 1 - 1e-8)
    equal = exact or (up_to_phase and conv["global_phase"] == "ignore")
    det = {"exactly_equal": exact, "equal_up_to_global_phase": up_to_phase}
    if equal == asserted:
        if equal:
            note = "exactly equal" if exact else "equal up to a global phase"
            return _R(claim, Verdict.VERIFIED, f"The two circuits are {note}.", **det)
        return _R(claim, Verdict.VERIFIED, "The two circuits differ, as claimed.", **det)
    if asserted:
        why = (" They differ only by a global phase and phases are strict."
               if up_to_phase else "")
        return _R(claim, Verdict.REFUTED, "The circuits are not equal." + why, **det)
    return _R(claim, Verdict.REFUTED, "The circuits are equal, but the claim says they differ.", **det)


# ------------------------------------------------------------------ C8

def _global_phase_equivalence(claim: Claim) -> Result:
    d, tol = claim.data, claim.conv()["tolerance"]
    _need(d, "state_a", "state_b")
    asserted = _bool(d, "equivalent", True)
    a, b = parse_state(d["state_a"]), parse_state(d["state_b"])
    if len(a) != len(b):
        raise ClaimError("states must have the same number of qubits")
    for vec, name in ((a, "state_a"), (b, "state_b")):
        bad = _require_normalized(claim, vec, name, tol)
        if bad:
            return bad
    overlap = float(abs(np.vdot(a, b)))
    equivalent = overlap > 1 - 1e-8
    det = {"overlap_magnitude": overlap}
    if equivalent == asserted:
        msg = ("The states differ at most by a global phase: physically indistinguishable."
               if equivalent else
               f"The states are physically distinct (|overlap| = {overlap:.6g}); "
               "a relative phase or amplitude difference matters.")
        return _R(claim, Verdict.VERIFIED, msg, **det)
    if asserted:
        return _R(claim, Verdict.REFUTED,
                  f"The states are not equivalent up to global phase (|overlap| = {overlap:.6g}).",
                  **det)
    return _R(claim, Verdict.REFUTED,
              "The states are equivalent up to global phase, but the claim says they are distinct.",
              **det)


# ------------------------------------------------------------------ EXT

def _chsh_violation(claim: Claim) -> Result:
    d, tol = claim.data, claim.conv()["tolerance"]
    _need(d, "state", "violates")
    asserted = _bool(d, "violates", True)
    vec = parse_state(d["state"])
    if num_qubits(vec) != 2:
        return _R(claim, Verdict.NOT_CHECKABLE, "Only 2-qubit pure states are supported.")
    bad = _require_normalized(claim, vec, "State", tol)
    if bad:
        return bad
    smax = chsh_max(vec)
    violates = smax > 2 + 1e-9
    det = {"chsh_max": smax, "classical_bound": 2.0}
    msg = f"Maximum CHSH value is {smax:.6g} (classical bound 2)."
    if violates == asserted:
        return _R(claim, Verdict.VERIFIED, msg, **det)
    return _R(claim, Verdict.REFUTED, msg, **det)


_DISPATCH: dict[str, Callable[[Claim], Result]] = {
    "state_normalization": _state_normalization,
    "gate_matrix": _gate_matrix,
    "gate_action": _gate_action,
    "born_probability": _born_probability,
    "circuit_output_distribution": _circuit_output_distribution,
    "entanglement_status": _entanglement_status,
    "circuit_identity": _circuit_identity,
    "global_phase_equivalence": _global_phase_equivalence,
    "chsh_violation": _chsh_violation,
}


def verify(claim: Claim) -> Result:
    """Verify one claim. Never raises for bad input: malformed claims are AMBIGUOUS."""
    fn = _DISPATCH.get(claim.type)
    if fn is None:
        return Result(claim.id, Verdict.NOT_CHECKABLE,
                      f"Claim type {claim.type!r} is outside the supported classes.")
    try:
        return fn(claim)
    except ClaimError as exc:
        return Result(claim.id, Verdict.AMBIGUOUS, f"Claim could not be interpreted: {exc}")


def verify_all(claims: list[Claim]) -> list[Result]:
    return [verify(c) for c in claims]
