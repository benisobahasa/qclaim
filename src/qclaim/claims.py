"""Claim data model (QClaim IR v0.1)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class ClaimError(ValueError):
    """Raised when a claim is malformed or outside the supported syntax."""


class Verdict(str, Enum):
    VERIFIED = "VERIFIED"
    REFUTED = "REFUTED"
    CONVENTION_DEPENDENT = "CONVENTION_DEPENDENT"
    NOT_CHECKABLE = "NOT_CHECKABLE"
    AMBIGUOUS = "AMBIGUOUS"


DEFAULT_CONVENTION = {
    "qubit_order": "unspecified",  # msb_first | lsb_first | unspecified
    "global_phase": "ignore",      # ignore | strict
    "tolerance": 1e-9,
}


@dataclass
class Claim:
    id: str
    type: str
    data: dict[str, Any]
    convention: dict[str, Any] = field(default_factory=dict)
    source_span: str = ""
    text: str = ""
    ref: str = ""  # id of the original claim this one restates (used by claim_diff)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "Claim":
        if not isinstance(raw, dict):
            raise ClaimError("claim must be an object")
        for key in ("id", "type", "data"):
            if key not in raw:
                raise ClaimError(f"claim is missing required field {key!r}")
        if not isinstance(raw["data"], dict):
            raise ClaimError("claim 'data' must be an object")
        return cls(
            id=str(raw["id"]),
            type=str(raw["type"]),
            data=raw["data"],
            convention=dict(raw.get("convention", {})),
            source_span=str(raw.get("source_span", "")),
            text=str(raw.get("text", "")),
            ref=str(raw.get("ref", "")),
        )

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"id": self.id, "type": self.type, "data": self.data}
        if self.convention:
            out["convention"] = self.convention
        if self.source_span:
            out["source_span"] = self.source_span
        if self.text:
            out["text"] = self.text
        if self.ref:
            out["ref"] = self.ref
        return out

    def conv(self) -> dict[str, Any]:
        merged = dict(DEFAULT_CONVENTION)
        merged.update(self.convention)
        if merged["qubit_order"] not in ("msb_first", "lsb_first", "unspecified"):
            raise ClaimError("convention.qubit_order must be msb_first, lsb_first or unspecified")
        if merged["global_phase"] not in ("ignore", "strict"):
            raise ClaimError("convention.global_phase must be ignore or strict")
        return merged


@dataclass
class Result:
    claim_id: str
    verdict: Verdict
    message: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "claim_id": self.claim_id,
            "verdict": self.verdict.value,
            "message": self.message,
            "details": self.details,
        }


def load_claims(path: str | Path) -> list[Claim]:
    """Load claims from a JSON file: either a list or {"claims": [...]}."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    items = raw["claims"] if isinstance(raw, dict) and "claims" in raw else raw
    if not isinstance(items, list):
        raise ClaimError("claim file must contain a list or an object with a 'claims' list")
    return [Claim.from_dict(item) for item in items]
