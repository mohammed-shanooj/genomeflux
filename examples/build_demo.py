"""Regenerate the public demo from real, synthetic Git commit evidence."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from examples.make_history import make_history
from genomeflux.engine import Engine, load_probes
from genomeflux.gitstore import GitStore
from genomeflux.html_report import html_report


def main() -> None:
    # Reproducible commit identities for the fixture across regenerations.
    os.environ["GIT_AUTHOR_DATE"] = "2026-01-01T00:00:00Z"
    os.environ["GIT_COMMITTER_DATE"] = "2026-01-01T00:00:00Z"
    with tempfile.TemporaryDirectory() as temp:
        repo = Path(temp) / "history"
        make_history(repo)
        engine = Engine(GitStore(repo), load_probes(ROOT / "examples/probes.json"))
        reports = {
            "index.html": engine.timeline("v1", "v5", 10),
            "demo-compare.html": engine.compare("v1", "v3"),
            "demo-scan.html": engine.scan("v3"),
        }
        for filename, report in reports.items():
            (ROOT / "docs" / filename).write_text(html_report(report, demo=True), encoding="utf-8")


if __name__ == "__main__":
    main()
