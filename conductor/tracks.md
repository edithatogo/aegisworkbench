# Aegis Workbench Track Registry

This registry records Workbench tracks. See the [delivery roadmap](./plan.md)
for suite milestones and the [Conductor index](./index.md) for module plans.

See the [archive](./archive/) for completed
tracks and the [beta ledger](./beta-readiness.md#qualification-and-release-gates)
for outstanding release checks.

- [x] **Track: Functional follow-up**
  *Link: [Implementation and acceptance](./tracks/functional_followup_20261218/index.md)*
  *Status: [PR #159 received](./tracks/functional_followup_20261218/verification.md#receiving-checks-for-pr-159) at `d858f23`. [PR #161 received](./verification.md#passage-evaluation-received-on-18-december-2026) at `284fbba`. [PR #162](./verification.md#abstention-controls-received-on-18-december-2026) delivered opt-in controls. [PR #163](./verification.md#motion-label-evaluation-received-on-19-december-2026) delivered Motion label evaluation at `42cc797`. [PR #164](./verification.md#paired-task-labels-received-on-19-december-2026) delivered paired comparisons at `156ef9c`. [PR #165](./verification.md#motion-object-histories-received-on-19-december-2026) delivered object histories at `c55afeb`. [PR #166](./verification.md#motion-object-relationships-received-on-19-december-2026) delivered explicit object relationships at `2b1dc50`. [PR #167](./verification.md#motion-petri-net-coverage-received-on-19-december-2026) delivered Petri-net coverage at `231351b`. [PR #168](./verification.md#motion-kairos-fifo-handoff-received-on-19-december-2026) delivered the Kairos FIFO handoff at `322665f`. [PR #169](./verification.md#motion-ocel-json-fields-received-on-19-december-2026) delivered the OCEL JSON field check at `f76f42a`. [Local functional checks](./tracks/functional_followup_20261218/verification.md#functional-closeout-on-20-december-2026) cover the numeric repairs and CLI exchange at `65163b8`. Device and release gates remain open.*

- [x] **Track: Non-agentic documentation dictation**
  *Link: [Archive-owned integration track](../modules/aegisarchive/conductor/tracks/dictation_transcribe_20261215/index.md)*
  *Status: Completed — engineering archived in place. Actual hosted standard-user, three-platform and source-bound receiving evidence is recorded in the Archive track; the archival follow-up linked from PR 148 records its own receiving checks. G2 remains unchanged and open in the linked deployment-acceptance track.*

- [ ] **Track: Dictation deployment acceptance**
  *Link: [Workbench-owned G2 track](./tracks/dictation_deployment_acceptance_20261215/index.md)*
  *Status: Blocked pending actual Windows/macOS managed-device/microphone evidence, representative licensed documentation audio and specialist adjudication. Hosted software qualification does not satisfy G2.*

- [x] **Track: Dictation acceptance preparation**
  *Link: [Bounded evidence and candidate preparation](./tracks/dictation_acceptance_preparation_20261215/index.md)*
  *Status: PR #152 merged. The corrected pair and one ordered Windows comparison are verified for `27e659f`. [PR #160 received](./tracks/dictation_acceptance_preparation_20261215/review.md#receiving-review-for-pr-160) at `9b45531`. Preparation is complete. G2 remains open.*

- [ ] **Track: Unified diarization & personal NAS offload**
  *Link: [Requirements, design and plan](./tracks/dictation_diarization_nas_20261223/index.md)*
  *Status: [PR #173](https://github.com/edithatogo/aegisworkbench/pull/173) merged at `7b393bf` (23 Dec 2026). Unifies local Mac and `aegisworkbench` onto pinned `transcribe.cpp` v0.6.0 (`parakeet-tdt-0.6b-v2/v3` + `sortformer-v2.1` F16 + optional macOS Metal), preserves `local_assets.py` SHA-256 and `Aegis Dictate` non-agentic boundaries, and records the minimal Docker/Tailscale NAS setup. G2 remains open.*

- [x] **Track: Enterprise dashboard profiling & session resilience**
  *Link: [Specification and plan](./tracks/enterprise_portal_mapping_20261229/index.md)*
  *Status: Phases 1–3 merged in [PR #180](https://github.com/edithatogo/aegisworkbench/pull/180) at `8c08551` (29 Dec 2026): generic hybrid QlikView/Qlik Sense dashboard profiling & nav parsing, opt-in `exact_host_cookies` (`HTTP 431` mitigation), automatic login-redirect pause/handoff in `aegis_cli.py`, isolated per-origin probe plan & SHA-256 metadata attachments, `aegis-knowledge` versioned graph snapshots, `aegis-motion` OCEL telemetry, and `aegis-forge` read-only mapping recipe. Live SSO/browser qualification remains a separate gate.*

## Open GitHub issues

- [#117](https://github.com/edithatogo/aegisworkbench/issues/117) — *Close residual supply-chain findings after Workbench receiving acceptance* (last updated `2026-12-01`).
- [#2](https://github.com/edithatogo/aegisworkbench/issues/2) — *Dependency Dashboard* (Renovate).
