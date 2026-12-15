# Distribution plan

- [x] Inventory current release, source export, runtime pins, licences and tests;
  reproduce missing portable runtime after relocation.
- [x] Implement bounded portable assembly, metadata and verification using the
  existing source export and pinned Python assets.
- [x] Verify repeated source and candidate builds, alteration refusal, and
  fictional relocation and runtime behavior on macOS ARM64 and Linux ARM64.
- [x] Qualify the unchanged Windows AMD64 candidate on the approved Windows 11
  Pro guest using the corrected external runner. Retain the exact archive and
  [runtime receipts](../../verification.md#windows-portable-runtime--15-december-2026).
- [x] Reconcile the [three hosted receipts](https://github.com/edithatogo/aegisworkbench/actions/runs/49435283198)
  at `45dedae` on Python 3.15.2. Follow the [release gates](../../beta-readiness.md#qualification-and-release-gates)
  for current hosted and additional architecture acceptance.
- [x] Record the tested source revision, evidence, remaining security/device/
  rights gaps and rollback without publishing an unqualified package.
- [x] Record the release hold and carry unresolved acceptance items into
  the [delivery plan](../../plan.md#distribution-and-release--15-december-2026).
  The [original tasks](history.md) remain visible. Rights, security and
  accessibility remain open.

## Distribution and release review — 15 December 2026

- [x] Reconcile the recorded platform runs and the supported runtime pins. `9bc3007`
- [x] Check source export identity, portable inventory, receipts and output isolation. `9bc3007`
- [x] Rebuild twice and verify extracted packages, available runtimes and the unsigned metadata at `29fc1c1`.
- [x] Review the [distribution guide](../../../docs/DISTRIBUTION.md) and reconcile outstanding release gates.

## Phase: Review Fixes

- [x] Task: Apply review suggestions `9bc3007`
- [x] Resolve the relative-path follow-up and retest the CLI. `29fc1c1`
- [x] Record [review decisions and rollback](review.md) and [build evidence](../../verification.md#distribution-and-release-review--15-december-2026).
