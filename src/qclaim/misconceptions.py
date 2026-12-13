"""Executable counterexamples for common misconceptions.

Each function returns plain numbers so that tests, the CLI demo, and
documentation can show the evidence behind a verdict.
"""

from __future__ import annotations

import numpy as np

from .quantum import (
    GATES_1Q,
    chsh_max,
    classical_chsh_bound,
    parse_state,
)


def superposition_vs_mixture() -> dict[str, float]:
    """|+> versus the maximally mixed state I/2.

    Both give 50/50 outcomes in the computational basis. After a Hadamard,
    |+> gives outcome 0 with probability 1, while I/2 still gives 1/2.
    A "superposition" is therefore not "a definite but unknown 0 or 1".
    """
    h = GATES_1Q["h"]
    plus = parse_state("|+>")
    rho_pure = np.outer(plus, plus.conj())
    rho_mixed = np.eye(2, dtype=complex) / 2

    def p0(rho: np.ndarray) -> float:
        return float(np.real(rho[0, 0]))

    def after_h(rho: np.ndarray) -> np.ndarray:
        return h @ rho @ h.conj().T

    return {
        "pure_plus_P0_computational": p0(rho_pure),
        "mixed_P0_computational": p0(rho_mixed),
        "pure_plus_P0_after_H": p0(after_h(rho_pure)),
        "mixed_P0_after_H": p0(after_h(rho_mixed)),
    }


def entanglement_vs_classical_correlation() -> dict[str, float]:
    """CHSH value of the Bell state versus the best local classical strategy."""
    return {
        "bell_phi_plus_chsh_max": chsh_max(parse_state("|phi+>")),
        "classical_bound": float(classical_chsh_bound()),
        "product_plus_zero_chsh_max": chsh_max(
            parse_state({"00": "1/sqrt(2)", "10": "1/sqrt(2)"})
        ),
    }
