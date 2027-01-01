# Release checklist — 1.0.0-rc.1

Before any public launch:
- [x] Implement local HTML/asset checks and comparison reports.
- [x] Add reproducible test fixtures and unit tests.
- [x] Add MIT license text and contribution/security documentation.
- [x] Configure read-only CI with pinned actions.
- [ ] Confirm CI succeeds on every configured Python version in this clean repository (same RC previously passed Python 3.10–3.13).
- [ ] Verify current source and all new repository commits contain no personal email or credentials. Original development repository remains private and its history is not imported.
- [x] Owner enables GitHub private commit email and blocks exposing pushes (verified).
- [x] Owner approves a separate clean release repository; original history is preserved privately.
- [ ] Confirm license/copyright attribution with owner before public distribution.
- [ ] Review actual RC behavior using real, authorized static builds.
- [ ] Owner approves public visibility.
- [ ] Tag and publish stable release after all required checks pass.

No production website code, credentials or content are needed for this project.
This repository remains private until release approval.
