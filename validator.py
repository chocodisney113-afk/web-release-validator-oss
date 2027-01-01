"""Offline static website release checks. Python 3.10+, standard library only."""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import posixpath
import re
from urllib.parse import unquote, urljoin, urlsplit

VERSION = "1.0.0"
MAX_HTML_BYTES = 10 * 1024 * 1024


class Page(HTMLParser):
    def __init__(self, source: str):
        super().__init__(convert_charrefs=True)
        self.title_parts = []
        self.title_count = 0
        self.in_title = False
        self.lang = ""
        self.meta = {}
        self.h1 = 0
        self.ids = []
        self.named_anchors = []
        self.links = []
        self.images = []
        self.resources = []
        self.canonicals = []
        self.alternates = []
        self.base = None
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        line = self.getpos()[0]
        if a.get("id"):
            self.ids.append(a["id"])
        if tag == "html":
            self.lang = a.get("lang", "").strip()
        if tag == "title":
            self.title_count += 1
            self.in_title = True
        if tag == "h1":
            self.h1 += 1
        if tag == "meta":
            self.meta[a.get("name", "").lower()] = a.get("content", "")
        if tag == "a" and a.get("name"):
            self.named_anchors.append(a["name"])
        if tag == "a" and "href" in a:
            self.links.append((a["href"], line))
        if tag == "img":
            self.images.append((a, line))
        if tag == "base" and self.base is None and a.get("href"):
            self.base = a["href"]
        if tag == "script" and a.get("src"):
            self.resources.append(("script", a["src"], line))
        if tag == "source" and a.get("src"):
            self.resources.append(("media", a["src"], line))
        if tag in {"video", "audio"} and a.get("src"):
            self.resources.append(("media", a["src"], line))
        if tag == "video" and a.get("poster"):
            self.resources.append(("image", a["poster"], line))
        if tag == "link":
            rel = a.get("rel", "").lower().split()
            if "stylesheet" in rel:
                self.resources.append(("stylesheet", a.get("href", ""), line))
            if "canonical" in rel:
                self.canonicals.append((a.get("href", ""), line))
            if "alternate" in rel and "hreflang" in a:
                self.alternates.append((a["hreflang"], a.get("href", ""), line))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title_parts.append(data)

    @property
    def title(self):
        return " ".join("".join(self.title_parts).split())


