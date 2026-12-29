# Specification: Enterprise Portal Mapping & Session Resilience

## Problem Statement
Real-world enterprise intranet and BI portals combine static wrapper shells with cross-origin single-page/WebSocket apps behind SSO. Naive HTTP crawlers hit three recurring failures:

1. **Header overflow (`HTTP 431`):** Parent-domain SSO cookies accumulate in browser sessions and overflow modern BI backends when forwarded across subdomains.
2. **Silent session expiry:** Expired sessions redirect to HTML login pages (`login.htm`, `Authenticate.aspx`) instead of returning `401`/`403`, polluting WARC archives.
3. **Opaque embedded apps:** Parent shells embed cross-origin dashboards inside a single `<iframe>`, leaving plain HTML crawlers blind to internal sheets, objects, filters, and engine migrations.

## Design Goals
- Keep all code, profiles, schemas, and fixtures **strictly generic** (no organisation-specific hostnames, UUIDs, or labels).
- Zero new third-party runtime dependencies for core helpers.
- Backward-compatible defaults: existing `aegisarchive` auth and crawl behavior remain unchanged unless opted in.
- Read-only introspection only; no credential harvesting or automated login bypass.

## Requirements
1. **Host-scoped cookies (`aegisarchive/cli/auth.py`):** Support opt-in `exact_host_cookies: true` for `browser_session` auth so parent-domain cookies (`.example.local`) are excluded when targeting a subdomain.
2. **Portal nav parsing & provenance (`aegisarchive/cli/qlik_portal.py`):** Parse nested navigation trees after stripping HTML comments, resolve relative links against the shell URL, and classify QlikView, Qlik Sense, static, and `mailto:` targets.
3. **Drift & deprecation diffing (`aegisarchive/cli/qlik_portal.py`):** Compute `added`, `removed`, `moved`, and `migrated` (backend change) entries between two portal inventory snapshots.
4. **Knowledge graph projection (`aegisarchive/cli/qlik_portal.py`):** Emit deterministic, source-linked `nodes` and `edges` representing `portal -> category -> submenu -> item` for ingestion by `aegis-knowledge`.
5. **Session-expiry guard:** Detect login-page URLs and authentication form actions so crawlers can pause and request operator re-authentication.
6. **Follow-on integration (gated):** Wire live resumable checkpointing into `aegis_cli.py`, add Motion latency/error event export, and define a Forge read-only mapping recipe.
