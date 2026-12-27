"""Human-readable and machine-readable reports from the same structured evidence."""
from __future__ import annotations

import json
from typing import Any


def json_report(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=True, indent=2, allow_nan=False)


def atom(value: Any) -> str:
    # Keep data from repository paths and probe values inside safe plain text.
    text = json.dumps(value, ensure_ascii=True, separators=(", ", ": "))
    return text.replace("|", "\\|").replace("`", "&#96;").replace("<", "&lt;").replace(">", "&gt;")


def short(sha: str | None) -> str:
    return sha[:10] if sha else "—"


def describe(outcome: dict[str, Any]) -> str:
    status = outcome["status"]
    if status == "returned":
        return "return " + atom(outcome["value"])
    if status == "raised":
        return "raises " + outcome["exception"]
    return status + ": " + atom(outcome.get("detail", ""))


def markdown_report(data: dict[str, Any]) -> str:
    command = data["command"]
    lines = [f"# GenomeFlux / {command}", ""]
    if command == "scan":
        lines.extend([f"Commit: `{data['commit']}`",
                      f"Python files: {data['files']} · symbols: {len(data['symbols'])} · skipped files: {len(data['skipped'])}",
                      "", "| Symbol | AST SHA-256 (prefix) | Direct call sites |",
                      "|---|---|---|"])
        for symbol in data["symbols"]:
            lines.append(f"| {atom(symbol['symbol'])} | `{symbol['fingerprint'][:16]}` | {atom(symbol['direct_calls'])} |")
        if data["skipped"]:
            lines.extend(["", "## Skipped files", ""])
            for item in data["skipped"]:
                lines.append(f"- {atom(item['path'])}: {atom(item['reason'])}")
        lines.extend(["", "AST hashes are structural signals, not proofs of semantic equivalence."])
    else:
        lines.extend([f"Baseline: `{data['baseline']}`  ",
                      f"Target: `{data['target']}`", "",
                      " · ".join(f"{key.replace('_', ' ')}: **{val}**" for key, val in data["summary"].items()), ""])
        if command == "compare":
            lines.extend(["| Probe | Baseline observation | Target observation | Verdict |",
                          "|---|---|---|---|"])
            for case in data["cases"]:
                lines.append(f"| {atom(case['probe']['id'])} | {describe(case['before']['outcome'])} | "
                             f"{describe(case['after']['outcome'])} | **{case['relation']}** |")
            lines.extend(["", "## Structural changes", ""])
            if data["structure"] is None:
                lines.append("Skipped by request.")
            for item in (data["structure"] or {"changes": []})["changes"]:
                lines.append(f"- {atom(item['symbol'])}: {item['status']}")
            if data["structure"] is not None:
                lines.append(f"Matching AST fingerprints: {data['structure']['matched']}.")
                for name in data["structure"]["skipped_paths"]:
                    lines.append(f"- Static analysis unavailable: {atom(name)}")
            lines.extend(["", "## Probe-suite fingerprints", "",
                          f"Baseline: `{data['baseline_genome']['fingerprint'] or 'incomplete'}`  ",
                          f"Target: `{data['target_genome']['fingerprint'] or 'incomplete'}`"])
        else:
            for track in data["tracks"]:
                lines.extend([f"## Probe {atom(track['probe']['id'])}", "",
                              f"First observed change: `{short(track['first_observed_change'])}`  ",
                              f"First observed restoration: `{short(track['first_observed_restoration'])}`  ",
                              "Unknown prefix observations: " + str(track["unknown_before_change_or_end"]), "",
                              "| Commit | Compared with baseline | Observation |",
                              "|---|---|---|"])
                for observation in track["observations"]:
                    lines.append(f"| `{short(observation['commit'])}` | {observation['relation']} | {describe(observation['outcome'])} |")
                lines.append("")
        lines.extend(["", "A match applies only to the supplied inputs and modeled Python semantics.",
                      "Unsupported, missing and budget-limited cases are unknown. Compare JSON for full fingerprints and input evidence."])
    return "\n".join(lines) + "\n"
