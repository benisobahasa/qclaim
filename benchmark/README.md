# Benchmark

`seed_claims.json` holds 28 hand-written claims covering C1-C8 and the CHSH extension. It is a **smoke test** for the verifier, not QClaimBench.

```bash
qclaim bench benchmark/seed_claims.json
```

For each seed claim the tool applies every applicable mutation (gate swap, boolean flip, amplitude scaling, probability-as-amplitude, outcome flip, output sign flip, matrix perturbation, qubit-order flip, probability perturbation) and checks whether the verifier flags the mutant (`REFUTED` or `CONVENTION_DEPENDENT`). Mutants that become malformed or unnormalized are reported as `invalid` (the verifier returns `AMBIGUOUS` and refuses to verify them).

A mutant is *expected* to be false but is not guaranteed to be. Surviving mutants are listed for manual inspection. In the current seed set, three survive, and each remains a true statement:

* `c3-x0~sign_flip_output`: negating a single-term output is only a global phase.
* `c4-half~flip_outcome`: for this state P(1) = P(0) = 1/2.
* `c7-xy-yx-strict~gate_swap`: the claim asserts that two circuits differ, and they still do.

`tests/` pins this list, so any change is noticed and reviewed.

## Planned: QClaimBench v1

About 80 passages from openly licensed sources, at least 200 independently reviewed claim labels, and about 150 systematic mutants, with per-class reporting, confidence intervals, and documented limitations. Passages and labels are not part of this repository yet.
