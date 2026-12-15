# Implementation plan

## Status: COMPLETED (15 December 2026 — engineering archived in place; G2 transferred unchanged)

The owner's 15 December 2026 instruction accepts the previously discussed design and selects transcribe.cpp. This single Archive-owned integration track consolidates DCT-00 through DCT-12 without creating another speech subsystem. Independent file ownership allows preparation in parallel; commits remain task-scoped. Each task also updates this track's evidence and metadata.

- [x] T1 Implement the shared fixed transcription contract. *(AC1, AC3)*
  - **Files**: `portable/local_assets.py`, `portable/transcription.py`, `portable/intelligence.py`, `portable/test_transcription.py`, `portable/test_intelligence.py`.
  - **Change**: Extract the existing generic asset/process boundary for reuse; delegate new transcription through transcribe.cpp batch JSONL. Retain explicit historical whisper compatibility only for existing manifests. Add validated evidence, conservative explicit formatting and no semantic tools.
  - **Verify**: `python3.15 -B -m unittest portable.test_transcription portable.test_intelligence` from Archive; expected exit 0.
  - **Done when**: meaningful fake-provider boundary checks and existing adapter tests pass, including partial-output errors and immutable input handling.
  - **Do not**: load a text-generation model, invent confidence, interpret content, install runtime packages or change existing native workflow pins.
- [x] T2 Pin and provision the selected native provider. *(AC2)*
  - **Files**: `portable/provision_transcribe.py`, `portable/transcribe-lock.json`, `portable/test_provision_transcribe.py`.
  - **Change**: Reuse existing provisioning helpers to stage a CPU transcribe.cpp executable, exact model and complete notices/inventory. Reference model is a software smoke baseline, not documentation quality approval.
  - **Verify**: `python3.15 -B -m unittest portable.test_provision_transcribe`; native fixture command and hashes retained in evidence; expected exit 0.
  - **Done when**: provisioning contract and one actual local CPU inference pass or the exact external blocker is recorded without promotion.
  - **Do not**: replace unrelated speech synthesis or native qualification fixtures, copy model weights into Git, or claim device/accuracy acceptance.
- [x] T3 Add attended standalone and Workbench entry points. *(AC3)*
  - **Files**: root `dictate.py`, `workbench.py`, `extensions.py`, `tests/test_dictation_ui.py`, `tests/test_dictation_integration.py`, `tests/test_dictation_engine.py`, `scripts/dictation_browser_acceptance.cjs`; Archive `portable/local_http.py`, `portable/dictation_server.py`, `portable/dictation_web/index.html`, `portable/dictation_web/app.js`.
  - **Change**: Reuse common loopback guards, expose import/capture/review/export with raw transcript preserved; route Workbench to the same fixed adapter without indexing or automatic external effects.
  - **Verify**: `python3.15 -B -m unittest discover -s tests -p 'test_dictation_*.py'`; standalone CLI help; browser syntax/interaction acceptance when available; expected exit 0.
  - **Done when**: authenticated HTTP refusal, content/size validation, review state and CLI handoff are verified.
  - **Do not**: add an agent, a dependency framework, a second database, generated clinical fields, auto-paste or EHR writes.
- [x] T4 Assemble the non-agentic portable profile. *(AC4)*
  - **Files**: root `scripts/dictation_bundle.py`, `tests/test_dictation_bundle.py`, `docs/DICTATION_DISTRIBUTION.md`.
  - **Change**: Reuse the existing portable Python builder, select a strict application/runtime/ASR inventory, and ship explicit platform launchers. Preserve verified notices and provenance.
  - **Verify**: `python3.15 -B -m unittest discover -s tests -p 'test_dictation_bundle.py'`; repeated build/relocation check on available host; expected exit 0.
  - **Done when**: package has no generation/agent code and verifies relocated inventory; actual host outcomes separately recorded.
  - **Do not**: edit the active general distribution track or claim an untested platform.
