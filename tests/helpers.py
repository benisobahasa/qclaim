from pathlib import Path

from qclaim import Claim, Verdict, verify

ROOT = Path(__file__).resolve().parent.parent


def v(claim_type, data, convention=None, cid="t"):
    raw = {"id": cid, "type": claim_type, "data": data}
    if convention:
        raw["convention"] = convention
    return verify(Claim.from_dict(raw))


__all__ = ["ROOT", "Verdict", "v"]
