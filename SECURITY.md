# Security

## Reporting vulnerabilities

Please do not post credentials, private website files, or personal information
in an issue. Contact the repository owner privately; if GitHub private
vulnerability reporting is enabled after public launch, use the Security tab.
Provide a synthetic reproducer and affected version. Do not test systems
without their owner's authorization.

## Threat model

The validator is a local static file inspector, not a browser or network scanner.
It does not execute inspected scripts or contact URLs. Run it against an
authorized built-site directory, preferably with read-only source access and
a separate report location. HTML reports escape text from inspected documents.
Do not run on untrusted changing filesystem trees with privileged accounts.
The process can consume CPU and disk I/O on large inputs; HTML has a 10 MiB
per-file limit. Reports include titles, paths, issue messages and fingerprints;
review them before sharing. Dot-prefixed paths are skipped, but this is not
a substitute for separating confidential data from build output.

CI uses read-only repository permissions and commit-pinned actions, and
does not require secrets. The project uses only Python's standard library.
Development preview: no security certification or guaranteed support period.
