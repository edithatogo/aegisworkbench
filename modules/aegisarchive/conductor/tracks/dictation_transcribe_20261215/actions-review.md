# T6 Actions implementation review — 15 December 2026

Status: source review resolved; actual hosted execution and receiving checks pending.

## Scope

The owner's follow-up selects GitHub Actions for the remaining automatable work.
The existing qualification workflow now offers an exact-revision manual run with
two optional checks: a disposable Windows standard-user profile and a frozen
public synthetic-audio diagnostic. Neither changes the transcription runtime,
models, standalone allowlist or interpretation boundary. Physical-microphone,
managed-device and documentation-quality acceptance remain the original G2 gates.

The [frozen plan](ci-evaluation-plan.json) has SHA-256
`62f868062ddbb784cef4645f0910583dc26cfa79dc85dd4e6a18576181932e48`.
It selects n004-clean and n009-clean before inference, excludes every previously
evaluated n003/n007 variant, and retains the unchanged publisher scorer. The
90.425 seconds and 40 term labels are a bounded software diagnostic; both scripts
are dental notes with American synthetic voices. No clinical pass threshold is
introduced.

## Independent review and fixes

| Reviewer | Boundary inspected | Disposition |
| --- | --- | --- |
| dictation_ui | Windows account lifecycle, actual token and identity, separate development dependencies, staged write refusal, source/archive/manifest bindings, DACL/import scope and cleanup | No material source defect; actual Windows execution remains required |
| dictation_package | Dataset, references, model and scorer pins; once-only result rows; provider failures; output paths; evidence completeness | Approved after the imported initializer was added to source identity |
| root | Specification and plan, workflow dispatch source binding, unchanged matrix/pins, complete evaluator flow and original scorer, evidence claims | Approved after the source identity correction; actual hosted/receiving gates remain open |

1. **Medium — evaluator source identity.** Reporting HEAD without checking local
   edits could misattribute executed code to a committed revision. The evaluator
   now requires its executed source components to be tracked and unchanged and
   checks the component hashes and revision again after measurement. A temporary
   Git fixture verifies rejection of edited and untracked source.
2. **Low — imported initializer omitted.** The independent reviewer identified
   `portable/__init__.py` as executed source missing from that identity set. It is
   included and an initializer mutation is the regression counterexample.
3. **Acceptance remains open.** Synthetic microphone capture and public TTS
   measurements cannot satisfy spec G2 or T6's actual-device/quality completion
   criteria. The Archive implementation contract keeps a track in progress when
   an acceptance gate remains pending. Archive approval is already supplied; an
   engineering/deployment scope split would require an explicit owner decision.

## Verification boundary

The owners ran 6 standard-user, 17 qualification and 18 evaluator contract tests
on the pinned Python 3.15.2 interpreter, with no failures or skips. Workflow YAML,
unique keys, immutable actions, read-only permissions, frozen-plan SHA, document
links and whitespace checks passed. Local PowerShell execution is unavailable;
the workflow parses the actual script on Windows before building.

The initial root-suite attempt on the edited checkout reported 145 tests with
20 failures, one error and one skip. The observed shared cause is the existing
Workbench clean-checkout integrity guard (`checkout_changes`); it was not
weakened. Root acceptance must be rerun on the committed candidate. The Archive
baseline and source identifier gate are run separately. Exact subsequent run
results and immutable receiving identities belong in the execution evidence and
PR receiving record; this source review does not predict those outcomes.

The Windows receipt measures the tested scratch roots and CLI export DACLs and
declared native imports. It does not claim transient-file or browser-download
ACL coverage, complete effective access, dependency closure or a clean Windows
installation. Parent success is published only after disposable-account, profile
and staging cleanup. The evaluator retains failed attempts and rejects missing,
duplicate or retried rows. A completed measurement always records
`clinical_acceptance: false`.

## Receiving and rollback

Publish this bounded follow-up, execute both manual options against its exact
reviewed commit, and resolve actual failures without suppressing assertions.
Then refresh the existing source-bound central privacy review and qualify the
final consumer. Historical receipts qualify only their recorded source. Keep the
original model diagnostic and failed execution evidence. Revert this work package
to restore the original hosted matrix and helper behavior; no end-user data or
published binary is migrated.
