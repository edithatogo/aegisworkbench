# Distribution plan

- [x] Inventory current release, source export, runtime pins, licences and tests;
  reproduce missing portable runtime after relocation.
- [x] Implement bounded portable assembly, metadata and verification using the
  existing source export and pinned Python assets.
- [x] Verify repeated source and candidate builds, alteration refusal, and
  fictional relocation and runtime behavior on macOS ARM64 and Linux ARM64.
- [ ] Run the Windows AMD64 candidate after relocation on PleiadesWIN or another
  approved Windows runner; retain its exact artifact and runtime receipt.
- [ ] Run the prepared hosted three-OS workflow and qualify any other target
  architectures before claiming support for them.
- [x] Record the tested source revision, evidence, remaining security/device/
  rights gaps and rollback without publishing an unqualified package.
- [ ] Resolve release rights, inherited security gates, accessibility and the
  open documentation review before a release decision.
