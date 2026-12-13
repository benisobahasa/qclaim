"""Claim-level diff between an original passage and a transformed (simplified) one.

Both passages are represented by their claim lists. A transformed claim can
point to the original it restates through ``ref``; otherwise it is matched by
an exact fingerprint of (type, data).
"""

from __future__ import annotations

import json
from typing import Any

from .claims import Claim, Verdict
from .verify import verify


def _fingerprint(c: Claim) -> str:
    return json.dumps({"type": c.type, "data": c.data}, sort_keys=True)


def claim_diff(original: list[Claim], transformed: list[Claim]) -> dict[str, Any]:
    """Report claims that were dropped, added, altered, or whose verdict regressed.

    ``errors`` (verdict regressions, unverified additions) make ``ok`` False.
    ``warnings`` (dropped claims, verified additions) are reported but do not.
    """
    orig_by_id = {c.id: c for c in original}
    unmatched = dict(orig_by_id)
    pairs: list[tuple[Claim, Claim]] = []
    added: list[Claim] = []

    for t in transformed:
        match = None
        if t.ref and t.ref in unmatched:
            match = unmatched.pop(t.ref)
        else:
            fp = _fingerprint(t)
            for oid, o in list(unmatched.items()):
                if _fingerprint(o) == fp:
                    match = unmatched.pop(oid)
                    break
        if match is None:
            added.append(t)
        else:
            pairs.append((match, t))

    unchanged, altered, errors, warnings = [], [], [], []
    for o, t in pairs:
        if _fingerprint(o) == _fingerprint(t):
            unchanged.append(o.id)
            continue
        vo, vt = verify(o).verdict, verify(t).verdict
        altered.append({"original": o.id, "transformed": t.id,
                        "original_verdict": vo.value, "transformed_verdict": vt.value})
        if vo == Verdict.VERIFIED and vt != Verdict.VERIFIED:
            errors.append(f"claim {o.id} was verified in the original but its restatement "
                          f"{t.id} is {vt.value}")

    for t in added:
        vt = verify(t).verdict
        if vt == Verdict.VERIFIED:
            warnings.append(f"added claim {t.id} is verified but not in the original")
        else:
            errors.append(f"added claim {t.id} is {vt.value}")

    dropped = [c.id for c in unmatched.values()]
    for cid in dropped:
        warnings.append(f"claim {cid} from the original is missing from the transformed text")

    return {
        "ok": not errors,
        "unchanged": unchanged,
        "altered": altered,
        "dropped": dropped,
        "added": [t.id for t in added],
        "errors": errors,
        "warnings": warnings,
    }
