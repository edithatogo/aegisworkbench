# Plan: Enterprise Portal Mapping & Session Resilience

## Phase 1 — Core generic Archive helpers
- [x] `modules/aegisarchive/cli/qlik_portal.py`: comment-stripping nav parser, URL classifier, login redirect detector, cookie filter, read-only QlikView/Qlik Sense probe helpers.
- [x] `modules/aegisarchive/profiles/qlik_portal_example.json`: generic schema-valid profile template.
- [x] Opt-in `exact_host_cookies` support in `modules/aegisarchive/cli/auth.py` (`_session_cookie_header`).
- [x] `diff_portal_inventories()` + `diff` CLI subcommand for drift/deprecation/migration tracking.
- [x] `portal_to_graph_records()` + `graph` CLI subcommand emitting source-linked nodes/edges for `aegis-knowledge`.
- [x] Unit tests in `modules/aegisarchive/tests/test_qlik_portal.py` and existing `test_auth.py` passing.

## Phase 2 — Crawl loop & isolated probe adapter
- [x] Pause/requeue `aegis_cli.py` automatically on `is_login_redirect()` for `browser_session`/`browser_handoff`/`pause_on_login_redirect` and emit `auth_handoff_required`.
- [x] `build_isolated_probe_plan()` emitting per-origin read-only DOM/WebSocket probe jobs with `exact_host_cookies: true`.
- [x] `write_metadata_attachment()` persisting canonical JSON metadata sidecars with SHA-256 receipts.

## Phase 3 — Knowledge, Motion, and Forge integration
- [x] `modules/aegis-knowledge/portal_import.py`: versioned, checksummed portal graph snapshot builder/writer with node diff tracking.
- [x] `modules/aegis-motion/portal_telemetry.py`: OCEL 2.0-style converter tracking dashboard latency, login redirects, and `HTTP 431` failures.
- [x] `modules/aegis-forge/examples/portal_mapping_recipe.json`: generic read-only mapping recipe with host-side secret brokerage and checksum receipts.
