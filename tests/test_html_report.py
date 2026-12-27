import contextlib
import io
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

from examples.make_history import make_history
from genomeflux.cli import main
from genomeflux.engine import Engine, load_probes
from genomeflux.gitstore import GitStore
from genomeflux.html_report import html_report
from genomeflux.model import Probe

PROBES = Path(__file__).resolve().parents[1] / "examples/probes.json"


class InspectHTML(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.scripts = self.records = 0
        self.ids = []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        self.scripts += tag == "script"
        self.records += "data-record" in values
        if "id" in values:
            self.ids.append(values["id"])
        assert not any(key.startswith("on") for key in values), tag


class HtmlReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.repo = Path(cls.temp.name) / "history"
        make_history(cls.repo)
        cls.engine = Engine(GitStore(cls.repo), load_probes(PROBES))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_compare_report(self):
        result = html_report(self.engine.compare("v1", "v3"))
        self.assertIn("Probe comparison", result)
        self.assertIn("Behavioral fingerprints", result)
        self.assertIn("free-shipping-boundary", result)
        self.assertIn('data-status="changed"', result)
        self.assertIn("Structural changes", result)
        self.assertEqual(InspectHTML(result).records, 3)

    def test_timeline_report(self):
        result = html_report(self.engine.timeline("v1", "v5", 10))
        self.assertIn("Behavior across commits", result)
        self.assertIn("First observed restoration", result)
        self.assertIn(self.engine.store.resolve("v5"), result)
        self.assertIn('data-status="changed unknown match"', result)
        inspector = InspectHTML(result)
        self.assertEqual(inspector.records, 3)
        self.assertEqual(len(inspector.ids), len(set(inspector.ids)))

    def test_scan_report(self):
        result = html_report(self.engine.scan("v3"))
        self.assertIn("Structural inventory", result)
        self.assertEqual(InspectHTML(result).records, 2)
        self.assertIn("shipping_cost", result)

    def test_html_escapes_hostile_input_and_output(self):
        payload = '</script><img src=x onerror=alert(1)><script>alert(1)</script>'
        engine = Engine(GitStore(self.repo), [Probe(payload, "pricing.py", "eligible", [payload])])
        report = html_report(engine.compare("v1", "v3"))
        self.assertNotIn("<img src=x", report)
        self.assertIn("&lt;img src=x", report)
        self.assertEqual(InspectHTML(report).scripts, 1)
        self.assertIn("default-src 'none'", report)

    def test_html_cli_file_and_gate(self):
        path = Path(self.temp.name) / "report.html"
        with contextlib.redirect_stdout(io.StringIO()):
            status = main(["compare", "v1", "v3", "--repo", str(self.repo),
                           "--probes", str(PROBES), "--format", "html",
                           "--output", str(path), "--fail-on-change"])
        self.assertEqual(status, 1)
        self.assertTrue(path.read_text().startswith("<!DOCTYPE html>"))
        self.assertEqual(InspectHTML(path.read_text()).records, 3)


if __name__ == "__main__":
    unittest.main()