- [x] T5 Review and record receiving integration. *(AC5; protected receiving checks remain authoritative)*
  - **Files**: root `README.md`, `docs/DICTATION.md`, `docs/ARCHITECTURE.md`, `conductor/plan.md`, `conductor/tracks.md`, `.github/workflows/workbench-remaining-qualification.yml`, `.github/workflows/offline-ai-security.yml`; Archive `conductor/backlog.md`, `conductor/tracks.md`, `conductor/lessons.md`; current track files; the central consumer-specific offline privacy review receipt in `edithatogo/repository-standards` after reading its ownership instructions.
  - **Change**: Document exact reuse, commands, limits and current evidence; reconcile previous broad scribe ideas with the transcription-only boundary; run relevant module/root acceptance and independent review; publish reviewable branch/PR. Refresh the neural receiving SOURCE identities for reviewed intelligence.py and the newly extracted local_assets.py; upstream runtime/model pins and fixtures remain unchanged. Freeze the final consumer tree, review every detected privacy sink with the pinned central checker, prepare its consumer-specific receipt and advance the caller to that reviewed policy revision. Keep source, rules and target binding intact.
  - **Verify**: Archive `python3.15 -B scripts/gate.py test` and `python3.15 -B scripts/gate.py leak`; root `python3.15 -B -m unittest discover -s tests`; `git diff --check`; expected exit 0, external failures recorded honestly.
  - **Done when**: review fixes are applied and exact source/test/provider/PR status is recorded without unsupported readiness claims.
  - **Do not**: release binaries, merge unrelated PRs, process private clinical audio or conceal pending device/quality gates.
- [x] T6 Complete hosted engineering qualification and hand over unchanged G2. *(AC5; owner-approved scope split)*
  - **Files**: this track's evidence, frozen CI evaluation plan and external qualified receipts; root `.gitattributes` (only the four byte-pinned evaluation inputs), `scripts/qualify_dictation.py`, `tests/test_qualify_dictation.py`, `scripts/windows_standard_user_acceptance.ps1`, `scripts/standard_user_preflight.py`, `tests/test_windows_standard_user.py`, `scripts/evaluate_dictation.py`, `tests/test_evaluate_dictation.py`, `.github/workflows/dictation-qualification.yml`, `scripts/dictation_browser_acceptance.cjs`, `docs/DICTATION.md`, `docs/DICTATION_DISTRIBUTION.md`; root and Archive track registries/backlog. Receiving this new source also permits the existing consumer-specific central privacy receipt and only its normalized caller SHA in `.github/workflows/offline-ai-security.yml`, under T5's unchanged verification boundary.
  - **Change**: Exercise actual native builds, repeated portable assembly, relocated launchers and rendered-browser workflow on hosted Linux, macOS and Windows using the pinned public speech fixture. Reuse the current provider preparer, portable builder, archive extraction, Windows quoting and browser runner. Retain the frozen two-model diagnostic and every failed attempt. Complete the reviewed hosted standard-user correction and source-bound receiving checks. Under the owner's recorded scope decision, transfer the outstanding representative authorised dictation, critical word/number/negation/variant errors, accents, corrections and actual microphone/managed-device acceptance to the linked Workbench G2 track.
  - **Verify**: root `python3.15 -B -m unittest discover -s tests -p 'test_qualify_dictation.py'`; actual hosted receipts must bind the reviewed source, runtime, model, native/browser checks, standard-user controls and cleanup; final receiving checks and independent review must pass. Verify unchanged G2 wording, frozen input bytes and links in the handover.
  - **Done when**: engineering evidence and review are complete, final receiving results are recorded, and unchanged G2 has one linked Workbench owner with its acceptance still open.
  - **Do not**: infer device or documentation-accuracy acceptance from a public smoke recording, synthetic microphone or hosted runner; rerun the frozen diagnostic to improve its scores; duplicate the speech pipeline.

## Receiving status

