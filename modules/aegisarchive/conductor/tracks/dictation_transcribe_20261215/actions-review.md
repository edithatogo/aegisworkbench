# T6 Actions implementation review — 15 December 2026

Status: implementation and fixes independently reviewed; corrected ordinary platform qualification passed; manual standard-user execution and final receiving checks remain separate.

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
The corrected hosted execution was required at this initial review; its later
verified pass is recorded below.

Independent reviewer `dictation_ui` recomputed all three descriptor hashes and
approved the two-file correction. All 20 qualifier contract tests pass, including
the new owner-binding and broad-grant counterexamples. Trustee identifiers are
retained in the scoped machine receipt to make future failures diagnosable.

The Windows module suite separately reported two failures and three errors in
the new evaluator tests. An isolated Git checkout with `core.autocrlf=true`
reproduced the frozen plan, lock and notice byte mismatches. The correction
forces LF only for the four pinned repository inputs; their original SHA-256
values, lengths and verifier remain unchanged. It introduces no general EOL
rewrite or hash normalization. The later integrated Windows module run below
provides actual Windows confirmation.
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

## Corrected and integrated execution

Manual [run 49488292324](https://github.com/edithatogo/aegisworkbench/actions/runs/49488292324)
qualified `b3f17e4b8428f3d641097d4b3b527cc29a97d83d` on Windows with Python
3.15.2. Its actual standard-user token, all nine standard-user checks, all eight
sandboxed-browser checks, unchanged inventory and parent cleanup passed. The
artifact digest is `4200c9d615b4536a9d162b1772fa41c1841e800ef7f2e7322dac2e4feec97035`.
This is historical repair evidence, not qualification of the newer runtime.

The integrated source `9aa2abc20a1ecf73d696ecc5e91baefc74a9218a`, tree
`64c30292fa6591471b902e3af379f3819692db62`, passed 170 root tests with one
existing skip using the verified Python 3.15.3 interpreter. Archive passed
405 Python tests with 15 capability skips, 19 station tests and 129 JavaScript
tests; its identifier gate passed. The actual Windows module job in
[run 49489342320](https://github.com/edithatogo/aegisworkbench/actions/runs/49489342320)
passed 170 root tests with four platform skips, including all 18 evaluator
cases. Its PR merge checkout has exactly the integrated candidate's tree.

Integrated manual [run 49489821256](https://github.com/edithatogo/aegisworkbench/actions/runs/49489821256)
passed the ordinary Windows native/browser and repeated-build checks on Python
3.15.3. The extra standard-user child exited 64 before producing either a
qualification or a catch-generated failure receipt. Parent cleanup passed.
The failed artifact digest is
`28da01207db152e7932d3d429bb1d412b9eaac79a8b5ee34fe25a0047289c755`.
This attempt does not establish standard-user acceptance.

The received exporter's `mkdir(mode=0o700)` gives the staged application a
protected DACL. [CPython 3.15.3](https://github.com/python/cpython/blob/v3.15.3/Modules/posixmodule.c)
uses SYSTEM, Administrators and Owner Rights for that directory; the harness's
outer-stage read/execute grant cannot propagate
through its protected boundary. This explains the startup failure as a
source-backed inference: the failed run did not retain the application DACL or
child startup stderr. The separate Workbench integrator's exact correction at
`e528d263bba3b9c829b71b46b8d69d269d6d4bc4` is reused with its Git history:
it explicitly grants only the disposable account read/execute access to that
staged application. The private exporter and the child's write-refusal probes
remain unchanged.
The corrected hosted run must establish whether this resolves the observed
failure; source inspection alone is not a passing result.

Independent reviewer `dictation_ui` and root approved that reused correction
and the small Dictate-only startup observation. It records protected-DACL
state, an applicable exact-SID read/execute Allow, entrypoint presence/hash,
startup stage and child exit code. These parent observations do not claim
effective access. A failed launch or timeout still fails; successful cleanup
remains mandatory. Six preflight and 20 qualifier tests pass on Python 3.15.3.
The actual PowerShell parser subsequently passed in the corrected Windows PR
job. The combined manual standard-user run remains a separate requirement.

## Historical corrected ordinary qualification and dispatch limit

Published source `36b43b18c1c51a193ba7bd4b55d8863c828a3e49`, tree
`978932bfba1d4dfec1a7f0c8dcd6f7c83c2e3748`, passed all three ordinary native
and browser jobs in [run 49493031293](https://github.com/edithatogo/aegisworkbench/actions/runs/49493031293).
The independently verified Windows, Linux and macOS artifacts each bind the
source, bundled Python 3.15.3, model/fixture, repeated archive assembly, eight
browser checks, unchanged inventory and cleanup. The Linux long-path probe
remains separately failed while its full short-path workflow passed.
The [follow-up receipt](actions-qualification-followup.json) retains the exact
job, artifact and verification-index identities.

The corrected local tree passed 170 root tests with one existing skip in
41.030 seconds. Windows Module acceptance passed 170 root tests with four
scoped skips, 405 Archive tests with 15 skips, 19 station tests and 129
JavaScript cases (128 passed, one skipped). Its actual PR merge checkout has
exactly the published source tree. The Windows workflow also passed the
actual PowerShell parser, 20 qualifier cases with two platform skips, and all
six preflight cases. The PR event deliberately skips account creation.

The additional manual dispatch was attempted but no new run was accepted:
the originating browser connection was unavailable and the permitted fallback
hit renderer/input timeouts. The API returned no `workflow_dispatch` run for
the corrected revision. This is an execution-access limit, not a passing
standard-user result. No old-source job was retried or relabelled, and no
manual-event or hosted-runner guard was changed. The intended workstation and
representative documentation-accuracy requirements remain the original G2.

The Windows receipt measures the tested scratch roots and CLI export DACLs and
declared native imports. It does not claim transient-file or browser-download
ACL coverage, complete effective access, dependency closure or a clean Windows
installation. Parent success is published only after disposable-account, profile
and staging cleanup. The evaluator retains failed attempts and rejects missing,
duplicate or retried rows. A completed measurement always records
`clinical_acceptance: false`.

## Historical receiving plan and rollback

The corrected ordinary qualification is recorded above. Execute the remaining
Windows standard-user qualification against its exact reviewed commit. Retain the
original four diagnostic measurements at `68eeb629` without rerunning them to
improve the score. Resolve actual qualification failures without suppressing assertions.
Then refresh the existing source-bound central privacy review and qualify the
final consumer. Historical receipts qualify only their recorded source. Keep the
original model diagnostic and failed execution evidence. Revert the Dictate
qualification additions against receiving main while preserving separately
received Workbench fixes; no end-user data or published binary is migrated.


## Final engineering verification and authorised archive

The later exact execution source `14ed7a47b0451655f6ff58fe456cb66fc62ffa14`,
tree `a6722474c9ecc6b6caacb95dccf03f42e46bbd19`, completed all engineering
qualification. The [final receipt](actions-qualification-final.json) preserves
the source, runtime, artifact and independent verification hashes. Ordinary
native/browser qualification passed on all three hosted platforms in
[run 49501275272](https://github.com/edithatogo/aegisworkbench/actions/runs/49501275272).

One reviewed dispatch from a separate, unmerged operator branch invoked the
existing guarded workflow once with the fixed expected source. The accepted
[manual run 49502592222](https://github.com/edithatogo/aegisworkbench/actions/runs/49502592222)
passed on attempt 1. No diagnostic was rerun. The actual Windows child had a
medium-integrity, non-administrator, non-elevated token; the parent and child
identity checks agreed. The observed protected application DACL and exact-account
read/execute grant allowed startup. The child entry hash matched the reviewed
Windows checkout and exited zero. All nine qualifier checks, all eight rendered
browser checks and mandatory write refusals for application/bootstrap/inputs/tools
passed. Three scoped private-DACL observations and zero remaining Dictate
temporary directories were verified; account, profile, staging and scratch cleanup
passed. The independent artifact verifier checked the 11,170-byte Windows ZIP,
SHA-256 `4fe7c49aaefa32a7d43868048740fb76e281123db64e18d0b48f9c7ffde44ae4`.
Parent observations are still not a full effective-access matrix; declared DLL
imports do not establish complete dependencies on a clean Windows installation.

The [actual security job](https://github.com/edithatogo/aegisworkbench/actions/runs/49501276262/job/152392086303)
used received central workflow `a4622dbe7995f3762ef1573d931e2a77c554a96f`
and runtime policy `572a25d70d3cd8533caac0c2d0f6236a20f15829`.
Independent receipt review verified exact source/rules/targets, 131 scanned
targets, 20 detected and reviewed local flows, zero blocking findings, eight
image controls and both Archive control labels. The unchanged checker rejects
nonempty scanner errors before emitting that successful summary. Wider image
advisory, deployment, release and redistribution holds are unchanged.

The complete API inventory for this source contains 48 checks: 43 successful,
five scoped skips, no pending or failed checks. Independent reviewers separately
verified Windows execution, the security artifacts and the full check inventory.
The completed automated implementation review remains attributed to `a2c953c`;
the later `14ed7a47` change was only the independently verified central caller pin.
Earlier failed attempts and the earlier browser dispatch limitation remain
historical records, not rewritten successes.

The owner explicitly approved: "Archive the completed engineering work and carry
G2 unchanged into a linked deployment-acceptance track." The engineering record
is therefore completed and archived in place, preserving the four frozen input
bytes and paths. The linked
[Workbench acceptance track](../../../../../conductor/tracks/dictation_deployment_acceptance_20261215/index.md)
owns unchanged G2 and remains blocked with verification not run. Hosted synthetic
microphone, public-audio and standard-user evidence does not satisfy physical
microphone, managed-device or representative documentation acceptance.

This closure changes only documentation, planning and compact evidence. Its own
exact source must pass the unchanged receiving checks in the archival follow-up
linked from PR 148 after the central receipt is refreshed and received; the `14ed7a47` jobs are not relabelled as
executions of a later closure commit. The original rollback boundary is unchanged.


## Concurrent receiving reconciliation

PR 148 was received as `00671bf7304776d4ab9ae3ce0cff5b5f1def580b` while
its separately prepared archival closure was being qualified. The received
merge tree is exactly `a6722474c9ecc6b6caacb95dccf03f42e46bbd19`, matching
`14ed7a47`; the archive proposal was not included in that merge. Preserve both
that received history and the reviewed archive proposal at `3d856d4b`.

Central PR 474's original `13586e5d` head completed all 21 checks, the full
2,393-case hosted policy suite and both independently verified image artifacts.
The actual main-image log checked out that head, passed the unchanged source
selector and bound its receipts to direct source parent `35268d7c`. The raised
ancestry review cited a different checkout; the exact published graph and actual
job establish the required relationship. These remain historical qualifications
at their recorded source and base.

Central main subsequently advanced through PR 475, and PR 476 owns a concurrent
Workbench source-receipt integration. Neither its fingerprint nor the original
archive-only fingerprint qualifies their combined source. Coordinate one writer
for the final shared receipt, preserve the received observer work and separately
owned dependency proposals,
and require current-source review and normal receiving checks. No source-binding
rule, workflow or acceptance criterion is weakened to combine the work.