def audit(root: Path, origin: str = "https://release.example") -> dict:
    root = root.resolve()
    if not root.is_dir():
        raise ValueError("Site root must be an existing directory")
    parsed_origin = urlsplit(origin)
    if (parsed_origin.scheme not in {"http", "https"} or not parsed_origin.netloc
            or parsed_origin.path not in {"", "/"} or parsed_origin.query
            or parsed_origin.fragment or parsed_origin.username):
        raise ValueError("--origin must be an HTTP(S) origin without path or credentials")
    origin = origin.rstrip("/")
    issues, pages, inventory, assets = [], {}, {}, {}
    doc = {}

    def add(file, code, message, severity="warning", line=0):
        issues.append(dict(file=file, code=code, severity=severity, line=line, message=message))

    # Never follow symlinks outside the release directory, or read non-HTML assets.
    for p in sorted(root.rglob("*")):
        if any(part.startswith(".") for part in p.relative_to(root).parts):
            continue
        if not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(root):
            continue
        rel = p.relative_to(root).as_posix()
        inventory[rel] = p
        if p.suffix.lower() not in {".html", ".htm"}:
            try:
                digest = sha256()
                with p.open("rb") as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        digest.update(chunk)
                assets[rel] = {"sha256": digest.hexdigest()}
            except OSError:
                add(rel, "asset-unreadable", "Could not read asset", "error")
            continue
        if p.stat().st_size > MAX_HTML_BYTES:
            add(rel, "html-too-large", "HTML exceeds 10 MiB; skipped", "error")
            continue
        try:
            raw = p.read_bytes()
            page = Page(raw.decode("utf-8-sig"))
        except (UnicodeError, OSError, ValueError) as exc:
            add(rel, "html-unreadable", type(exc).__name__, "error")
            continue
        doc[rel] = page
        pages[rel] = {"sha256": sha256(raw).hexdigest(), "title": page.title}

    if not doc:
        add(".", "no-pages", "No readable HTML pages found", "error")

    def check_url(file, page, target, line, kind):
        target = target.strip()
        if not target:
            if kind != "link":
                add(file, f"empty-{kind}", f"Empty {kind} URL", "error", line)
            return
        try:
            base = origin + "/" + file
            if page.base:
                base = urljoin(base, page.base)
            u = urlsplit(urljoin(base, target))
        except ValueError:
            add(file, "invalid-url", f"Invalid {kind} URL: {target}", "error", line)
            return
        if u.scheme not in {"http", "https"}:
            return
        # External resources are never requested; this tool is offline.
        if (u.scheme, u.netloc.lower()) != (parsed_origin.scheme, parsed_origin.netloc.lower()):
            return
        path = posixpath.normpath("/" + unquote(u.path).lstrip("/")).lstrip("/")
        candidates = [path, path.rstrip("/") + "/index.html"] if path else ["index.html"]
        if path and not posixpath.splitext(path)[1]:
            candidates.append(path + ".html")
        found = next((c for c in candidates if c in inventory), None)
        if found is None:
            add(file, "broken-" + kind, f"Local target missing: {target}", "error", line)
        elif u.fragment and found in doc and unquote(u.fragment) not in doc[found].ids + doc[found].named_anchors:
            add(file, "broken-anchor", f"Anchor missing: {target}", "error", line)

    titles = Counter(p.title.casefold() for p in doc.values() if p.title)
    for file, page in doc.items():
        if not page.title:
            add(file, "missing-title", "Missing or empty title", "error")
        if page.title_count > 1:
            add(file, "multiple-titles", "Multiple title elements")
        if page.title and titles[page.title.casefold()] > 1:
            add(file, "duplicate-title", f"Title reused: {page.title}")
        if not page.meta.get("description", "").strip():
            add(file, "missing-description", "Missing meta description")
        if not page.lang:
            add(file, "missing-lang", "Missing html lang attribute")
        if page.h1 != 1:
            add(file, "h1-count", f"Expected one main H1; found {page.h1}")
        if not page.canonicals:
            add(file, "missing-canonical", "No canonical URL")
        if len(page.canonicals) > 1:
            add(file, "multiple-canonicals", "Multiple canonical URLs")
        for id_, count in Counter(page.ids).items():
            if count > 1:
                add(file, "duplicate-id", f"Duplicate ID: {id_}")
        for target, line in page.links:
            check_url(file, page, target, line, "link")
        for attrs, line in page.images:
            if "alt" not in attrs:
                add(file, "missing-alt", "Image lacks alt attribute", "warning", line)
            check_url(file, page, attrs.get("src", ""), line, "image")
        for kind, target, line in page.resources:
            check_url(file, page, target, line, kind)
        for target, line in page.canonicals:
            check_url(file, page, target, line, "canonical")
        languages = Counter()
        for lang, target, line in page.alternates:
            languages[lang.lower()] += 1
            if not re.fullmatch(r"(?:[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*|x-default)", lang):
                add(file, "invalid-hreflang", f"Unrecognized hreflang syntax: {lang}", "warning", line)
            check_url(file, page, target, line, "hreflang")
        for lang, count in languages.items():
            if count > 1:
                add(file, "duplicate-hreflang", f"Repeated alternate language: {lang}")
    issues.sort(key=lambda i: (i["file"], i["line"], i["code"], i["message"]))
    counts = Counter(i["severity"] for i in issues)
    return {"schema": 1, "version": VERSION, "origin": origin, "pages": pages, "assets": assets,
            "summary": {"pages": len(pages), "errors": counts["error"], "warnings": counts["warning"]},
            "issues": issues}


