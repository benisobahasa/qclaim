# Claim format (QClaim IR v0.1)

A claim file is a JSON list, or an object `{"claims": [...]}`.

```json
{
  "id": "bell-001",
  "type": "circuit_output_distribution",
  "text": "The Bell circuit yields 00 and 11 each with probability 1/2.",
  "data": {
    "circuit": {"qubits": 2, "gates": [["h", 0], ["cx", 0, 1]]},
    "probabilities": {"00": "1/2", "11": "1/2"}
  },
  "convention": {"qubit_order": "unspecified", "global_phase": "ignore"},
  "source_span": "p3:s2",
  "ref": ""
}
```

| Field | Meaning |
|---|---|
| `id`, `type`, `data` | Required. |
| `text` | Optional original sentence (for humans; never executed). |
| `convention` | Optional: `qubit_order` (`msb_first`, `lsb_first`, `unspecified`), `global_phase` (`ignore`, `strict`), `tolerance`. |
| `source_span` | Optional pointer back to the source passage. |
| `ref` | Optional: id of the original claim this one restates (used by `qclaim diff`). |

## Numbers, states, circuits

* **Numbers** are numbers, `[re, im]` pairs, or restricted expressions: `+ - * / **`, parentheses, `i`/`j`, `pi`, `sqrt()`, `exp()`. Nothing is passed to `eval`.
* **States** are named kets (`"|0>"`, `"|+>"`, `"|->"`, `"|+i>"`, `"|-i>"`, `"|phi+>"`, `"|phi->"`, `"|psi+>"`, `"|psi->"`, `"|0110>"`) or objects mapping bitstrings to amplitudes. States are **not** auto-normalised: normalisation is itself a claim.
* **Circuits** are `{"qubits": n, "gates": [[name, qubit, ...], ...]}` with `1 <= n <= 4` and gates `i x y z h s sdg t tdg cx(cnot) cz swap`. Two-qubit gates take `(first, second)`; for `cx` the first is the control.

## Claim classes

| Class | `type` | `data` fields | Executable check |
|---|---|---|---|
| C1 | `state_normalization` | `state`, `normalized` (default true) | sum of abs(amplitude)^2 vs 1 |
| C2 | `gate_matrix` | `gate`, `matrix` | unitarity; equality with reference (global phase per convention) |
| C3 | `gate_action` | `circuit`, `input`, `output` | simulate; fidelity; phase and qubit-order policy |
| C4 | `born_probability` | `state`, `outcome`, `probability`, `basis` (computational only) | abs(amplitude)^2; flags amplitude-as-probability |
| C5 | `circuit_output_distribution` | `circuit`, `probabilities`, `input` (default all zeros), `partial` | simulate; compare distribution; qubit-order policy |
| C6 | `entanglement_status` | `state` (2 qubits), `entangled` | Schmidt coefficients |
| C7 | `circuit_identity` | `lhs`, `rhs`, `equal` (default true) | unitary equality (global phase per convention) |
| C8 | `global_phase_equivalence` | `state_a`, `state_b`, `equivalent` (default true) | overlap magnitude |
| EXT | `chsh_violation` | `state` (2 qubits), `violates` | maximum CHSH value (Horodecki criterion) vs classical bound 2 |

## Verdicts

| Verdict | Meaning |
|---|---|
| `VERIFIED` | The claim holds on the reference simulator. |
| `REFUTED` | The claim is false (the message says how). |
| `CONVENTION_DEPENDENT` | True under one qubit-order convention only, and the claim does not state which. |
| `NOT_CHECKABLE` | Outside the supported classes or scope (for example more than 2 qubits for entanglement). |
| `AMBIGUOUS` | Malformed, or a precondition fails (for example a state that is not normalized where the check needs one). |

`qclaim check` exits 1 on any `REFUTED` or `CONVENTION_DEPENDENT`; add `--strict` to also fail on `AMBIGUOUS`.
