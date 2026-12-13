"""qclaim: executable verification of foundational quantum claims."""

from .claims import Claim, ClaimError, Result, Verdict, load_claims
from .diff import claim_diff
from .verify import verify, verify_all

__all__ = [
    "Claim",
    "ClaimError",
    "Result",
    "Verdict",
    "load_claims",
    "verify",
    "verify_all",
    "claim_diff",
]
__version__ = "0.1.0"
