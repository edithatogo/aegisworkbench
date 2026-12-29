# Plan: Enterprise Portal Mapping & Session Resilience

## Phase 1 — Core generic Archive helpers (this PR)
- [x] `modules/aegisarchive/cli/qlik_portal.py`: comment-stripping nav parser, URL classifier, login redirect detector, cookie filter, read-only QlikView/Qlik Sense probe helpers.
- [x] `modules/aegisarchive/profiles/qlik_portal_example.json`: generic schema-valid profile template.
- [x] Opt-in `exact_host_cookies` support in `modules/aegisarchive/cli/auth.py` (`_session_cookie_header`).
- [x] `diff_portal_inventories()` + `diff` CLI subcommand for drift/deprecation/migration tracking.
- [x] `portal_to_graph_records()` + `graph` CLI subcommand emitting source-linked nodes/edges for `aegis-knowledge`.
- [x] Unit tests in `modules/aegisarchive/tests/test_qlik_portal.py` and existing `test_auth.py` passing.

## Phase 2 — Crawl loop & live browser adapter (follow-on)
- [ ] Pause/checkpoint `aegis_cli.py` automatically on `is_login_redirect()` and emit operator handoff event.
- [ ] Optional Playwright/browser-context adapter running read-only DOM/WebSocket probes in an isolated per-origin cookie jar.
- [ ] Persist JSON metadata attachments alongside WARC/1.1 records with SHA-256 digests.

## Phase 3 — Knowledge, Motion, and Forge integration (follow-on)
- [ ] Direct `aegis-knowledge` tranche importer for portal graph records with snapshot versioning.
- [ ] `aegis-motion` XES/OCEL telemetry mapping for dashboard load times, timeouts, and `HTTP 431` failures.
- [ ] `aegis-forge` read-only portal mapping recipe with host-side secret brokerage and checksum receipts.
