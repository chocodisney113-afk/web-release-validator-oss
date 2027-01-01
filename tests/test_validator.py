import json
import tempfile
import unittest
from pathlib import Path
from validator import audit, compare, main, render_html

GOOD = """<!doctype html><html lang="en"><head><title>Home</title>
<meta name="description" content="Example"><link rel="canonical" href="/"></head>
<body><h1>Home</h1><div id="ok"></div>{}</body></html>"""

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "site"
        self.root.mkdir()

    def write(self, html, name="index.html"):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(html, encoding="utf-8")

    def codes(self):
        return {i["code"] for i in audit(self.root)["issues"]}

    def test_clean(self):
        self.write(GOOD.format('<a href="#ok">Good</a>'))
        self.assertEqual(audit(self.root)["summary"], {"pages": 1, "errors": 0, "warnings": 0})

    def test_broken_targets(self):
        self.write(GOOD.format('<a href="/missing">A</a><a href="#missing">B</a><img src="gone.png">'))
        self.assertTrue({"broken-link", "broken-anchor", "broken-image", "missing-alt"} <= self.codes())

    def test_directory_and_percent_encoding(self):
        self.write(GOOD.format('<a href="/a%20b/#ok">A</a>'))
        self.write(GOOD.replace("Home", "Sub").format(""), "a b/index.html")
        self.assertEqual(audit(self.root)["summary"]["errors"], 0)

    def test_external_not_checked(self):
        self.write(GOOD.format('<a href="https://example.org/missing">External</a>'))
        self.assertNotIn("broken-link", self.codes())

    def test_metadata(self):
        self.write('<html><img src="x"><h1>A</h1><h1>B</h1></html>')
        self.assertTrue({"missing-title", "missing-description", "missing-lang", "h1-count", "missing-canonical"} <= self.codes())

    def test_hreflang(self):
        self.write(GOOD.format('<link rel="alternate" hreflang="bad tag" href="/missing">'))
        self.assertTrue({"invalid-hreflang", "broken-hreflang"} <= self.codes())

    def test_duplicate(self):
        self.write(GOOD.format('<div id="ok"></div>'))
        self.write(GOOD.format(""), "second.html")
        self.assertTrue({"duplicate-id", "duplicate-title"} <= self.codes())

    def test_compare(self):
        self.write(GOOD.format('<a href="missing.html">X</a>'))
        before = audit(self.root)
        self.write(GOOD.format(""))
        self.write(GOOD.replace("Home", "Next").format(""), "next.html")
        result = compare(before, audit(self.root))
        self.assertEqual(result["changed_pages"], ["index.html"])
        self.assertEqual(result["added_pages"], ["next.html"])
        self.assertEqual(result["resolved_issues"][0]["code"], "broken-link")

    def test_escape(self):
        self.write(GOOD.format('<a href="&lt;script&gt;">Bad</a>'))
        report = render_html(audit(self.root))
        self.assertIn("&lt;script&gt;", report)
        self.assertNotIn("<script>", report)

    def test_cli(self):
        self.write(GOOD.format('<a href="/missing">X</a>'))
        out = self.root.parent / "report.json"
        self.assertEqual(main(["audit", str(self.root), "--json", str(out)]), 1)
        self.assertEqual(json.loads(out.read_text())["summary"]["errors"], 1)

    def test_empty(self):
        self.assertIn("no-pages", self.codes())

    def test_symlink(self):
        outside = self.root.parent / "outside.html"
        outside.write_text(GOOD.format(""))
        (self.root / "outside.html").symlink_to(outside)
        self.assertEqual(audit(self.root)["summary"]["pages"], 0)

    def test_local_resources(self):
        self.write(GOOD.format('<script src="/missing.js"></script><link rel="stylesheet" href="/missing.css"><video poster="/missing.jpg" src="/missing.mp4"></video>'))
        self.assertTrue({"broken-script", "broken-stylesheet", "broken-image", "broken-media"} <= self.codes())

    def test_asset_diff(self):
        self.write(GOOD.format(""))
        asset = self.root / "style.css"
        asset.write_text("body {}")
        before = audit(self.root)
        asset.write_text("body { color: red }")
        (self.root / ".env").write_text("SYNTHETIC_PRIVATE_EXAMPLE=1")
        after = audit(self.root)
        self.assertEqual(compare(before, after)["changed_assets"], ["style.css"])
        self.assertNotIn(".env", after["assets"])

    def test_legacy_report(self):
        self.write(GOOD.format(""))
        before = audit(self.root)
        del before["assets"]
        self.assertIn("asset_comparison", compare(before, audit(self.root)))

    def test_report_inside_site_is_blocked(self):
        self.write(GOOD.format(""))
        with self.assertRaises(SystemExit) as exc:
            main(["audit", str(self.root), "--json", str(self.root / "report.json")])
        self.assertEqual(exc.exception.code, 2)
        self.assertFalse((self.root / "report.json").exists())

    def test_compare_does_not_overwrite_input(self):
        self.write(GOOD.format(""))
        a = self.root.parent / "a.json"
        b = self.root.parent / "b.json"
        a.write_text(json.dumps(audit(self.root)))
        b.write_text(a.read_text())
        old = a.read_text()
        with self.assertRaises(SystemExit) as exc:
            main(["compare", str(a), str(b), "--json", str(a)])
        self.assertEqual(exc.exception.code, 2)
        self.assertEqual(a.read_text(), old)

    def test_base(self):
        self.write(GOOD.format('<base href="/sub/"><a href="page.html">X</a>'))
        self.write(GOOD.replace("Home", "Sub").format(""), "sub/page.html")
        self.assertNotIn("broken-link", self.codes())

if __name__ == "__main__":
    unittest.main()
