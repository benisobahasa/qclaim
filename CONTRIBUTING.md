# Contributing

* Run the tests: `pip install -e ".[dev]" && pytest`.
* **Adding a claim class.** Add a verifier in `src/qclaim/verify.py` (return a `Result`, raise `ClaimError` for malformed input), register it in `_DISPATCH` and `CLAIM_CLASSES`, document it in `docs/CLAIMS.md`, add tests for `VERIFIED`, `REFUTED`, and malformed input, and add seed claims plus mutations where applicable.
* **Never `eval` claim content.** All numbers go through `safeeval.parse_complex`; circuits through `quantum.parse_circuit`.
* **Be conservative.** Prefer `AMBIGUOUS` or `NOT_CHECKABLE` over a verdict you cannot justify. A false `VERIFIED` is the worst failure.
* Convention-sensitive checks must state which convention they assume.
* Ground truth for tests should come from standard references (for example Nielsen & Chuang), not from the code under test.
