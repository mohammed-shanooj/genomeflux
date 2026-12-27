"""GenomeFlux command line interface."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .engine import Engine, load_probes
from .gitstore import GitStore
from .model import GenomeError
from .report import json_report, markdown_report
from .html_report import html_report


def bounded(low: int, high: int):
    def parse(value: str) -> int:
        try:
            number = int(value)
        except ValueError as exc:
            raise argparse.ArgumentTypeError("expected an integer") from exc
        if not low <= number <= high:
            raise argparse.ArgumentTypeError(f"expected {low}–{high}")
        return number
    return parse


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="genomeflux", description="Trace Python function behavior across Git commits.")
    root.add_argument("--version", action="version", version=__version__)
    subs = root.add_subparsers(dest="command", required=True)
    for name, desc in (
        ("scan", "Inventory Git-tracked Python functions and structural hashes"),
        ("compare", "Compare fixed probes at two Git revisions"),
        ("timeline", "Find observed behavior changes and restorations along first-parent history"),
    ):
        sub = subs.add_parser(name, help=desc)
        sub.add_argument("--repo", type=Path, default=Path("."), help="local Git repository")
        sub.add_argument("--format", choices=("json", "markdown", "html"), default="markdown")
        sub.add_argument("--output", type=Path, help="write the report to this path instead of stdout")
        if name == "compare":
            sub.add_argument("--skip-structure", action="store_true", help="probe comparison only; omit whole-repository AST scan")
        if name == "scan":
            sub.add_argument("--ref", default="HEAD")
        else:
            sub.add_argument("baseline")
            sub.add_argument("target")
            sub.add_argument("--probes", required=True, type=Path, help="JSON probe file")
            sub.add_argument("--steps", type=bounded(100, 100000), default=10000,
                             help="modeled operations per probe invocation")
            sub.add_argument("--fail-on-change", action="store_true", help="exit 1 if observed behavior changed")
            sub.add_argument("--fail-on-unknown", action="store_true", help="exit 3 if any outcome is unknown")
            if name == "timeline":
                sub.add_argument("--max-commits", type=bounded(1, 200), default=50)
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        store = GitStore(args.repo)
        if args.command == "scan":
            result = Engine(store).scan(args.ref)
        else:
            engine = Engine(store, load_probes(args.probes), args.steps)
            if args.command == "compare":
                result = engine.compare(args.baseline, args.target, not args.skip_structure)
            else:
                result = engine.timeline(args.baseline, args.target, args.max_commits)
        report = {"json": lambda: json_report(result) + "\n",
                  "markdown": lambda: markdown_report(result),
                  "html": lambda: html_report(result)}[args.format]()
        if args.output:
            args.output.write_text(report, encoding="utf-8")
        else:
            print(report, end="")
        if args.command != "scan":
            summary = result["summary"]
            changed = summary.get("changed", summary.get("probes_with_changes", 0))
            unknown = summary.get("unknown", summary.get("unknown_observations", 0))
            if args.fail_on_unknown and unknown:
                return 3
            if args.fail_on_change and changed:
                return 1
        return 0
    except (GenomeError, OSError) as exc:
        print(f"genomeflux: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
