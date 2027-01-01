# Web Release Validator v1.0.0

First stable-version build; publication is pending repository owner approval.

## Highlights
- Offline static-site HTML quality, SEO metadata, local link and asset checks.
- Basic language, canonical, alternate language and accessibility heuristics.
- JSON and escaped HTML reports; HTML/asset fingerprint comparisons with
  added, removed, changed, newly flagged, and resolved results.
- CLI regression exit codes for CI integration, with no runtime dependencies.
- English and Japanese guides, MIT license, private reporting guidance,
  and read-only, pinned GitHub Actions configuration.

## Verification
A synthetic multilingual static site verifies successful releases and intentionally
introduced local resource regressions, report generation, and nonzero error exit
codes. An authorized private HTML preview with related assets was also exercised
offline; it was not a complete production build. The private test input and
its reports are intentionally excluded from the repository.

## Scope
This release inspects local UTF-8 static builds only. Remote link reachability,
JavaScript rendering, CSS imports and srcset analysis, and full accessibility
conformance audits are outside its scope. See README.md for details.
