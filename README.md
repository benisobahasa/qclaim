# qclaim

**Executable verification of foundational quantum claims, with claim-level diffing of simplified explanations.**

Simplified quantum explanations can silently swap a probability amplitude for a probability, flip a phase, or confuse a superposition with classical ignorance. Many foundational claims can be checked by computation on small systems. `qclaim` represents such claims in a small typed format, verifies them on a NumPy reference simulator, and compares the claims of an original passage with those of a simplified one.

This is the core library of the **SpeakMi Quantum** project (open-source, Apache-2.0). Status: early alpha (v0.1.0).

## What works today

| Area | Status |
|---|---|
| Claim classes C1-C8 plus CHSH extension (see `docs/CLAIMS.md`), up to 4 qubits | Implemented, tested |
| Qubit-order and global-phase conventions, `CONVENTION_DEPENDENT` verdicts | Implemented, tested |
| Amplitude-as-probability detection, superposition-vs-mixture and entanglement-vs-correlation counterexamples | Implemented, tested |
| Claim diff (dropped / added / altered / verdict regression) | Implemented, tested |
| Mutation generator and smoke benchmark | Implemented (seed set only) |
| CLI: `check`, `diff`, `bench`, `demo`; CI workflow | Implemented |
| Extracting claims from prose, LaTeX/MathML, and code blocks | **Planned** (claims are written as JSON for now) |
| Cross-checks against Qiskit, Cirq, and QuTiP | **Planned** (reference backend is NumPy only) |
| SpeakMi Firefox integration and reader views | **Planned** (separate repository) |
| QClaimBench v1 (about 80 passages, reviewed labels) | **Planned** |

## Install

```bash
git clone https://github.com/benisobahasa/qclaim.git && cd qclaim
pip install -e ".[dev]"
pytest
```

Requires Python 3.10+ and NumPy.

## Quickstart

```bash
qclaim check benchmark/seed_claims.json
qclaim demo
qclaim diff examples/original_passage.json examples/bad_simplification.json   # exits 1
qclaim diff examples/original_passage.json examples/good_simplification.json  # exits 0
```

Checking a claim that mistakes an amplitude for a probability:

```python
from qclaim import Claim, verify

claim = Claim.from_dict({
    "id": "demo",
    "type": "born_probability",
    "data": {"state": "|+>", "outcome": "0", "probability": "1/sqrt(2)"},
})
print(verify(claim).message)
# Stated value equals |amplitude| = 0.707107, not the probability |amplitude|^2 = 0.5:
# amplitude/probability confusion.
```

A convention trap (X on qubit 0 of two qubits gives `10` in textbook order and `01` in Qiskit order):

```python
claim = Claim.from_dict({
    "id": "order",
    "type": "circuit_output_distribution",
    "data": {"circuit": {"qubits": 2, "gates": [["x", 0]]}, "probabilities": {"10": "1"}},
})
print(verify(claim).verdict)   # CONVENTION_DEPENDENT
```

## Use in documentation CI

Keep the verifiable claims of a tutorial in a JSON file next to it and fail the build on errors:

```yaml
- run: pip install qclaim   # or: pip install -e .
- run: qclaim check docs/claims.json
```

## Safety and scope

* Claim files are untrusted. Numbers are parsed by a restricted evaluator and circuits by a static gate-list parser; nothing is passed to `eval`.
* Anything outside the supported classes is `NOT_CHECKABLE`; malformed or underspecified input is `AMBIGUOUS`. The tool does not claim to verify quantum text in general.
* A `VERIFIED` verdict means the claim holds on the reference simulator for the stated state, circuit, and conventions. It does not certify an entire explanation.
* The seed benchmark is a regression check, not a research result.

## Documentation

* `docs/CLAIMS.md`: claim format, classes, verdicts
* `docs/CONVENTIONS.md`: qubit order, global phase, tolerances
* `benchmark/README.md`: smoke benchmark and the planned QClaimBench
* `CONTRIBUTING.md`

## License

Software: Apache License 2.0 (see `LICENSE`). Original annotations and materials, once a corpus is added, are intended to be released under CC BY 4.0, subject to the licenses of their sources; the CC BY 4.0 text and per-source attribution will be added together with that corpus.