def compare(before: dict, after: dict) -> dict:
    if before.get("schema") != 1 or after.get("schema") != 1:
        raise ValueError("Unsupported report schema")
    if before.get("origin") != after.get("origin"):
        raise ValueError("Reports must use the same origin")
    old, new = before["pages"], after["pages"]
    old_assets, new_assets = before.get("assets"), after.get("assets")
    def key(i):
        return (i["file"], i["code"], i["severity"], i["message"])
    a, b = Counter(map(key, before["issues"])), Counter(map(key, after["issues"]))
    def delta(c):
        return [dict(file=k[0], code=k[1], severity=k[2], message=k[3], count=n)
                for k, n in sorted(c.items())]
    result = {"added_pages": sorted(new.keys() - old.keys()),
            "removed_pages": sorted(old.keys() - new.keys()),
            "changed_pages": sorted(k for k in old.keys() & new.keys() if old[k]["sha256"] != new[k]["sha256"]),
            "new_issues": delta(b - a), "resolved_issues": delta(a - b)}
    if old_assets is not None and new_assets is not None:
        result.update(added_assets=sorted(new_assets.keys() - old_assets.keys()),
                      removed_assets=sorted(old_assets.keys() - new_assets.keys()),
                      changed_assets=sorted(k for k in old_assets.keys() & new_assets.keys()
                                            if old_assets[k]["sha256"] != new_assets[k]["sha256"]))
    else:
        result["asset_comparison"] = "Unavailable: both reports must include asset fingerprints"
    return result


def render_html(report: dict) -> str:
    rows = []
    for i in report["issues"]:
        cells = [i["severity"], i["file"], str(i["line"]), i["code"], i["message"]]
        rows.append("<tr>" + "".join(f"<td>{escape(c)}</td>" for c in cells) + "</tr>")
    s = report["summary"]
    return ('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            '<title>Web Release Validator</title><style>body{font:16px system-ui;margin:5vw;color:#162536}'
            'table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #ccc;padding:10px;text-align:left;overflow-wrap:anywhere}'
            'th{background:#e9eef5} .stats{font-size:1.25rem} .scroll{overflow-x:auto}</style>'
            '<h1>Web Release Validator</h1><p class="stats">'
            f'{s["pages"]} pages · {s["errors"]} errors · {s["warnings"]} warnings</p>'
            '<div class="scroll"><table><thead><tr><th>Severity</th><th>File</th><th>Line</th><th>Check</th><th>Message</th>'
            '</tr></thead><tbody>' + "".join(rows) + '</tbody></table></div></html>')


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("audit", help="Audit a built static site")
    run.add_argument("site", type=Path)
    run.add_argument("--origin", default="https://release.example")
    run.add_argument("--json", type=Path)
    run.add_argument("--html", type=Path)
    diff = sub.add_parser("compare", help="Compare two audit JSON reports")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    diff.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "audit":
            # Reports must be outside the site so they cannot be audited as content.
            for output in (args.json, args.html):
                if output and output.resolve().is_relative_to(args.site.resolve()):
                    raise ValueError("Write reports outside the site directory")
            if args.json and args.html and args.json.resolve() == args.html.resolve():
                raise ValueError("JSON and HTML outputs must differ")
            report = audit(args.site, args.origin)
            if args.html:
                args.html.write_text(render_html(report), encoding="utf-8")
            rc = int(report["summary"]["errors"] > 0)
        else:
            if args.json and args.json.resolve() in {args.before.resolve(), args.after.resolve()}:
                raise ValueError("Comparison output must not overwrite input reports")
            report = compare(*(json.loads(p.read_text(encoding="utf-8")) for p in (args.before, args.after)))
            rc = int(any(i["severity"] == "error" for i in report["new_issues"]))
        result = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.json:
            args.json.write_text(result, encoding="utf-8")
        else:
            print(result, end="")
        return rc
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(2, f"Error: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
