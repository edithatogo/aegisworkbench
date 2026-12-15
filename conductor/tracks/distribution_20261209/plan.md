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
- [ ] Run the prepared hosted three-OS workflow and qualify any other target
  architectures before claiming support for them.
- [x] Record the tested source revision, evidence, remaining security/device/
  rights gaps and rollback without publishing an unqualified package.
- [ ] Resolve release rights, inherited security gates, accessibility and the
  open documentation review before a release decision.

## Distribution and release review — 15 December 2026

- [x] Reconcile the recorded platform runs and the supported runtime pins. `9bc3007`
- [x] Check source export identity, portable inventory, receipts and output isolation. `9bc3007`
- [~] Rebuild twice, verify relocated runtimes and check the release metadata.
- [ ] Review the distribution guide and reconcile outstanding release gates.

## Phase: Review Fixes

- [x] Task: Apply review suggestions `9bc3007`
