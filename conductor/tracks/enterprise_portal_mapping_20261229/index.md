# Enterprise Dashboard Profiling & Session Resilience

- **Status:** Completed locally in PR #180 (Phases 1–3 implemented; live SSO/browser qualification remains gated)
- **Specification:** [spec.md](./spec.md)
- **Plan:** [plan.md](./plan.md)
- **Metadata:** [metadata.json](./metadata.json)

## Scope
Generic, site-agnostic **dashboard profiling** and preservation capabilities for hybrid enterprise BI/intranet portals across Aegis Workbench:

- **Archive (`modules/aegisarchive`):** Host-scoped cookie filtering (`exact_host_cookies`), session-expiry detection & resumable handoff, shell-to-iframe provenance, and read-only BI/SPA metadata probe helpers.
- **Knowledge (`modules/aegis-knowledge`):** Portal inventory graph records (`portal -> category -> submenu -> target -> sheet`) and capture-to-capture drift/deprecation diffing.
- **Motion (`modules/aegis-motion`):** Latency/timeout/error telemetry contract for portal navigation (planned).
- **Forge (`modules/aegis-forge`):** Reusable read-only mapping recipe with host-side secret brokerage (planned).
