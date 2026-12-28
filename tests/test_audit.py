import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from examples.make_history import BASE, make_history
from genomeflux.engine import Engine, load_probes
from genomeflux.gitstore import GitStore
from genomeflux.model import GenomeError


class AuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name) / "fixture"
        make_history(cls.root)
        cls.probes = load_probes(Path(__file__).resolve().parents[1] / "examples/probes.json")
        (cls.root / "pricing.py").write_text(BASE + "\ndef bad(x, x):\n    return x\n")
        (cls.root / "extra.py").write_text("pass\n")
        git = ["git", "-C", str(cls.root)]
        subprocess.run([*git, "add", "."], check=True)
        subprocess.run([*git, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                        "-c", "commit.gpgsign=false", "commit", "-qm", "Invalid module"], check=True)

    def test_compiler_error_blocks_all_evidence_for_module(self):
        engine = Engine(GitStore(self.root), self.probes)
        result = engine.compare("v1", "HEAD")
        self.assertEqual(result["summary"]["unknown"], 3)
        self.assertIsNone(result["target_genome"]["fingerprint"])
        self.assertEqual(result["structure"]["skipped_paths"], ["pricing.py"])
        self.assertEqual(engine.timeline("v5", "HEAD", 2)["summary"]["unknown_observations"], 3)

    def test_repository_selection_ignores_inherited_git_environment(self):
        with tempfile.TemporaryDirectory() as td:
            subprocess.run(["git", "init", "-q", td], check=True)
            expected = GitStore(self.root).resolve("HEAD")
            with patch.dict(os.environ, GIT_DIR=str(Path(td) / ".git"), GIT_WORK_TREE=td,
                            GIT_OBJECT_DIRECTORY=td, GIT_COMMON_DIR=td):
                self.assertEqual(GitStore(self.root).resolve("HEAD"), expected)

    def test_probe_lookup_independent_of_static_file_limit(self):
        engine = Engine(GitStore(self.root), self.probes)
        with patch("genomeflux.gitstore.MAX_FILES", 1):
            with self.assertRaisesRegex(GenomeError, "at most 1"):
                engine.scan("HEAD")
            self.assertEqual(engine.compare("v1", "HEAD", structure=False)["summary"]["unknown"], 3)

    def test_tree_output_limit_fails_without_partial_results(self):
        store = GitStore(self.root)
        with patch("genomeflux.gitstore.MAX_TREE_BYTES", 10):
            with self.assertRaisesRegex(GenomeError, "tree"):
                store.tree(store.resolve("HEAD"))
        self.assertEqual(len(store.tree(store.resolve("HEAD"))), 2)
