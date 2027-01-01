# Web Release Validator

An offline, dependency-free release audit tool for static HTML websites.

**Status:** v1.0.0 release build. MIT-licensed. Publication and the release tag are pending owner approval.

## Why

A successful deployment does not guarantee that pages, links, images, or language
metadata still work. Web Release Validator checks a built website before deployment
and compares snapshots of successive releases. It is designed for independent
publishers, multilingual sites, and developers who need reproducible local checks.

## Quick start

Requires Python 3.10+; no third-party packages or API keys.

```sh
python3 validator.py audit examples/site --json sample.json --html sample.html
python3 validator.py audit path/to/build --origin https://example.com --json before.json --html before.html
python3 validator.py audit path/to/new-build --origin https://example.com --json after.json
python3 validator.py compare before.json after.json --json changes.json
python3 -m unittest discover -s tests -v
```

Open the HTML report in a browser. Keep reports outside the audited directory.
For a CI job, run the audit command after the static build. Exit codes: 0 means no
errors (warnings may remain), 1 means audit errors or newly introduced comparison
errors, and 2 means invalid input or an I/O failure.

## Checks

- Empty, repeated, or missing titles; missing meta descriptions and page language.
- Main H1 count and duplicate IDs (heuristic quality checks).
- Local links, local anchor fragments (including legacy named anchors), image, script, stylesheet and media source files.
- Missing image alt attributes (empty alt is allowed for decorative images).
- Missing, duplicate, empty, or broken local canonical links.
- Basic hreflang syntax, duplicate languages, and broken local alternate targets.
- Added/removed/changed HTML pages and assets, identified by SHA-256 in report comparisons. Asset comparison requires two reports with asset fingerprints.
- New and resolved issues, ignoring line-number shifts while preserving duplicates.
- Deterministic JSON reports and portable, HTML-escaped HTML issue reports.

## Scope and limitations

The input is an already-built, UTF-8 static site directory. No network requests
are made, so external links and remote assets are not validated. Same-origin
absolute URLs are checked when the correct origin is configured. Directory
indexes and common extensionless .html routes are supported; custom server
rewrites, dynamically rendered content, srcset, nested CSS resources and JavaScript
behavior are not checked. The HTML parser is not a full conformance validator.
The language checks are basic syntax checks, not verification of all BCP 47
subtags or alternate reciprocation. Accessibility findings are limited
heuristics, not certification of WCAG compliance. Asset fingerprints cover non-hidden files in the built directory. Hidden paths are skipped. Very large HTML files are skipped with an error.
The comparison is a reporting aid, not a backup or deployment system.

## Privacy and security

No credentials or telemetry are required; the validator reads local files,
does not execute page scripts, and does not follow symlinks out of the root.
Reports may contain filenames, titles and URLs from the inspected site; review
them before sharing. Never upload production credentials, private source code,
customer data, or unpublished site exports to a public repository.

## Development

See [security policy](SECURITY.md), [release checklist](RELEASE_CHECKLIST.md), [Japanese guide](README.ja.md), [contributing](CONTRIBUTING.md),
and [changelog](CHANGELOG.md). The example website contains fictional content.
