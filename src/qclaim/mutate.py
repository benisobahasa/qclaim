"""Systematic mutation of claims: deliberately inject quantum-specific errors.

A mutant is *expected* to be false, but not guaranteed: for example negating a
single-term output flips only a global phase. The benchmark therefore lists
surviving mutants for manual inspection instead of silently counting them.
"""

from __future__ import annotations

import copy
from typing import Any, Callable

import numpy as np

from .claims import Claim
from .quantum import parse_state
from .safeeval import parse_complex

_GATE_SWAP = {"h": "x", "x": "h", "z": "x", "y": "z", "s": "t", "t": "s", "cx": "cz", "cz": "cx"}


def _swap_gate(circ: dict) -> bool:
    for gate in circ["gates"]:
        name = str(gate[0]).lower()
        if name in _GATE_SWAP:
            gate[0] = _GATE_SWAP[name]
            return True
    return False


def gate_swap(d: dict) -> dict | None:
    target = d["data"].get("circuit") or d["data"].get("rhs")
    if not target:
        return None
    m = copy.deepcopy(d)
    circ = m["data"].get("circuit") or m["data"].get("rhs")
    return m if _swap_gate(circ) else None


def flip_bool(d: dict) -> dict | None:
    keymap = {"state_normalization": "normalized", "entanglement_status": "entangled",
              "circuit_identity": "equal", "global_phase_equivalence": "equivalent",
              "chsh_violation": "violates"}
    key = keymap.get(d["type"])
    if key is None:
        return None
    m = copy.deepcopy(d)
    m["data"][key] = not m["data"].get(key, True)
    return m


def scale_amplitudes(d: dict) -> dict | None:
    if d["type"] not in ("state_normalization", "born_probability"):
        return None
    state = d["data"]["state"]
    if not isinstance(state, dict):
        return None
    m = copy.deepcopy(d)
    m["data"]["state"] = {k: f"2*({v})" for k, v in state.items()}
    if d["type"] == "state_normalization":
        m["data"]["normalized"] = True  # claim still says normalized: now false
    return m


def prob_to_amplitude(d: dict) -> dict | None:
    if d["type"] != "born_probability":
        return None
    m = copy.deepcopy(d)
    m["data"]["probability"] = f"sqrt({d['data']['probability']})"
    return m


def flip_outcome(d: dict) -> dict | None:
    if d["type"] != "born_probability":
        return None
    m = copy.deepcopy(d)
    m["data"]["outcome"] = "".join("1" if c == "0" else "0" for c in d["data"]["outcome"])
    return m


def sign_flip_output(d: dict) -> dict | None:
    if d["type"] != "gate_action":
        return None
    vec = parse_state(d["data"]["output"])
    n = int(round(np.log2(len(vec))))
    nz = [i for i, a in enumerate(vec) if abs(a) > 1e-12]
    if not nz:
        return None
    m = copy.deepcopy(d)
    state = {format(i, f"0{n}b"): [float(vec[i].real), float(vec[i].imag)] for i in nz}
    last = format(nz[-1], f"0{n}b")
    state[last] = [-state[last][0], -state[last][1]]
    m["data"]["output"] = state
    return m


def perturb_matrix(d: dict) -> dict | None:
    """Negate the last nonzero matrix entry (row-major)."""
    if d["type"] != "gate_matrix":
        return None
    m = copy.deepcopy(d)
    rows = m["data"]["matrix"]
    for i in range(len(rows) - 1, -1, -1):
        for j in range(len(rows[i]) - 1, -1, -1):
            if abs(parse_complex(rows[i][j])) > 1e-12:
                rows[i][j] = f"-({rows[i][j]})"
                return m
    return None


def flip_order(d: dict) -> dict | None:
    if d["type"] not in ("circuit_output_distribution", "gate_action"):
        return None
    order = d.get("convention", {}).get("qubit_order")
    if order not in ("msb_first", "lsb_first"):
        return None
    m = copy.deepcopy(d)
    m["convention"]["qubit_order"] = "lsb_first" if order == "msb_first" else "msb_first"
    return m


def perturb_probability(d: dict) -> dict | None:
    if d["type"] != "circuit_output_distribution":
        return None
    m = copy.deepcopy(d)
    probs = m["data"]["probabilities"]
    first = next(iter(probs))
    probs[first] = f"({probs[first]})+0.1"
    return m


MUTATIONS: dict[str, Callable[[dict], dict | None]] = {
    "gate_swap": gate_swap,
    "flip_bool": flip_bool,
    "scale_amplitudes": scale_amplitudes,
    "prob_to_amplitude": prob_to_amplitude,
    "flip_outcome": flip_outcome,
    "sign_flip_output": sign_flip_output,
    "perturb_matrix": perturb_matrix,
    "flip_order": flip_order,
    "perturb_probability": perturb_probability,
}


def mutants_of(claim: Claim) -> list[tuple[str, Claim]]:
    """All applicable mutants of a claim as (mutation_name, mutated_claim)."""
    base = claim.to_dict()
    out = []
    for name, fn in MUTATIONS.items():
        mutated = fn(base)
        if mutated is not None:
            mutated["id"] = f"{claim.id}~{name}"
            out.append((name, Claim.from_dict(mutated)))
    return out
