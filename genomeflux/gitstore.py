"""Read tracked blobs directly from Git, without switching branches or running hooks."""

from __future__ import annotations

import io
import os
import subprocess
import tempfile
import tokenize
from dataclasses import dataclass
from pathlib import Path

from .model import GenomeError

MAX_SOURCE_BYTES = 128 * 1024
MAX_FILES = 1000
MAX_TREE_BYTES = 16 * 1024 * 1024


@dataclass(frozen=True)
class Blob:
    oid: str
    mode: str
    path: str


class GitStore:
    def __init__(self, root: Path | str):
        self.root = Path(root).resolve()
        # Git's repository-local variables override -C, including inside hooks.
        self._env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        self._env.update(GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0",
                         GIT_NO_REPLACE_OBJECTS="1", GIT_LITERAL_PATHSPECS="1")
        if self.run("rev-parse", "--git-dir").strip() == b"":
            raise GenomeError("not a Git repository")
        self._tree_key = None
        self._tree: dict[str, Blob] = {}
        self._sources: dict[str, str] = {}

    def run(self, *args: str, output=None) -> bytes:
        try:
            proc = subprocess.run(
                ["git", "-C", str(self.root), *args], check=False,
                stdout=output if output is not None else subprocess.PIPE, stderr=subprocess.PIPE, timeout=30,
                env=self._env,
            )
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            raise GenomeError(f"cannot run Git: {exc}") from exc
        if proc.returncode:
            raise GenomeError(proc.stderr.decode("utf-8", "replace").strip()
                              or "Git command failed")
        return proc.stdout or b""

    def resolve(self, ref: str) -> str:
        if not ref or "\x00" in ref:
            raise GenomeError("invalid Git revision")
        return self.run("rev-parse", "--verify", "--end-of-options",
                        f"{ref}^{{commit}}").decode("ascii").strip()

    def tree(self, commit: str, paths: tuple[str, ...] = ()) -> dict[str, Blob]:
        key = (commit, paths)
        if key == self._tree_key:
            return self._tree

        # Spool Git output to disk so communicate() never buffers a whole
        # unbounded listing. Keep the subprocess timeout and reject partial data.
        try:
            with tempfile.TemporaryFile() as listing:
                self.run("ls-tree", "--full-tree", "-r", "-z", commit, "--", *paths,
                         output=listing)
                if listing.tell() > MAX_TREE_BYTES:
                    raise GenomeError(f"Git tree listing exceeds {MAX_TREE_BYTES} bytes")
                listing.seek(0)
                data = listing.read(MAX_TREE_BYTES)
        except OSError as exc:
            raise GenomeError(f"cannot read Git tree: {exc}") from exc

        result = {}
        start = 0
        while start < len(data):
            end = data.find(b"\0", start)
            if end < 0:
                raise GenomeError("incomplete Git tree listing")
            entry = data[start:end]
            start = end + 1
            if not entry.endswith(b".py"):
                continue
            metadata, path = entry.split(b"\t", 1)
            mode, kind, oid = metadata.decode("ascii").split(" ")
            name = path.decode("utf-8", "surrogateescape")
            if paths and name not in paths:
                continue
            if kind == "blob" and mode in {"100644", "100755"}:
                if not paths and len(result) >= MAX_FILES:
                    raise GenomeError(f"static scan supports at most {MAX_FILES} Python files per revision")
                result[name] = Blob(oid, mode, name)
        self._tree_key, self._tree = key, result
        return result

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
            if len(self._sources) >= 32:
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
