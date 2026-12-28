"""Create a disposable demonstration repository in a new directory."""
from __future__ import annotations

import argparse
import os
import subprocess
from pathlib import Path

BASE = """def shipping_cost(subtotal):
    if subtotal >= 50:
        return 0
    return 5


def eligible(total, minimum=10):
    return total >= minimum
"""
REFACTOR = BASE.replace("    if subtotal >= 50:\n        return 0\n    return 5",
                        '    """Free shipping starts at 50."""\n    free = subtotal >= 50\n    return 0 if free else 5')
REGRESSION = REFACTOR.replace("subtotal >= 50", "subtotal > 50")
UNKNOWN = REGRESSION.replace("free = subtotal > 50", "free = lookup_remote_policy(subtotal)")
RESTORED = REFACTOR
STAGES = [
    ("v1", "Initial shipping rules", BASE),
    ("v2", "Refactor while preserving sample behavior", REFACTOR),
    ("v3", "Accidentally exclude the free shipping threshold", REGRESSION),
    ("v4", "Introduce a remote policy dependency", UNKNOWN),
    ("v5", "Restore the original threshold", RESTORED),
]


def make_history(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=False)

    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith("GIT_") or k in {"GIT_AUTHOR_DATE", "GIT_COMMITTER_DATE"}}

    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(root),
                        "-c", "user.name=GenomeFlux Demo",
                        "-c", "user.email=genomeflux-demo@example.invalid",
                        "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false",
                        *args], check=True, env=env, stdout=subprocess.DEVNULL)

    git("init", "-b", "main")
    for tag, message, code in STAGES:
        (root / "pricing.py").write_text(code, encoding="utf-8")
        git("add", "pricing.py")
        git("commit", "-m", message)
        git("tag", tag)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="new directory (must not already exist)")
    args = parser.parse_args()
    make_history(args.directory)
    print(f"Created demo history in {args.directory} (v1–v5)")


if __name__ == "__main__":
    main()
