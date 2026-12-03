# Development journal

2026-12-02 • Phase 2 • 15% estimated
- [x] Phase 0. Inspected empty workspace and agreed single presenter, uploads, guided viva, offline verification plus live Sigstore signing.
- [x] Phase 1. FastAPI, templates and JavaScript, independent developer trust store, SQLite state and real CI-signed fixtures.
- [ ] Phases 2–9. Scaffold, checksum, signatures, Sigstore, Merkle explorer, interface, tests and documentation.
- External dependency: repository workflow identity and authorized run for final signed fixtures.

Phase 2 scaffold and sample artifacts prepared. Phases 3 and 4 implemented in lab.py with independent trust inputs and transactional scenario snapshots. Syntax check passed. Scenario and integration tests pending.

## 2026-12-02 delivery checkpoint

Estimated completion: 85%. Current phase: final demonstration and acceptance.

- [x] Phases 2–4. Local scaffold, sample programs, hash engine, registered-key signatures, six safe distribution presets and reset. Automated tests confirm matching substituted checksums, rejected alternate signatures, pinned-key substitution resistance, replay and a valid compromised-key signature.
- [ ] Phase 5. Real Cosign interface, fixture-signing workflow, trust preparation and negative-case acceptance script implemented. Missing an authorized workflow run, genuine bundles, prepared public trust material and local Cosign installation. Public live signing and offline CI verification remain unverified.
- [x] Phase 6. Educational four-leaf Merkle explorer. DOM checks exercised all four genuine and altered paths.
- [x] Phase 7. Presenter interface, guided mode, report comparison, artifact downloads, local upload, reset and history integrated.
- [ ] Phase 8. Core/API tests pass. Browser walkthrough is implemented but Chromium and loopback sockets are restricted in the development sandbox. No end-to-end browser result available here.
- [x] Phase 9 documentation. README, beginner guide, architecture, contribution guide and fixture instructions added.
- [ ] Final end-to-end demonstration. Run real offline fixture checks for both releases, complete browser walkthrough, and verify interactive public signing on the presenter machine.

Known limitations: single presenter; freshness is an exact current-release digest policy; checkpoint consistency is educational; the local OS account controls the private database. No known failing local unit test. Local pytest required cached packages and a selector polling workaround for sandbox socket restrictions.
Final local rerun: 23 tests passed, 2 skipped (real fixtures and browser). HTTP smoke checks returned 200 for the presenter page, both static assets and the OpenAPI schema. JavaScript syntax check passed.
