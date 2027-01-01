"""End-to-end release scenarios using a deliberately synthetic static site."""
import json
from pathlib import Path
import tempfile
import unittest

from validator import audit, compare, main, render_html


def page(title, language, canonical, body, alternate=""):
    return (
        f'<!doctype html><html lang="{language}"><head><meta charset="utf-8">'
        f'<title>{title}</title><meta name="description" content="Demo page">'
        f'<link rel="canonical" href="{canonical}">{alternate}'
        '<link rel="stylesheet" href="/assets/site.css"></head>'
        f'<body><h1>{title}</h1>{body}</body></html>'
    )


class ReleaseFlow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.site = self.root / "build"
        self.site.mkdir()
        self.write("index.html", page("Home", "en", "/", '<a href="/ja/#about">Japanese</a><img src="/assets/logo.svg" alt="Demo">', '<link rel="alternate" hreflang="ja" href="/ja/">'))
        self.write("ja/index.html", page("ホーム", "ja", "/ja/", '<a href="/#legacy">English</a><section id="about">紹介</section>', '<link rel="alternate" hreflang="en" href="/">'))
        self.write("assets/site.css", "body {color: #123;}")
        self.write("assets/logo.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"></svg>')
        self.write("index.html", (self.site / "index.html").read_text().replace("</body>", '<a name="legacy"></a></body>'))

    def write(self, rel, text):
        p = self.site / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def test_multilingual_release_is_clean(self):
        report = audit(self.site)
        self.assertEqual(report["summary"], {"pages": 2, "errors": 0, "warnings": 0})
        self.assertEqual(len(report["assets"]), 2)

    def test_release_regression_and_recovery(self):
        before = audit(self.site)
        (self.site / "assets/logo.svg").unlink()
        self.write("assets/site.css", "body {color: red;}")
        after = audit(self.site)
        delta = compare(before, after)
        self.assertEqual(delta["removed_assets"], ["assets/logo.svg"])
        self.assertEqual(delta["changed_assets"], ["assets/site.css"])
        self.assertEqual(delta["new_issues"][0]["code"], "broken-image")
        self.write("assets/logo.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"></svg>')
        self.assertEqual(compare(after, audit(self.site))["resolved_issues"][0]["code"], "broken-image")

    def test_cli_reports_and_regression_exit_code(self):
        before, after, diff, html = (self.root / n for n in ("before.json", "after.json", "diff.json", "report.html"))
        self.assertEqual(main(["audit", str(self.site), "--json", str(before), "--html", str(html)]), 0)
        self.assertIn("2 pages", html.read_text())
        (self.site / "assets/logo.svg").unlink()
        self.assertEqual(main(["audit", str(self.site), "--json", str(after)]), 1)
        self.assertEqual(main(["compare", str(before), str(after), "--json", str(diff)]), 1)
        self.assertEqual(json.loads(diff.read_text())["new_issues"][0]["severity"], "error")

    def test_report_comparison_rejects_different_origins(self):
        with self.assertRaises(ValueError):
            compare(audit(self.site), audit(self.site, "https://other.example"))

    def test_repeated_issue_counts_are_preserved(self):
        before = audit(self.site)
        self.write("extra.html", page("Extra", "en", "/extra.html", '<a href="/lost">A</a><a href="/lost">B</a>'))
        result = compare(before, audit(self.site))
        self.assertEqual(result["new_issues"][0]["count"], 2)

    def test_html_report_escapes_hostile_filename_and_url(self):
        self.write("unsafe.html", page("Unsafe", "en", "/unsafe.html", '<a href="&lt;img src=x onerror=alert(1)&gt;">Broken</a>'))
        report = render_html(audit(self.site))
        self.assertIn("&lt;img", report)
        self.assertNotIn("<img src=x", report)


if __name__ == "__main__":
    unittest.main()
