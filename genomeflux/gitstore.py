"""Read tracked blobs directly from Git, without switching branches or running hooks."""

from __future__ import annotations

import io
import os
import subprocess
import tokenize
from dataclasses import dataclass
from pathlib import Path

from .model import GenomeError

MAX_SOURCE_BYTES = 128 * 1024
MAX_FILES = 1000


@dataclass(frozen=True)
class Blob:
    oid: str
    mode: str
    path: str


class GitStore:
    def __init__(self, root: Path | str):
        self.root = Path(root).resolve()
        self._env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0",
                         GIT_NO_REPLACE_OBJECTS="1")
        if self.run("rev-parse", "--git-dir").strip() == b"":
            raise GenomeError("not a Git repository")
        self._trees: dict[str, dict[str, Blob]] = {}
        self._sources: dict[str, str] = {}

    def run(self, *args: str) -> bytes:
        try:
            proc = subprocess.run(
                ["git", "-C", str(self.root), *args], check=False,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30,
                env=self._env,
            )
        except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
            raise GenomeError(f"Git unavailable or timed out: {exc}") from exc
        if proc.returncode:
            raise GenomeError(proc.stderr.decode("utf-8", "replace").strip()
                              or "Git command failed")
        return proc.stdout

    def resolve(self, ref: str) -> str:
        if not ref or "\x00" in ref:
            raise GenomeError("invalid Git revision")
        return self.run("rev-parse", "--verify", "--end-of-options",
                        f"{ref}^{{commit}}").decode("ascii").strip()

    def tree(self, commit: str) -> dict[str, Blob]:
        if commit not in self._trees:
            result = {}
            for entry in self.run("ls-tree", "-r", "-z", commit).split(b"\0"):
                if not entry:
                    continue
                metadata, path = entry.split(b"\t", 1)
                mode, kind, oid = metadata.decode("ascii").split(" ")
                name = path.decode("utf-8", "surrogateescape")
                if kind == "blob" and mode in {"100644", "100755"} and name.endswith(".py"):
                    result[name] = Blob(oid, mode, name)
            self._trees[commit] = result
        return self._trees[commit]

    def source(self, blob: Blob) -> str:
        if blob.oid not in self._sources:
            size = int(self.run("cat-file", "-s", blob.oid).strip())
            if size > MAX_SOURCE_BYTES:
                raise GenomeError(f"source exceeds {MAX_SOURCE_BYTES} bytes: {blob.path}")
            raw = self.run("cat-file", "blob", blob.oid)
            try:
                encoding, _ = tokenize.detect_encoding(io.BytesIO(raw).readline)
                result = raw.decode(encoding)
            except (UnicodeError, SyntaxError, LookupError) as exc:
                raise GenomeError(f"cannot decode source: {blob.path}") from exc
            if len(self._sources) >= 256:
                self._sources.clear()
            self._sources[blob.oid] = result
        return self._sources[blob.oid]

    def history(self, baseline: str, target: str, max_commits: int) -> list[str]:
        """Return an inclusive, bounded first-parent path in chronological order."""
        reverse_path = self.run("rev-list", "--first-parent",
                                f"--max-count={max_commits + 1}", target
                                ).decode("ascii").splitlines()
        if baseline not in reverse_path:
            raise GenomeError(
                "baseline is not on the target's first-parent path within "
                f"{max_commits} commits; choose a narrower range or raise --max-commits"
            )
        path = list(reversed(reverse_path[:reverse_path.index(baseline) + 1]))
        if len(path) > max_commits:
            raise GenomeError("commit limit exceeded")
        return path
