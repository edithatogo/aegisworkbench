# T6 Actions implementation review — 15 December 2026

Status: initial hosted execution and two Windows corrections independently reviewed; corrected hosted execution and final receiving checks pending.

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
weakened. The committed candidate subsequently passed all 145 tests with one
existing skip in 34.844 seconds. Its tree is identical to published `68eeb629`.
The separate Archive baseline passed 405 Python tests with 15 capability skips,
19 station tests and 128 JavaScript cases; its identifier gate also passed.

## Initial hosted execution and supported corrections

Manual [run 49485778291](https://github.com/edithatogo/aegisworkbench/actions/runs/49485778291)
executed attempt 1 at `68eeb62985a0fa2f35613f5f03e0502dfd1c72cd`, tree
`6099a8253c34671e8b9e892e80805f30976df17e`. Linux and macOS passed native
transcription, repeated portable assembly, all eight sandboxed-browser checks,
unchanged inventory and cleanup. The Linux long-temporary-path launch probe and
successful private-short-path full run remain separately reported. The ordinary
PR matrix also passed on all three platforms.

The additional Windows standard-user step verified the actual non-admin,
non-elevated medium-integrity token, bundled runtime, source-bound native
transcription and declared imports (`advapi32.dll`, `kernel32.dll`). It failed
the DACL observation before its browser step. Parent account/profile/staging
cleanup passed. All three retained descriptor hashes exactly reconstruct with
the Windows Owner Rights trustee (`S-1-3-4`) and the verified user as object
owner. [CPython 3.15.2's `os_mkdir_impl`](https://github.com/python/cpython/blob/v3.15.2/Modules/posixmodule.c)
deliberately uses that trustee for private `0700` directories;
[Microsoft defines it as the current object owner](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/understand-security-identifiers).
The narrow correction recognizes it only when the actual owner is
the expected user; unknown/broad trustees and inapplicable inherited-only
entries remain refused. This changes the observer, not any application ACL.
The corrected hosted execution is still required.

Independent reviewer `dictation_ui` recomputed all three descriptor hashes and
approved the two-file correction. All 20 qualifier contract tests pass, including
the new owner-binding and broad-grant counterexamples. Trustee identifiers are
retained in the scoped machine receipt to make future failures diagnosable.

The Windows module suite separately reported two failures and three errors in
the new evaluator tests. An isolated Git checkout with `core.autocrlf=true`
reproduced the frozen plan, lock and notice byte mismatches. The correction
forces LF only for the four pinned repository inputs; their original SHA-256
values, lengths and verifier remain unchanged. It introduces no general EOL
rewrite or hash normalization. Hosted Windows confirmation remains required.
The actual four-entry attributes file passed the isolated checkout experiment;
all 18 evaluator contract tests passed with the original plan and model pins.

The Linux diagnostic job succeeded with four unique attempts and zero provider
failures. Its unchanged publisher scorer matched 28/40 terms for tiny and
37/40 for turbo on the same 90.425 seconds of public synthetic audio. Total
inference times were 2.936 and 71.527 seconds respectively. These are term
matches, not word error rates or a clinical acceptance score. Tiny's initially
incorrect drug spelling was masked in the term score by a later correct
occurrence. Raw outputs and both date-rendering differences remain uncorrected.
The evaluator, cohort, settings and scorer do not change for either Windows
repair; these measurements will not be rerun to select a more favorable result.

The receiving privacy job correctly refused the changed source with
`scope_changed`: 131 scanned files, 20 detected flows and 20 blocking under the
old source-bound receipt. Independent review of the exact new source finds the
19 prior local flows unchanged and the additional readiness JSON output local
and explicitly requested. The scanner/rules/checker are unchanged. A fresh
receipt must bind the final source after corrections and evidence reconciliation.
That preliminary review does not constitute receiving success.

## Received Workbench integration

PR 149 separately reached main at `67f358eddfe25e241345767d6a492b6a498911e9`
while the corrected `b3f17e4` Windows run was starting. Its received Python
3.15.3 runtime, shared manifest-snapshot fix, five-target distribution and
archived beta work are preserved. Six overlapping workflow/Conductor sections
were reconciled. The added Dictate child guard and diagnostic workflow use
3.15.3, and all new build/test invocations use the selected repo-local
interpreter. The runtime-version and source-integrity checks remain enforced.

The corrected `b3f17e4` tree passed 148 root tests with one existing skip on
Python 3.15.2 before integration. Its manual run is historical repair evidence;
the combined source requires fresh native/browser and standard-user
qualification on the received runtime, plus a fresh central privacy receipt.
The original four model measurements stay attached to `68eeb629`; a newer
runtime or shared loader does not retroactively change that recorded identity.

The Windows receipt measures the tested scratch roots and CLI export DACLs and
declared native imports. It does not claim transient-file or browser-download
ACL coverage, complete effective access, dependency closure or a clean Windows
installation. Parent success is published only after disposable-account, profile
and staging cleanup. The evaluator retains failed attempts and rejects missing,
duplicate or retried rows. A completed measurement always records
`clinical_acceptance: false`.

## Receiving and rollback

Publish the combined reviewed source and execute fresh native/browser and
Windows standard-user qualification against its exact commit. Retain the
original four diagnostic measurements at `68eeb629` without rerunning them to
improve the score. Resolve actual qualification failures without suppressing assertions.
Then refresh the existing source-bound central privacy review and qualify the
final consumer. Historical receipts qualify only their recorded source. Keep the
original model diagnostic and failed execution evidence. Revert this work package
to restore the original hosted matrix and helper behavior; no end-user data or
published binary is migrated.
