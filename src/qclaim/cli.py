"""Command-line interface: qclaim check | diff | bench | demo."""

from __future__ import annotations

import argparse
import json
import sys

from .bench import format_report, run_bench
from .claims import ClaimError, Verdict, load_claims
from .diff import claim_diff
from .misconceptions import entanglement_vs_classical_correlation, superposition_vs_mixture
from .verify import verify_all


def _cmd_check(args: argparse.Namespace) -> int:
    claims = load_claims(args.file)
    results = verify_all(claims)
    if args.json:
        print(json.dumps([r.to_dict() for r in results], indent=2))
    else:
        for r in results:
            print(f"[{r.verdict.value:<20}] {r.claim_id}: {r.message}")
        counts: dict[str, int] = {}
        for r in results:
            counts[r.verdict.value] = counts.get(r.verdict.value, 0) + 1
        print("\nsummary: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    bad = {Verdict.REFUTED, Verdict.CONVENTION_DEPENDENT}
    if args.strict:
        bad |= {Verdict.AMBIGUOUS}
    return 1 if any(r.verdict in bad for r in results) else 0


def _cmd_diff(args: argparse.Namespace) -> int:
    report = claim_diff(load_claims(args.original), load_claims(args.transformed))
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("OK" if report["ok"] else "PROBLEMS FOUND")
        for key in ("errors", "warnings"):
            for line in report[key]:
                print(f"  {key[:-1]}: {line}")
        print(f"  unchanged={len(report['unchanged'])} altered={len(report['altered'])} "
              f"dropped={len(report['dropped'])} added={len(report['added'])}")
    return 0 if report["ok"] else 1


def _cmd_bench(args: argparse.Namespace) -> int:
    rep = run_bench(args.file)
    print(json.dumps(rep, indent=2) if args.json else format_report(rep))
    return 1 if rep["false_refutations"] else 0


def _cmd_demo(_: argparse.Namespace) -> int:
    print("Superposition is not a classical mixture:")
    for k, v in superposition_vs_mixture().items():
        print(f"  {k}: {v:.6g}")
    print("\nEntanglement is not classical correlation (CHSH):")
    for k, v in entanglement_vs_classical_correlation().items():
        print(f"  {k}: {v:.6g}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="qclaim", description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("check", help="verify the claims in a JSON file")
    p.add_argument("file")
    p.add_argument("--json", action="store_true")
    p.add_argument("--strict", action="store_true", help="also fail on AMBIGUOUS claims")
    p.set_defaults(fn=_cmd_check)

    p = sub.add_parser("diff", help="compare claims of an original and a transformed passage")
    p.add_argument("original")
    p.add_argument("transformed")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=_cmd_diff)

    p = sub.add_parser("bench", help="run the seed smoke benchmark with mutation testing")
    p.add_argument("file")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=_cmd_bench)

    p = sub.add_parser("demo", help="print the executable misconception counterexamples")
    p.set_defaults(fn=_cmd_demo)

    args = parser.parse_args(argv)
    try:
        return args.fn(args)
    except (ClaimError, OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
