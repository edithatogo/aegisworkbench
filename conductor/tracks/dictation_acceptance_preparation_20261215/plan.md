# Dictation acceptance preparation plan

On 18 December, [PR #152](https://github.com/edithatogo/aegisworkbench/pull/152) had merged at `c77546d`, including the synthetic host isolation fix. The [received synthetic run](https://github.com/edithatogo/aegisworkbench/actions/runs/50070628813) passed. It did not perform the replacement ordered Windows comparison or supply its paired evaluation artifacts. The [one-off workflow](https://github.com/edithatogo/aegisworkbench/actions/runs/49555040966) had already completed that operation against `27e659f`. [Receiving evidence](review.md#paired-windows-receipt-on-18-december-2026) supersedes the delivery hold. Preserve both failed attempts and the separate G2 decision.

- [x] T1 Preserve attended recording and raw-result evidence. *(AC1)*
  - **Files**: Archive `portable/dictation_web/`, its dictation JavaScript tests;
    `scripts/dictation_browser_acceptance.cjs`; affected qualification-contract
    tests; `docs/DICTATION.md`; this track's records.
  - **Change**: Reuse prepared WAV state and Blob downloads for explicit evidence
    exports. Preserve raw ASR independently of the reviewed document.
  - **Verify**: Focused browser state/download tests, existing dictation tests,
    then the Archive gate and root cross-module acceptance under Python 3.15.3.
    Hosted native/browser checks verify the committed source.
  - **Done when**: evidence downloads, empty results, reset and review boundaries
    pass without introducing a persistence service or changing transcript text.
  - **Do not**: automatically save audio or treat a raw export as reviewed.
- [x] T2 Diagnose and bound the Windows performance issue. *(AC2)*
  - **Files**: Archive `portable/provision_transcribe.py`, `local_assets.py` and
    focused tests; `scripts/dictation_bundle.py`, `scripts/qualify_dictation.py`
    and their focused tests; `scripts/compare_dictation_cpu.py` and its tests;
    this track's diagnostic protocol and receipts;
    a reviewed isolated Actions operation if needed.
  - **Change**: Inspect exact native source/build flags; compare a supported
    maintained build option only under a frozen public-fixture protocol. Add an
    explicit `windows-dispatch` provider profile reusing upstream CPU variant
    selection and verify every shipped native binary; preserve the conservative
    default, fixed lock and private CPU-only process environment. The first
    actual dispatch failure exposed missing CLI backend initialization in the
    pinned upstream source. Apply a minimal dispatch-only preparation patch
    invoking the maintained initialization API, with exact original/patched
    file hashes and explicit patch provenance; retain the failed operation.
  - **Verify**: Match build/source/model/fixture/settings, retain the baseline and
    observed failures, and distinguish timing from clinical accuracy.
    Apply the bounded [failure-diagnostic repair](diagnostic-repair-protocol.md)
    before its single further operation; retain both failed and successful attempts.
  - **Done when**: the evidenced cause, comparison result or concrete remaining
    qualification need is recorded without overstating device compatibility.
  - **Do not**: rerun or change the archived clinical diagnostic or silently
    replace the portable CPU baseline with a machine-specific build.
- [x] T3 Deliver matching evaluation packages using the existing workflow. *(AC3)*
  - **Files**: `.github/workflows/dictation-qualification.yml`; existing package
    qualification helpers and focused tests if required; `docs/DICTATION_DISTRIBUTION.md`;
    this track's delivery records and `replacement-candidate-protocol.md`.
  - **Change**: Add an explicit bounded candidate-retention mode and matching
    Workbench dispatch verification using the same external speech payload.
    Integrate the reviewed PR153 export exclusions and Archive LF rules, then
    replace the affected paired delivery from the committed combined source.
  - **Verify**: Existing package verifiers and native/browser checks, real
    Workbench dispatch, immutable inventories, pinned notices and source-bound
    success-only candidate artifacts; preserve failure diagnostics.
    Keep the existing mandatory ordered pair for the replacement operation,
    separately bound from run 49536576316; no pooling or best-result selection.
  - **Done when**: the exact evaluation artifacts and limitations are available
    for the owner's session with no new speech implementation.
  - **Do not**: publish a release, duplicate the model or imply managed-device acceptance.
- [x] T4 Review, receive and reconcile the G2 handoff. *(AC4)*
  - **Files**: this track and the G2 track records, root registry/verification,
    affected consumer documentation and external session-pack addendum;
    `.github/workflows/workbench-remaining-qualification.yml` for the exact
    reviewed shared-helper source hash consumed by its existing benchmark;
    `.github/workflows/opengrep-qodana.yml` for the supported finite scan budget.
  - **Change**: Apply independent findings, integrate only after applicable
    checks, record exact evidence and keep deployment requirements unchanged.
    Retain d7's software pass and earlier failures as historical evidence; mark
    its paired delivery superseded when the corrected candidate is verified.
  - **Verify**: Review diff and receipts against AC1–AC4 and G2 verbatim; check
    receiving source and publication status. Retain archived baseline records.
  - **Done when**: completed engineering is accurately recorded and remaining
    device/data/owner decisions have a concrete prepared handoff.
  - **Do not**: mark G2 passed or overwrite the owner's blank/review workbook.
