"""Smoke-test benchmark: verify seed claims and measure mutation detection.

This is NOT QClaimBench. The seed set is small and hand-written; the numbers it
prints are a regression check for the verifier, not a research result.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from .claims import Claim, Verdict, load_claims
from .mutate import mutants_of
from .verify import CLAIM_CLASSES, verify

_DETECTED = {Verdict.REFUTED, Verdict.CONVENTION_DEPENDENT}


def run_bench(path: str | Path) -> dict:
    claims = load_claims(path)
    false_refutations, unexpected = [], []
    per_class = defaultdict(lambda: {"claims": 0, "verified": 0, "mutants": 0,
                                     "detected": 0, "invalid": 0})
    survivors = []

    for claim in claims:
        cls = CLAIM_CLASSES.get(claim.type, "?")
        stats = per_class[cls]
        stats["claims"] += 1
        res = verify(claim)
        if res.verdict == Verdict.VERIFIED:
            stats["verified"] += 1
        elif res.verdict == Verdict.REFUTED:
            false_refutations.append(claim.id)
        else:
            unexpected.append((claim.id, res.verdict.value))
        for name, mutant in mutants_of(claim):
            mres = verify(mutant)
            stats["mutants"] += 1
            if mres.verdict in _DETECTED:
                stats["detected"] += 1
            elif mres.verdict == Verdict.AMBIGUOUS:
                stats["invalid"] += 1
            else:
                survivors.append({"id": mutant.id, "mutation": name,
                                  "verdict": mres.verdict.value, "message": mres.message})

    totals = {k: sum(v[k] for v in per_class.values())
              for k in ("claims", "verified", "mutants", "detected", "invalid")}
    return {
        "per_class": dict(per_class),
        "totals": totals,
        "false_refutations": false_refutations,
        "unexpected_verdicts": unexpected,
        "surviving_mutants": survivors,
    }


def format_report(rep: dict) -> str:
    lines = ["class  claims  verified  mutants  detected  invalid"]
    for cls in sorted(rep["per_class"]):
        s = rep["per_class"][cls]
        lines.append(f"{cls:<6} {s['claims']:>6} {s['verified']:>9} {s['mutants']:>8} "
                     f"{s['detected']:>9} {s['invalid']:>8}")
    t = rep["totals"]
    lines.append(f"{'total':<6} {t['claims']:>6} {t['verified']:>9} {t['mutants']:>8} "
                 f"{t['detected']:>9} {t['invalid']:>8}")
    lines.append("")
    lines.append(f"false refutations on seed claims: {len(rep['false_refutations'])}"
                 + (f" {rep['false_refutations']}" if rep["false_refutations"] else ""))
    if rep["unexpected_verdicts"]:
        lines.append(f"seed claims with non-VERIFIED, non-REFUTED verdicts: {rep['unexpected_verdicts']}")
    valid = t["mutants"] - t["invalid"]
    if valid:
        lines.append(f"mutation detection: {t['detected']}/{valid} valid mutants "
                     f"({100 * t['detected'] / valid:.1f}%)")
    if rep["surviving_mutants"]:
        lines.append("surviving mutants (inspect: some may be genuinely true, e.g. global-phase-only):")
        for s in rep["surviving_mutants"]:
            lines.append(f"  - {s['id']}: {s['verdict']} - {s['message']}")
    return "\n".join(lines)
