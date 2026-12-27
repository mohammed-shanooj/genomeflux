import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from examples.make_history import make_history
from genomeflux.cli import main
from genomeflux.engine import Engine, load_probes
from genomeflux.gitstore import GitStore
from genomeflux.model import GenomeError
from genomeflux.report import markdown_report

PROBES = Path(__file__).resolve().parents[1] / "examples" / "probes.json"


class IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name) / "repo"
        make_history(cls.root)
        cls.probes = load_probes(PROBES)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def engine(self):
        return Engine(GitStore(self.root), self.probes)

    def test_refactor_is_observed_match(self):
        report = self.engine().compare("v1", "v2")
        self.assertEqual(report["summary"], {"match": 3, "changed": 0, "unknown": 0})
        self.assertEqual(report["structure"]["changes"][0]["status"], "ast_changed")

    def test_regression_with_reproducible_input(self):
        report = self.engine().compare("v2", "v3")
        self.assertEqual(report["summary"], {"match": 2, "changed": 1, "unknown": 0})
        evidence = report["cases"][0]
        self.assertEqual(evidence["probe"]["args"], [50])
        self.assertEqual(evidence["before"]["outcome"]["value"], 0)
        self.assertEqual(evidence["after"]["outcome"]["value"], 5)

    def test_unmodeled_revision_is_unknown(self):
        report = self.engine().compare("v1", "v4")
        self.assertEqual(report["summary"], {"match": 1, "changed": 0, "unknown": 2})

    def test_timeline_finds_change_and_restoration(self):
        engine = self.engine()
        data = engine.timeline("v1", "v5", 10)
        boundary, paid, eligible = data["tracks"]
        self.assertEqual(data["summary"]["commits"], 5)
        self.assertEqual([t["relation"] for t in boundary["observations"]],
                         ["match", "match", "changed", "unknown", "match"])
        self.assertEqual(boundary["first_observed_change"], engine.store.resolve("v3"))
        self.assertEqual(boundary["first_observed_restoration"], engine.store.resolve("v5"))
        self.assertEqual(paid["first_observed_change"], None)
        self.assertEqual(eligible["first_observed_change"], None)
        self.assertIn("First observed restoration", markdown_report(data))

    def test_aggregate_genome_digests_and_partial_coverage(self):
        engine = self.engine()
        stable = engine.compare("v1", "v2")
        self.assertEqual(stable["baseline_genome"]["fingerprint"], stable["target_genome"]["fingerprint"])
        changed = engine.compare("v1", "v3", structure=False)
        self.assertNotEqual(changed["baseline_genome"]["fingerprint"], changed["target_genome"]["fingerprint"])
        self.assertIsNone(changed["structure"])
        self.assertIn("Skipped by request", markdown_report(changed))
        incomplete = engine.compare("v1", "v4")
        self.assertIsNone(incomplete["target_genome"]["fingerprint"])
        self.assertEqual(incomplete["target_genome"]["known"], 1)

    def test_same_blob_cached_across_commits(self):
        engine = self.engine()
        engine.timeline("v1", "v5", 10)
        self.assertEqual(len(engine._observations), 12)  # v5 shares v2's blob

    def test_scan_and_first_parent_limit(self):
        engine = self.engine()
        self.assertEqual(len(engine.scan("v1")["symbols"]), 2)
        with self.assertRaises(GenomeError):
            engine.timeline("v1", "v5", 3)
        with self.assertRaises(GenomeError):
            engine.timeline("v5", "v1", 10)

    def test_working_tree_untouched(self):
        file = self.root / "pricing.py"
        original = file.read_bytes()
        try:
            file.write_text("# unsaved experiment", encoding="utf-8")
            engine = self.engine()
            self.assertEqual(engine.compare("v1", "HEAD")["summary"]["match"], 3)
            self.assertEqual(file.read_text(), "# unsaved experiment")
            self.assertEqual(engine.store.resolve("HEAD"), engine.store.resolve("v5"))
        finally:
            file.write_bytes(original)

    def test_cli_exit_codes_and_valid_json(self):
        common = ["--repo", str(self.root), "--probes", str(PROBES), "--format", "json"]
        with contextlib.redirect_stdout(io.StringIO()) as stdout:
            self.assertEqual(main(["compare", "v1", "v3", *common, "--fail-on-change"]), 1)
        self.assertEqual(json.loads(stdout.getvalue())["summary"]["changed"], 1)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["compare", "v1", "v4", *common, "--fail-on-unknown"]), 3)
            self.assertEqual(main(["compare", "v1", "v2", *common, "--fail-on-change"]), 0)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(["compare", "bad-ref", "v2", *common]), 2)

    def test_probe_validation(self):
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.json"
            for data in (
                '{"probes":[]}',
                '{"probes":[{"id":"a","path":"../a.py","function":"f"}]}',
                '{"probes":[{"id":"a","path":"a.py","function":"f","args":[NaN]}]}',
                '{"probes":[{"id":"a","id":"b","path":"a.py","function":"f"}]}',
                '{"probes":[{"id":"a","path":"a.py","function":"f","kwargs":{"bad-key":1}}]}',
            ):
                bad.write_text(data)
                with self.assertRaises(GenomeError):
                    load_probes(bad)


if __name__ == "__main__":
    unittest.main()