T1–T5 implementation, review and protected source reception completed in
[PR 147](https://github.com/edithatogo/aegisworkbench/pull/147), received as
`37ab6682e84776555cfdb2759426a3d82d0bff72`. Its tree exactly matches the qualified
`b44284dc22c2ca3650e0cf5122e7ae4e1279c617` head: 41 checks passed, three scoped
jobs were skipped, and the executed privacy scan reported 130 targets, 19
reviewed local flows and zero blocking findings. The final three-platform native
and browser run is [49478705397](https://github.com/edithatogo/aegisworkbench/actions/runs/49478705397).
The retained earlier receipts remain historical evidence at their recorded revisions.
PR 149 subsequently received the Workbench beta at
`67f358eddfe25e241345767d6a492b6a498911e9`, including Python 3.15.3 and shared
manifest snapshots. Preserve that received source/history and qualify the
combined T6 candidate. Earlier receipts do not qualify changed runtime/source.

## T6 Actions follow-up — owner instruction, 15 December 2026

The owner requested `conductor-implement T6`, then review, fixes and archive, and
selected GitHub Actions for the remaining execution. Extend the existing
workflow and qualification helpers; keep all application runtime and model
interfaces unchanged. The additional helper paths above are the bounded
implementation files for that requested hosted qualification, not a second
transcription or scoring subsystem.

- Reuse the guarded hosted standard-user account lifecycle for the Dictate
  package. Observe actual account/token, export/temporary-directory ACL and
  native dependency evidence. Account creation remains limited to manually
  dispatched disposable GitHub-hosted runners.
- Freeze a bounded public fictional-audio evaluation before inference. Reuse the
  existing adapter, model recipes and unchanged upstream term scorer. Reject
  missing/duplicate/retried case results and invalid source identities; preserve
  failures and raw outputs outside Git. Report measurements and critical-term
  misses without inventing a clinical quality threshold.
- Run the focused helper tests and actual dispatched jobs on the reviewed source,
  then perform independent Conductor review and apply the supported fixes.
- Keep physical microphones, the intended workstation's policies, independent
  audio-reference adjudication and owner-approved clinical quality criteria
  explicitly unverified. The connected-device probe returned no connected
  devices on 15 December 2026. Synthetic microphone evidence does not satisfy G2.
- Reconcile final evidence and the source-wide privacy receipt before receiving
  this follow-up. Prior receiving evidence does not qualify changed source.

The current acceptance requirements remain in force. Archive only after the
remaining criteria are evidenced or the owner explicitly accepts a revised
engineering/deployment scope; never record an unavailable device or clinical
acceptance as passed.

## Authorised engineering closure and G2 handover

The closure file scope is this track's spec/plan/index/metadata/evidence,
Archive lessons and registries/backlog, root Conductor index/plan/registry, the
new root deployment-acceptance track and the two Dictate consumer guides.
Runtime source, workflows and frozen inputs are unchanged by this handover.

The owner subsequently instructed: "Archive the completed engineering work and
carry G2 unchanged into a linked deployment-acceptance track." This is the
explicit revised scope allowed above. The earlier device/quality completion
criterion is transferred, not satisfied or weakened, in the
[Workbench deployment plan](../../../../../conductor/tracks/dictation_deployment_acceptance_20261215/plan.md).
The original G2 sentence remains unchanged in both specifications.

Archive in place after the final engineering evidence is verified. Keep the
frozen plan and notice files byte-for-byte at their original paths; do not move,
copy or rebaseline them. Completion metadata, registries and the evidence ledger
must distinguish engineering completion from open deployment acceptance.

### Verified engineering closure evidence

- [x] Record the actual corrected hosted standard-user result, reviewed source,
  receipt hashes, native/browser controls and cleanup outcome.
- [x] Record final source-bound receiving checks and independent review.
- [x] Confirm frozen inputs and G2 are unchanged, then mark T6 and the engineering
  record completed/archived in place and its module backlog row done.

The [final engineering receipt](actions-qualification-final.json) records the
actual `14ed7a47` execution: 43 successful checks, five scoped skips, no failures
or pending checks; the corrected Windows standard-user run and all three
ordinary platform jobs passed. The source-bound receiving scan reviewed all
20 detected flows with zero blocking findings. Independent evidence review is
recorded in the [Actions review](actions-review.md). The documentation-only
archival closure and its normalized policy pin still receive their own required
checks in the archival follow-up linked from PR 148 before merge; these records
do not relabel the earlier runs. PR 148 received the tested engineering tree as
`00671bf7304776d4ab9ae3ce0cff5b5f1def580b` before this closure was integrated.
