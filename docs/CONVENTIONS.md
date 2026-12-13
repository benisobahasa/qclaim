# Conventions

**Labels are printed bitstrings.** The amplitude label `"01"` is the vector entry at index `int("01", 2) = 1`.

**Qubit order** only changes which printed position a circuit qubit index refers to:

| Convention | Circuit qubit 0 is the... | `X` on qubit 0 of `|00>` gives |
|---|---|---|
| `msb_first` (textbook) | leftmost bit | `10` |
| `lsb_first` (Qiskit-style) | rightmost bit | `01` |

Claims about circuit outputs (C3, C5) are evaluated under the stated convention. If none is stated, both are evaluated: identical verdicts give that verdict; differing verdicts give `CONVENTION_DEPENDENT`. C6 and C7 are invariant under relabelling both sides identically, so the convention cannot change their verdicts.

**Global phase.** `ignore` (default) treats states or matrices differing by a global phase as equal; `strict` does not. Relative phases are always significant: `|+>` and `|->` are distinct.

**Tolerance.** Default 1e-9 for normalization checks; other comparisons use fixed 1e-8 absolute tolerance.
