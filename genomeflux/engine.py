"""Join Git snapshots, structural fingerprints, and behavioral evidence."""

from __future__ import annotations

import ast
from collections import Counter
import json
from pathlib import Path, PurePosixPath
from typing import Any

from .gitstore import GitStore
from .interpreter import evaluate
from .model import GenomeError, Outcome, Probe, Unsupported, digest, relation, validate_value
from .static import inventory, parse

SCHEMA = "genomeflux-report-v1"
MAX_PROBES = 128
MAX_PROBE_FILE = 1024 * 1024
MAX_OBSERVATIONS = 10000


def load_probes(path: Path | str) -> list[Probe]:
    try:
        with Path(path).open("rb") as file:
            content = file.read(MAX_PROBE_FILE + 1)
        if len(content) > MAX_PROBE_FILE:
            raise GenomeError("probe file exceeds 1 MiB")
        def unique_keys(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise GenomeError(f"duplicate JSON key {key!r}")
                result[key] = value
            return result
        data = json.loads(content, object_pairs_hook=unique_keys)
    except (OSError, ValueError, RecursionError) as exc:
        raise GenomeError(f"cannot load probes: {exc}") from exc
    if type(data) is not dict or set(data) != {"probes"} or type(data["probes"]) is not list:
        raise GenomeError('probe file must contain an object with a single "probes" array')
    entries = data["probes"]
    if not 1 <= len(entries) <= MAX_PROBES:
        raise GenomeError(f"expected 1–{MAX_PROBES} probes")
    result = []
    ids = set()
    for item in entries:
        if (type(item) is not dict or not {"id", "path", "function"} <= item.keys()
                or item.keys() - {"id", "path", "function", "args", "kwargs"}):
            raise GenomeError("each probe needs id, path, function, and optional args/kwargs")
        ident, name, fn = (item["id"], item["path"], item["function"])
        if (type(ident) is not str or not ident.strip() or len(ident) > 100 or ident in ids
                or any(ord(c) < 32 for c in ident)):
            raise GenomeError("probe IDs must be unique, nonempty strings (at most 100 characters)")
        if (type(name) is not str or not name.endswith(".py") or name.startswith("/")
                or any(part in ("", ".", "..") for part in name.split("/"))
                or "\\" in name or "\x00" in name
                or PurePosixPath(name).is_absolute()):
            raise GenomeError(f"probe {ident}: expected a repository-relative Python path")
        if type(fn) is not str or not fn.isidentifier():
            raise GenomeError(f"probe {ident}: function must be a top-level Python identifier")
        args, kwargs = item.get("args", []), item.get("kwargs", {})
        if type(args) is not list or type(kwargs) is not dict or not all(k.isidentifier() for k in kwargs):
            raise GenomeError(f"probe {ident}: use an args array and a kwargs object")
        try:
            validate_value([args, kwargs])
        except Unsupported as exc:
            raise GenomeError(f"probe {ident}: {exc}") from exc
        ids.add(ident)
        result.append(Probe(ident, name, fn, args, kwargs))
    return result


class Engine:
    def __init__(self, store: GitStore, probes: list[Probe] | None = None, steps: int = 10000):
        self.store = store
        self.probes = list(probes or [])
        self.steps = steps
        self._paths = tuple(sorted({probe.path for probe in self.probes}))
        self._modules: dict[str, ast.Module | str] = {}
        self._observations: dict[tuple[str, str], Outcome] = {}

    def module(self, blob) -> ast.Module | str:
        if blob.oid not in self._modules:
            try:
                result = parse(self.store.source(blob), blob.path)
                if sum(1 for _ in ast.walk(result)) > 20000:
                    result = "module AST exceeds 20,000 nodes"
                else:
                    # Parsing alone accepts invalid scopes and duplicate parameters.
                    # Validate the entire module without executing the code object.
                    compile(result, blob.path, "exec", dont_inherit=True)
            except (GenomeError, SyntaxError, RecursionError, ValueError, OverflowError) as exc:
                # Keep error details independent of absolute local paths.
                result = f"cannot parse source: {getattr(exc, 'msg', str(exc))}"
            if len(self._modules) >= 8:
                self._modules.clear()
            self._modules[blob.oid] = result
        return self._modules[blob.oid]

    def observe(self, commit: str, probe: Probe) -> dict[str, Any]:
        blob = self.store.tree(commit, self._paths).get(probe.path)
        if blob is None:
            outcome = Outcome("missing", detail="tracked regular Python file not found")
        else:
            key = (blob.oid, digest(probe.identity()))
            if key not in self._observations:
                module = self.module(blob)
                if isinstance(module, str):
                    self._observations[key] = Outcome("unavailable", detail=module)
                else:
                    self._observations[key] = evaluate(module, probe.function, probe.args,
                                                        probe.kwargs, self.steps)
            outcome = self._observations[key]
        return {"probe": probe.id, "blob": blob.oid if blob else None,
                "outcome": outcome.as_dict(), "_outcome": outcome}

    def snapshot(self, commit: str) -> list[dict[str, Any]]:
        return [self.observe(commit, probe) for probe in self.probes]

    def scan(self, ref: str) -> dict[str, Any]:
        commit = self.store.resolve(ref)
        tree = self.store.tree(commit)
        symbols, skipped = [], []
        for name, blob in sorted(tree.items()):
            module = self.module(blob)
            if isinstance(module, str):
                skipped.append({"path": name, "reason": module})
                continue
            try:
                records = inventory(module, name)
            except (RecursionError, ValueError) as exc:
                skipped.append({"path": name, "reason": f"inventory could not complete: {exc}"})
                continue
            symbols.extend(records)
        return {"schema": SCHEMA, "command": "scan", "commit": commit,
                "files": len(tree), "symbols": symbols, "skipped": skipped,
                "fingerprint_kind": "normalized Python AST (not behavior)"}

    def _static_delta(self, before: str, after: str) -> dict[str, Any]:
        left, right = self.scan(before), self.scan(after)
        gaps = {s["path"] for s in left["skipped"] + right["skipped"]}
        # Conditional/repeated definitions may share a qualified name. Don't
        # silently collapse them into one symbol and infer a false match.
        for snap in (left, right):
            identities = Counter(s["symbol"] for s in snap["symbols"])
            gaps.update(s["path"] for s in snap["symbols"] if identities[s["symbol"]] > 1)
        a = {s["symbol"]: s for s in left["symbols"] if s["path"] not in gaps}
        b = {s["symbol"]: s for s in right["symbols"] if s["path"] not in gaps}
        changes = []
        for symbol in sorted(a.keys() | b.keys()):
            x, y = a.get(symbol), b.get(symbol)
            status = ("added" if x is None else "removed" if y is None else
                      "ast_match" if x["fingerprint"] == y["fingerprint"] else "ast_changed")
            if status != "ast_match":
                changes.append({"symbol": symbol, "status": status,
                                "before": x["fingerprint"] if x else None,
                                "after": y["fingerprint"] if y else None})
        return {"changes": changes, "matched": len(a.keys() & b.keys()) -
                sum(c["status"] == "ast_changed" for c in changes),
                "skipped_paths": sorted(gaps)}

    def compare(self, base: str, target: str, structure: bool = True) -> dict[str, Any]:
        if not self.probes:
            raise GenomeError("compare requires a nonempty probe file")
        before, after = self.store.resolve(base), self.store.resolve(target)
        left = self.snapshot(before)
        right = self.snapshot(after)
        left_genome = self.genome(left)
        right_genome = self.genome(right)
        cases = []
        for probe, a, b in zip(self.probes, left, right):
            status = relation(a.pop("_outcome"), b.pop("_outcome"))
            cases.append({"probe": probe.content(), "relation": status,
                          "before": a, "after": b})
        return {"schema": SCHEMA, "command": "compare", "baseline": before,
                "target": after, "summary": counts(cases), "cases": cases,
                "probe_suite_fingerprint": self.suite_fingerprint(),
                "baseline_genome": left_genome, "target_genome": right_genome,
                "structure": self._static_delta(before, after) if structure else None,
                "operation_budget": self.steps}

    def suite_fingerprint(self) -> str:
        return digest(["genomeflux-probes-v1", sorted(
            (p.identity() for p in self.probes), key=lambda p: p["id"])])

    def genome(self, snapshot: list[dict[str, Any]]) -> dict[str, Any]:
        known = sorted((o["probe"], o["outcome"]["fingerprint"]) for o in snapshot
                       if o["_outcome"].known)
        complete = len(known) == len(snapshot)
        return {"fingerprint": digest(["genomeflux-behavior-v1",
                                       self.suite_fingerprint(), known]) if complete else None,
                "known": len(known), "total": len(snapshot), "complete": complete}

    def timeline(self, base: str, target: str, max_commits: int) -> dict[str, Any]:
        if not self.probes:
            raise GenomeError("timeline requires a nonempty probe file")
        start, end = self.store.resolve(base), self.store.resolve(target)
        commits = self.store.history(start, end, max_commits)
        if len(commits) * len(self.probes) > MAX_OBSERVATIONS:
            raise GenomeError("too many probe observations; narrow the range or probe set")
        history = [self.snapshot(commit) for commit in commits]
        tracks = []
        for i, probe in enumerate(self.probes):
            reference = history[0][i]["_outcome"]
            entries = []
            changed_at = restored_at = None
            previous = reference
            for idx, commit in enumerate(commits):
                observation = history[idx][i]
                outcome = observation["_outcome"]
                compared = relation(reference, outcome)
                transition = relation(previous, outcome) if idx else "baseline"
                if compared == "changed" and changed_at is None:
                    changed_at = commit
                if changed_at is not None and compared == "match" and restored_at is None:
                    restored_at = commit
                entries.append({"commit": commit, "relation": compared,
                                "transition_from_previous": transition,
                                "blob": observation["blob"], "outcome": outcome.as_dict()})
                previous = outcome
            # An unknown observation before the first known change makes the true
            # onset uncertain. Never present the earliest observed mismatch as proof.
            gap_before = False
            for entry in entries:
                if entry["commit"] == changed_at:
                    break
                if entry["relation"] == "unknown":
                    gap_before = True
            tracks.append({"probe": probe.content(),
                           "first_observed_change": changed_at,
                           "first_observed_restoration": restored_at,
                           "unknown_before_change_or_end": gap_before,
                           "observations": entries})
        summary = {"probes": len(self.probes), "commits": len(commits),
                   "probes_with_changes": sum(t["first_observed_change"] is not None for t in tracks),
                   "unknown_observations": sum(o["relation"] == "unknown" for t in tracks
                                               for o in t["observations"])}
        return {"schema": SCHEMA, "command": "timeline", "baseline": start,
                "target": end, "summary": summary, "tracks": tracks,
                "probe_suite_fingerprint": self.suite_fingerprint(),
                "genomes": [{"commit": c, **self.genome(s)} for c, s in zip(commits, history)],
                "history_model": "inclusive first-parent path", "operation_budget": self.steps}


def counts(cases: list[dict[str, Any]]) -> dict[str, int]:
    return {status: sum(c["relation"] == status for c in cases)
            for status in ("match", "changed", "unknown")}
