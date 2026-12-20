# Local verification record

## Restoring the required security workflow on 20 December 2026

The functional review closed at `65163b8`. Workbench main at `5063a79`
had a disabled Security gates workflow and only a checkout in its Gitleaks
job. After re-enabling the workflow, the live main rules still listed the
same 14 required checks and default CodeQL remained configured.

The proposed workflow uses the existing checksum-verified Gitleaks 8.30.1
installer from the pinned repository standards revision. It scans history
reachable from the tested commit, including merges, with redacted output
and the repository configuration. The local run found no leaks. A regression
test checks that both the history scan and the two CodeQL threshold checks
still run. GitHub default setup owns CodeQL alerts. Its
[duplicate upload restriction](https://docs.github.com/en/code-security/reference/code-scanning/sarif-files/troubleshoot-sarif-uploads/default-setup-enabled)
allows the local SARIF checks to stay independent of alert publication.
The malformed and failed scan tests still require refusal. The rules and
the medium severity threshold are unchanged. Require hosted results for
the exact candidate before integration.

## Motion OCEL JSON fields received on 19 December 2026

Dates in this entry use UTC. [Policy #613](https://github.com/edithatogo/repository-standards/pull/613) merged at
`fbaba1cfa805bdb6c22875b2809c163aa4e3b70d`. The shared base advanced during review. The two-file change
matched the reviewed patch byte for byte after receiving #606. On the
updated base, the local and hosted gates passed all 292
modules on Python 3.15.1. Each ran 3,664 tests with
62 local skips and 81 hosted skips. The
[image check](https://github.com/edithatogo/repository-standards/actions/runs/50494915588) confirmed eight controls and six
backports with zero ignored matches. All ten policy push workflows passed.

[Workbench #169](https://github.com/edithatogo/aegisworkbench/pull/169) preserved the five commits at
`f76f42a259c24b4595efe720f37e515a18753be5`. Two reviewers checked the change. All 14 required checks passed.
The merged tree matched the PR. The strict scan matched all 22 reviewed
outputs across 136 targets. All 62 Motion tests passed on Python 3.15.3.
The parent suite ran 232 tests with three skips.

The [macOS ARM64 bridge check](../modules/aegis-motion/conductor/verification.md#ocel-json-field-preservation-on-19-december-2026)
reproduced 33 controlled refusals with exit 1 and empty output across
11 unexpected field locations and three export formats. Sparse valid
inputs still passed. The bridge source, manifests, preparation script and
native test matched the received tree in the Workbench source archive
and all five portable cores after accounting for Windows line endings.
The optional executable requires separate selection and verification.

All 14 push and eight qualification workflows passed. GitHub cancelled
the read-only conflict check before any job ran. It passed on a single
rerun at the same revision. Each hosted platform
passed 14 native checks, nine browser workflows and 11 fictional dictation
browser checks. The private signature covers two source archives and five
portable cores. Offline tests ran on macOS ARM64, Linux ARM64 and Linux
x86-64 under Rosetta. Windows test media matched the selected ZIP.
The NAS account still lacked KVM access on recheck. The offline Windows
guest test remains open. The [beta ledger](beta-readiness.md#qualification-and-release-gates)
retains the remaining acceptance decisions. Publication stays on hold.

The separate [numeric check](../modules/aegis-motion/conductor/verification.md#ocel-json-numeric-import-on-19-december-2026)
remains local and outside the signed selection. Both reviewers caught
loss of exact digits on JSON export. The corrected bridge passed 24
controls across two imports and refused 54 lossy conversions. Ordinary
fractional floats retain binary64 precision. Roll back the two numeric
commits together. Revert the field integration with its policy binding
and repeat qualification if the received change needs rollback.

## Motion Kairos FIFO handoff received on 19 December 2026

[Policy #612](https://github.com/edithatogo/repository-standards/pull/612) merged at
`00fdc19e6aad5fa5dfd3fe082b4557a8065cd87c`. The local and hosted gates passed all 291 modules.
Each ran 3,650 tests with 62 local skips and 81 hosted skips. The
[image check](https://github.com/edithatogo/repository-standards/actions/runs/50487636035) confirmed eight controls and six
backports with zero ignored matches. All ten policy push workflows passed.

[Workbench #168](https://github.com/edithatogo/aegisworkbench/pull/168) preserved the four commits at
`322665f980e45c867852d021b9a2f25c5126ed6f`. Two reviewers checked the change. All 14 required checks passed.
The merged tree matched the PR. The strict scan matched all 22 reviewed
outputs across 136 targets. All 61 Motion tests passed on Python 3.15.3.
The parent suite ran 232 tests with three skips.

The selected Motion source and numeric file matched the reviewed
[macOS ARM64 result](../modules/aegis-motion/conductor/verification.md#two-station-fifo-handoff-on-19-december-2026).
Kairos serial and parallel runs agreed on all five fictional arrivals.
Four completed service. One left the queue. The source revision stayed
unchanged. The relocated signed macOS ARM64 and both Linux cores
reproduced the tape and handoff JSON byte for byte with networking denied.
The portable core prepares inputs only. Real calibration and
workflow suitability remain open.

All 14 push and eight qualification workflows passed. Each hosted platform
passed 14 native checks, nine browser workflows and 11 fictional dictation
browser checks. The private signature covers two source archives and five
portable cores. Offline tests ran on macOS ARM64, Linux ARM64 and Linux
x86-64 under Rosetta. Windows test media matched the selected ZIP.
The NAS account still lacked KVM access on recheck. The offline Windows
guest test remains open. The [beta ledger](beta-readiness.md#qualification-and-release-gates)
retains the remaining acceptance decisions. Publication stays on hold.

The separate [OCEL JSON field check](../modules/aegis-motion/conductor/verification.md#ocel-json-field-preservation-on-19-december-2026)
remains local and outside this selection. Two reviewers checked the change.
A reviewer caught a test that could accept a crash. The corrected test
requires a controlled refusal with no output. All 62 Motion tests and 33
native refusal cases passed. To roll back, revert the field check and its
test separately. Revert the FIFO integration with its policy binding and
repeat qualification.

## Motion Petri-net coverage received on 19 December 2026

[Policy #610](https://github.com/edithatogo/repository-standards/pull/610) merged at
`dde46bf7603c9167ad262a3506234af24c00a4ed`. All 290 modules passed locally and on GitHub.
Both runs covered 3,641 tests with 61 local and 79 hosted skips. The
[image check](https://github.com/edithatogo/repository-standards/actions/runs/50478133290) confirmed eight controls and six
backports with zero ignored matches. All ten policy push workflows passed.

[Workbench #167](https://github.com/edithatogo/aegisworkbench/pull/167) preserved the four commits at
`231351b558cab6c55827ad16dca3e04b38695df7`. Two reviewers checked the changes. All 14 required checks passed.
The merged tree matched the PR. The policy matched all 22 reviewed outputs
across 136 targets. All 57 Motion tests passed on Python 3.15.3.
The parent suite ran 232 tests with three skips.

The macOS ARM64 Rust4PM bridge and Motion CLI agreed on six fictional
cases. Three were held. The other three reached the reviewed final marking
with alignment costs of 0, 1 and 2. The second transition matched one
observed completion and occurred twice as a model move. These counts
describe only the paths checked.

All 14 push and eight qualification workflows passed. Each hosted platform
passed 14 native checks, nine browser workflows and 11 fictional dictation
browser checks. The private signature covers two source archives and five
portable cores. Offline tests ran on macOS ARM64, Linux ARM64 and Linux
x86-64 under Rosetta. A fresh Linux ARM64 run passed after interruption of the first container.
The earlier CLI rate limit left the PR unchanged before readiness was confirmed.
The Windows test media matched the selected ZIP.
The NAS account still lacked KVM access on recheck. The offline Windows
guest test remains open on this revision. The [beta ledger](beta-readiness.md#qualification-and-release-gates)
retains the other acceptance decisions. Publication remains on hold.

Two reviewers checked the separate [FIFO handoff](../modules/aegis-motion/conductor/verification.md#two-station-fifo-handoff-on-19-december-2026).
All 61 Motion tests passed. Serial and parallel Kairos traces agreed for
five fictional arrivals. This change remains local and outside the signed
selection. Revert it separately if needed. To roll back coverage, revert
its Workbench integration and corresponding policy and repeat qualification.

## Motion object relationships received on 19 December 2026

[Policy #609](https://github.com/edithatogo/repository-standards/pull/609)
merged at `d12fd1ad4113a3307bf91b8b4e24af627e699518`. All 290 modules passed
locally and on GitHub. Both runs covered 3,641 tests with 61 local and
79 hosted skips. The [image check](https://github.com/edithatogo/repository-standards/actions/runs/50472564801)
confirmed all eight controls and six backports with zero ignored matches.
All ten policy push workflows passed.

[Workbench #166](https://github.com/edithatogo/aegisworkbench/pull/166)
preserved the four commits at `2b1dc509316b813baab2d61db0935405c151228b`.
Two reviewers checked the scope. All 14 required checks passed on the PR.
The merged tree matched the PR. The pinned scan matched the 22 reviewed
outputs across 136 targets. All 54 Motion tests passed on Python 3.15.3.
The parent suite ran 232 tests with three skips. The selected macOS ARM64
bridge preserved two qualifiers on a directed pair through XML and SQLite.
Compressed XES retained the declarations.

All 14 push and eight qualification workflows passed. Each hosted platform
passed 14 native checks, nine browser workflows and 11 fictional dictation
browser checks. The verified private signature covers two source archives
and five portable cores. The selected offline packages ran on macOS ARM64,
Linux ARM64 and Linux x86-64 under Rosetta. The Windows test media matched
the selected ZIP. The NAS account still lacked KVM access on recheck.
No offline Windows guest result transfers to this revision. The
[beta ledger](beta-readiness.md#qualification-and-release-gates) retains
the remaining acceptance decisions. Publication remains on hold.

Two reviewers approved the separate [model coverage counts](../modules/aegis-motion/conductor/verification.md#petri-net-coverage-on-19-december-2026).
All 57 Motion tests passed. The counts describe verified paths from
fictional cases. They remain local and outside the signed selection.
To roll back, revert the coverage change separately. Revert the
relationships change with its matching policy and repeat qualification.

## Motion object histories received on 19 December 2026

[Policy #595](https://github.com/edithatogo/repository-standards/pull/595)
merged at `7b46f9312c78723e7bc92e740c46d198b7d36a84`. The original
image review blocked CVE-2026-147483. The reviewed producer applied
the upstream CPython 3.15 patch. The [image check](https://github.com/edithatogo/repository-standards/actions/runs/50463152664)
verified all eight controls, six backports and zero ignored findings.
All 290 policy modules passed. Local and hosted runs each ran 3,602 tests
with 61 and 79 skips respectively. All ten policy push workflows passed.

[Workbench #165](https://github.com/edithatogo/aegisworkbench/pull/165)
preserved the four reviewed commits at `c55afeb9184bff550aad3af87b348889c364df20`.
The merged tree matched the PR and all 14 required checks passed.
The first Windows Archive baseline timed out during a fictional station
debug test. The robots test passed. [One Windows rerun](https://github.com/edithatogo/aegisworkbench/actions/runs/50465040931/attempts/2)
passed on the same commit with the original timeout. During main qualification,
a Firefox transfer ended early and two downloads of the pinned Bash source
timed out. Each affected job passed on one rerun with unchanged inputs.
The pinned policy
matched 22 reviewed outputs across 136 files. OpenGrep 2.2.0 reports a
further Archive catalogue console output on both the base and the PR.
Reconcile it before changing the pinned 2.0.0 scanner.

All 52 Motion tests passed on Python 3.15.3. The parent suite ran 232
tests with three skips. The selected macOS bridge preserved typed object
histories through XML, SQLite and compressed XES. All 14 push and eight
qualification workflows passed. Each hosted platform passed 14 native
checks, nine browser workflows and eleven fictional dictation browser checks.
The private signature covers two
sources and five portable cores. The offline receipts matched on macOS
ARM64, Linux ARM64 and Linux x86-64 under Rosetta. Verified Windows media
and hosted checks leave the offline guest and managed-device gates open.
SSH worked after the NAS reboot. The account still lacked KVM access on
recheck, so the guest stayed stopped.
The [beta ledger](beta-readiness.md#qualification-and-release-gates)
retains the remaining device, accessibility, privacy and rights decisions.
Publication, tags, drafts and Pages remain on hold.

Two reviewers checked the separate [object relationships](../modules/aegis-motion/conductor/verification.md#object-relationships-on-19-december-2026)
change. All 54 Motion tests passed. These relationships remain local and
outside the signed selection. To roll back, revert that change separately
and preserve the original documents and receipts.

## Paired task labels received on 19 December 2026

[Policy #585](https://github.com/edithatogo/repository-standards/pull/585)
merged at `434deed3981d4250ef60c3962bb896bb771f74e1`. The refresh after
#584 preserved the reviewed two-file change. Another session merged it
after all three required checks passed. Both image checks passed before
the Workbench push. The image evidence verified seven backports with zero
ignored matches. Both policy suites ran 3,531 tests with 61 local and
79 hosted skips. All ten policy push workflows passed.

[Workbench #164](https://github.com/edithatogo/aegisworkbench/pull/164)
preserved four commits at `156ef9ce20cd71f00dcfc09f8939123bbb6218ac`.
Two reviewers checked the comparison and policy. All 14 required checks
passed and the received tree matched the PR. The strict scan matched
22 reviewed outputs across 136 files. All 48 Motion tests passed on
Python 3.15.3. The parent suite ran 232 tests with three skips.
The offline fictional comparison counted one regression on the second
actor, rejected swapped reviews and left the recording unchanged.
The result does not establish reviewer independence or real-world accuracy.

All 14 push and eight qualification workflows passed. Each hosted platform
passed 14 native checks and nine browser workflows. The private signature
covers two sources and five portable cores. The selected offline receipts
matched on macOS ARM64, Linux ARM64 and Linux x86-64 under Rosetta.
Verified Windows media and hosted checks leave the offline guest and
managed-device gates open. The [beta ledger](beta-readiness.md#qualification-and-release-gates)
retains the remaining device, accessibility, privacy and rights decisions.
Publication, tags, drafts and Pages remain on hold.

The separate [object-history work](../modules/aegis-motion/conductor/verification.md#typed-object-observations-on-19-december-2026)
is local and outside this selection. Two reviewers checked the change.
All 52 Motion tests passed after correcting a false conflict for equivalent
UTC values. Revert that implementation separately if necessary and retain
the original inputs and verification records.

## Motion label evaluation received on 19 December 2026

[Policy #580](https://github.com/edithatogo/repository-standards/pull/580)
merged at `4eae5b37a250773a3bdb20fc351e54d5c8065598`. The repository
received the same two-file change after the maintenance merge. All three
required checks passed before another session merged the PR. Both remaining
image checks subsequently passed, including seven verified backports with
zero ignored matches. The refreshed local and hosted policy suites each ran
3,508 tests with 61 and 79 skips respectively. All ten push workflows passed.

[Workbench #163](https://github.com/edithatogo/aegisworkbench/pull/163)
preserved all four commits at `42cc7976bdcae682aeb2ab0b4de58947b6574b3e`.
Two reviewers checked Motion and its source binding. All 14 required checks
passed. The received tree matched the PR. The strict scan matched all 22
reviewed outputs across 136 files. All 46 Motion tests passed. The parent
ran 232 tests with three skips on Python 3.15.3. The offline fictional run
rejected both swapped references and preserved the recording.

All 14 push workflows and eight qualification workflows passed. The Ubuntu
acquisition job first lost its TLS connection during a pinned wheel download.
One failed-job rerun verified that wheel with the original digest. Three
hosted platforms each passed 14 native checks and nine browser workflows.
The private `v0.1.0-beta.1` signature covers two sources and five portable
packages. Offline receipts matched on macOS ARM64, Linux ARM64 and Linux
x86-64 under Rosetta. Hosted Windows checks and verified guest media leave
the actual offline Windows guest and managed-device gates open.

The [paired map comparison](../modules/aegis-motion/conductor/verification.md#comparing-activity-maps-on-19-december-2026)
is local and outside this inventory. It reveals a lost match in a tie.
All 48 local Motion tests passed. Two reviewers checked the outcome counts.
This evidence does not establish real-world task accuracy. Preserve reviews
and revert the comparison separately if needed. The [beta gates](beta-readiness.md#qualification-and-release-gates)
remain in force. No tag, release, draft or Pages deployment was created.

## Abstention controls received on 18 December 2026

[Policy #573](https://github.com/edithatogo/repository-standards/pull/573)
merged at `49d8a47ce68ba703d32e8e31fb812985a84432d2` after all three
required checks passed. [Hosted policy tests](https://github.com/edithatogo/repository-standards/actions/runs/50302792242)
passed all 270 modules. On macOS, the Conductor module exceeded the
parallel runner's 180-second limit, including in isolation. All 114
cases passed directly in 211 seconds. The documented local test command
then ran 3,426 tests with 61 skips and no failures. The deadline stayed
unchanged. All ten policy workflows on main passed.

[Workbench #162](https://github.com/edithatogo/aegisworkbench/pull/162)
merged at `8db88016aa9b0c007a892d5b3d6746ae790a7744` after all fourteen
required checks passed. Both merged trees matched the reviewed versions.
The local suite ran 232 tests with three platform skips. The
[security check](https://github.com/edithatogo/aegisworkbench/actions/runs/50308018167)
passed. Local verification matched 21 flows across 136 files. Both
[abstention comparisons](./tracks/functional_followup_20261218/verification.md#local-abstention-trial)
reproduced their counts on main. The optional 0.30 setting lost 625
covered answers on reserved articles and remains off by default.

Qualification finished on 19 December in Brisbane. All fourteen push
workflows, eight qualification runs and the last
reconciliation passed. The private signature and five runtime receipts
matched the selected packages. The inventory covered both sources and
[all five portable cores](https://github.com/edithatogo/aegisworkbench/actions/runs/50308070340).
Offline tests passed on macOS ARM64, Linux ARM64 and Linux x86-64 under
Rosetta. Hosted standard-user tests passed. The Windows guest, Intel Mac
offline test, physical microphone, managed-device policy, accessibility
and owner privacy and redistribution decisions remain open. No release
was published.

### Local Motion evaluation

The [task label comparison](../modules/aegis-motion/README.md#evaluate-task-label-suggestions)
at `842ece1` is outside that inventory. In an offline CLI check with
two fictional actors, swapping either actor's review failed. Both correct
reviews scored the expected suggestions and session health was unchanged.
See the [module tests and limits](../modules/aegis-motion/conductor/verification.md#task-label-evaluation-on-18-december-2026).
A new source binding is required before integration.

## Passage evaluation received on 18 December 2026

[Policy #571](https://github.com/edithatogo/repository-standards/pull/571)
merged at `d39c9966ec8f5f24be9cc4ee40e39c21d60ede4b` after its three required
checks passed. Both optional image checks finished after the merge.
[Image evidence](https://github.com/edithatogo/repository-standards/actions/runs/50292766551)
verified seven backports with zero ignored matches. All ten policy
workflows on main passed before the Workbench push.

[Workbench #161](https://github.com/edithatogo/aegisworkbench/pull/161)
merged at `284fbbafe18298d4b53117dd594896463f2f5135`. The four reviewed
commits and the workflow pin are ancestors. Both repositories received
the exact reviewed trees. All fourteen required checks passed. The
[security workflow](https://github.com/edithatogo/aegisworkbench/actions/runs/50296267346)
and local checks agreed on 21 reviewed flows across 136 files with no
blockers. Local tests ran 228 cases with three platform skips.

All fourteen push workflows and eight qualification runs passed.
Seven earlier reconciliations were superseded. The final reconciliation succeeded. [Browser checks](https://github.com/edithatogo/aegisworkbench/actions/runs/50296266535)
covered nine fictional workflows per platform. The prior manual keyboard
checks remain specific to `d858f23`. The [portable builds](https://github.com/edithatogo/aegisworkbench/actions/runs/50296323236)
and [native checks](https://github.com/edithatogo/aegisworkbench/actions/runs/50296294258)
matched the selected revision. The private signature covers the hashes
of both sources and all five portable packages. Offline runs matched
on macOS ARM64, Linux ARM64 and Linux x86-64 (under Rosetta).
The Windows standard-user jobs passed on hosted runners. A new guest
run, offline Intel Mac, managed-device and microphone acceptance,
assistive technology and owner privacy and redistribution decisions
remain open. There was no publication.

The [abstention trial](./tracks/functional_followup_20261218/verification.md#local-abstention-trial)
is separate from this signed revision.

## Dictation verifier received on 18 December 2026

[Policy #569](https://github.com/edithatogo/repository-standards/pull/569)
merged at `de852e35e0edb04183fb840259d960e0d10e7591` before
[Workbench #160](https://github.com/edithatogo/aegisworkbench/pull/160)
merged at `9b455310856a41cccca74a54c322356652928a56`. The reviewed and merged
trees matched. All three required policy checks and fourteen required Workbench
checks passed. The [security workflow](https://github.com/edithatogo/aegisworkbench/actions/runs/50286294466)
passed. The local check matched 21 reviewed flows across 135 files with no
blockers. The [image review](https://github.com/edithatogo/repository-standards/actions/runs/50279755471)
verified seven backports with no ignored matches.

All ten policy and fourteen Workbench push workflows passed. All eight
additional Workbench runs passed. The main check list recorded 66 successes
and six conditional skips. Seven reconciliation runs were superseded and
the last succeeded. Local tests ran 222 cases with three platform skips.
The [receiving review](./tracks/dictation_acceptance_preparation_20261215/review.md#receiving-review-for-pr-160)
distinguishes the historical Windows pair from this verifier revision.

[Portable builds](https://github.com/edithatogo/aegisworkbench/actions/runs/50286360748)
and [native checks](https://github.com/edithatogo/aegisworkbench/actions/runs/50286333036)
passed. The private signature covered both source digests and all five
portable digests. The versioned Archive source matched a second Git export.
Offline receipts matched on macOS ARM64, Linux ARM64 and Linux x86-64
under Rosetta. Hosted standard-user Windows checks passed. The new Windows guest
and offline Intel Mac checks remain open. The [browser run](https://github.com/edithatogo/aegisworkbench/actions/runs/50286293862)
covered nine fictional workflows per platform. Manual keyboard evidence
remains specific to `d858f23`. Assistive technology, device qualification,
redistribution and publication remain open.

## Functional follow-up on 18 December 2026

[PR #159](https://github.com/edithatogo/aegisworkbench/pull/159) merged at
`d858f2367f91e0d6d36331eff0613a5ef4266edb`. All twelve original commits and
the pin to [policy #562](https://github.com/edithatogo/repository-standards/pull/562)
are present. The [receiving checks](./tracks/functional_followup_20261218/verification.md#receiving-checks-for-pr-159)
cover this revision and its private seven-package inventory. The previous
Windows guest result below applies only to `82e9a69`. The
[offline dictation verifier](./tracks/dictation_acceptance_preparation_20261215/review.md#offline-source-comparison)
first appears in the later signed inventory at `9b45531`.

## Receiving baseline on 18 December 2026

[Main at 82e9a69](https://github.com/edithatogo/aegisworkbench/commit/82e9a69fb82b0ef13c47a9b876f2a2184ae39af2) contains the 54 original commits, the integration fixes (#149), gate and export repairs (#151 and #153), dictation preparation (#152), console fixes (#154 and #157), Motion dependency repair (#155), signed inventory verification (#156) and release instructions (#158). All 14 required checks passed. The hosted readback found 67 successful checks and six conditional skips. No Workbench PR was open at reconciliation.

The [offline caller](https://github.com/edithatogo/aegisworkbench/actions/runs/50070337616) passed against [policy #561](https://github.com/edithatogo/repository-standards/pull/561) at `eb9b548`. The downloaded ZIP digest, consumer, policy and eight image controls matched. Scout and application checks passed with 20 reviewed findings and zero blockers. See [Archive T4](../modules/aegisarchive/conductor/tracks/workflow_reconciliation_20261127/plan.md).

[Portable builds](https://github.com/edithatogo/aegisworkbench/actions/runs/50070441692), [native checks](https://github.com/edithatogo/aegisworkbench/actions/runs/50070474406), [browser journeys](https://github.com/edithatogo/aegisworkbench/actions/runs/50070336773) and [synthetic dictation](https://github.com/edithatogo/aegisworkbench/actions/runs/50070628813) passed for this revision. The private rehearsal verified the detached signature on the inventory of two source archives and five portable cores before and after testing. All 151 entries in the private qualification checksum record verified again on 18 December.

Offline checks covered macOS ARM64, Linux ARM64, Linux x86-64 under Rosetta and a non-elevated Windows 11 Pro AMD64 guest without a network adapter. All 31 Windows components were present. Seventeen checks passed and the POSIX-only check skipped. Intel macOS has hosted evidence only. No managed-device, physical microphone or clinical acceptance follows. No publication was performed. Any change needs fresh source review and package evidence.

## Historical verification from November 2026

Date: 2026-11-28 (Australia/Brisbane). Runtime: Linux, Python 3.12.14; Archive also Node 24.22.3. No native Windows/macOS, actual mailbox/calendar account, model inference or desktop recording was tested.

| Scope | Command / evidence | Result |
| --- | --- | --- |
| Archive full baseline | Child track `module_composition_20261128/evidence.jsonl` | 393 Python tests with 12 capability skips; 19 station checks; 96 JavaScript tests |
| Archive independent regression | `python -B -m unittest tests.test_module_storage tests.test_module_mcp -v` | 2 actual relocated/isolated subprocess tests passed |
| Knowledge | `python -B -m unittest discover -s tests -v` in child | 7 passed, including actual transactional/replay/withdrawal/scan/delta/read-only-health behavior |
| Forge | `python -B -m unittest -v` in child | 4 passed after independent receipt-order and ZIP reserved-path corrections |
| Motion native-free profile | Child acceptance and external schema validator | 3 passed, including corrected null task/provider response cases; XES and OCEL positive exports accepted and intentionally broken controls rejected |
| Parent integration and integrity boundaries | `python -B -m unittest discover -s tests -v` | 4 passed, including Knowledge → Motion → Forge and unchanged health database bytes |
| JSON Schema documents | `Draft202012Validator.check_schema` | Both schemas valid |
| Repository skills | Skill creator `quick_validate.py` | Three valid; process skill forward-tested with synthetic artifacts in a fresh agent context |
| Doctor | `python -I -B workbench.py --data-root <temporary-root> doctor` | Real gitlinks matched; capability results were reported without installs or native qualification claims |

Parent independent review reproduced four issues before correction: failed integrity still launching diagnostics, abbreviated root flags, directory symlink acceptance and writable health initialization. A focused re-review reran parent 4/4 and Knowledge 7/7 and found all four corrected.

Motion's external XES schema qualification initially failed and the exporter was corrected; its validator was not weakened. The published OCEL schema URL was unavailable, so the author's original specification PDF schema and its extraction provenance are recorded in Motion's `conductor/verification.md`. These are bounded structural checks, not formal standards certification.

Hosted CI, GitHub publication, the selected Python 3.15.2 distribution, actual provider dependencies and target-account policy remain separate gates. The source export includes no native runtimes or models.

Motion independent review additionally corrected explicit null task references and malformed Mailweft response objects. The provider adapter's output-size check is accurately documented as post-completion, with no memory/process resource isolation; native provider admission remains an open gate.

## Relocated distribution acceptance

The committed parent exported 710 regular source files with exact module revisions and SHA-256 inventory. The application directory was renamed to a path containing spaces. With `PATH` empty (so Git and optional tools were unavailable), the exported verifier passed, all four parent integration tests passed, and verification passed again with unchanged inventory. All test data stayed outside the application. The interpreter was the host's existing Python 3.12.14; no interpreter or native runtime was bundled or certified by this test.

Final child pins: Archive `313b52b4da30fc1ccfdc55842c201388cbea47d3`; Knowledge `990630d40c2e095b6f4d9284adefa7cdd8201dbe`; Motion `e0c79cc5ed1b7bc7e26eb087d6db859e9892b3ba`; Forge `1f806d938541e44b4158fdc7f26c541711670f44`. The parent revision is recorded automatically in each exported release manifest.

## Continuation: censored observation snapshots

On Linux, Python 3.13.5 and Git 2.47.3, Motion commit `89f007756be601ace1cbb7aa0297f4f565428063`
passed its four tests (no skips). The parent verified all four gitlinks and
passed its four existing cross-module tests (no skips). No native provider,
mailbox, calendar or target-device access was exercised. Archive remains pinned
at its prepared composition commit; GitHub main was independently rechecked
at `874685617389121d5e37ae2ef496e98577143f21`. The four new remote repositories
and Archive composition branch were not found. Hosted publication remains held.

## Revision 3: accepted Ponytail repairs

Date: 28 November 2026 (Australia/Brisbane). Runtime: Linux, Python 3.12.14,
Git 2.56.1; Archive JavaScript tests used Node 24.22.3.

| Scope | Result |
| --- | --- |
| Archive actual-process regressions | 15 focused composition/packaging tests passed. Unchanged relocated package starts with --verify even without -B; changed/missing files, missing/empty package manifests and empty source checksum templates refuse. |
| Archive final full baseline | 395 Python tests OK with 12 existing capability skips; 19 station tests passed; 96 JavaScript tests passed. Leak, profile, compilation, help and whitespace checks passed. |
| Knowledge | 10 tests passed, zero skips. Three new tests failed first; final checks include real HTML-only EML search, plain preference, malformed-body refusal, whole-page Graph atomic failure and private-root exclusion. |
| Motion | 4 tests passed, zero skips. Extended the existing negative test with three failing-before-repair ActivityWatch type cases; each now produces JSON ValueError/exit 2 with no output directory. Censoring/export behavior is unchanged. |
| Forge | Existing 4 tests passed, zero skips after replacing the hash loop with hashlib.file_digest; execution/receipt guards unchanged. |
| Parent | Four gitlinks verified and all 4 cross-module/integrity tests passed. |
| Independent review | Knowledge repair accepted after additional canonical-path controls. Archive/parent reviewer found startup bytecode writes, which were reproduced and repaired; independent fresh-package recheck then found zero .pyc files and an unchanged manifest. |

The interpreter fallback now points outside application inventory at
../runtime/python/python.exe. Its batch execution on Windows remains unqualified;
the package's relocated native-free acceptance is recorded with delivery artifacts.
The unused future artifact-reference schema was removed; the implemented tranche
schema remains. The five recommended cuts remove 29 source/schema lines before
counting the separate defect guards and regressions.

Current child revisions:

- Archive: 31f3b1a739369992d3aeb5c19574de29847d5267
- Knowledge: 8bf456b9055b853ecf185f8093349b862f0c0778
- Motion: 4e2700a648ff1e1bb3f726f1c1b0fab1b58abe83
- Forge: f0ab5cf00e9baa231c6fcbfdb76d29616b6aa83e

No personal source data, live account, model inference or native automation
provider was exercised. External XES/OCEL validators were not rerun because
exporters are unchanged. New hosted repositories, publication/CI and actual
standard-user device acceptance remain open. Archive records local repair
completion as T3; its hosted acceptance remains T4.

## Revision 4 — Knowledge and shared evidence

Linux / Python 3.13.5. Knowledge 18 tests passed, zero skips. Five new tests initially failed (missing functions/old record bound); the damaged-index negative control also failed before the refusal guard. Verified Graph scope/continuation, Gmail baseline/history/deletion and account checks, Google Calendar terminal sync token, 2,002-record FTS scale, current revision withdrawal, complete-scan missing proposals, and observed calendar union. Optional parser test verified explicit unsupported/failed status, not actual PDF/Office extraction.

Parent: six tests passed in the combined invocation before the tool timeout, and the existing seventh cross-module test passed separately (14.020 s). Tests include selected Motion and Forge evidence, tamper refusal, unselected collection exclusion, live Archive policy withdrawal, explicit derived-index repair with authoritative table rows unchanged, and existing integrity/replay tests. No hosted or independent reviewer acceptance claimed.

Native iCalendar packages were unavailable (PyPI acquisition failed); no custom recurrence parser added. Graph/Gmail/Google Calendar HTTP protocol logic was exercised with synthetic provider responses only. No real credentials, native accounts or actual model/device runs.

## R6 local Forge and composition verification

Linux, Python 3.13.5, Git 2.47.3, uv 0.10.0. Forge 11/11 tests passed.
The five initial new tests failed before implementation; extra regressions
reproduced empty existing ledger reinitialization and a newly occupied worktree
destination. Both passed after bounded repairs. A synthetic locked project
created its local environment offline without changing its lock. Real Python
Playwright 1.57.0 and Chromium 144.0.7559.96 executed the synthetic example as
uid 1000 with Chromium sandbox enabled; an exact repeat reused its receipt.
Parent targeted Forge→Motion→Knowledge plus damaged-ledger health regression
failed before timing propagation and passed afterwards. No actual agent,
Windows/UI, local model, user account or hosted workflow was exercised.
Forge commit: 96c5abeeb226a9adef7f74d21bb0e55966fca0f7. Other child pins unchanged.
Full-suite/export/restoration evidence accompanies the R6 delivery archive.

## R8 bounded advancement

Retained the four exact R7 child pins. Added parent-level extractive scoped graph context and candidate relationships, optional existing model-hybrid route, frozen-cohort per-case evaluation/guard and local bearer-protected console. Actual scikit-learn 1.8.0 on eight fictional labelled cases: TF–IDF/LSA/logistic pair reranker MRR@3 and recall@3 1.0; multinomial NB 7/8, logistic classifier 6/8. Authored smoke dataset, not an independent or production benchmark. Native generation runner prepared but not executed; no weights/runtime. Reviewed native process CLI contracts and smoke oracles; missing binaries prevent native execution. Windows device unavailable; readiness preflight is not qualification. Hosted publication blocked, no remote mutation. Remaining criteria in `docs/R8_ACCEPTANCE.md`; actual test logs accompany delivery.

## R10 workflow relocation and hosted provider follow-up

The owner expressly requested exact migration publication, owner coordination, workflow path migration and qualification before a history-preserving merge. The exact R9 history and all four imported module trees remain unchanged beneath the R10 follow-up. All ten remaining workflow definitions now exist at root. Static YAML parity compared triggers, job identities, permissions and pinned actions with the preserved originals. Measured mirroring explicitly holds on the old standalone-root snapshot boundary pending owner adaptation. The release preview builds both standalone Archive and complete Workbench source archives; no runtime binary distribution or release upload is claimed.

- #91: exact head `31dfbbf2c61d1298691d4885a663a21e20af5558`; offline-security cancelled, no submitted independent review. Coordination comment `7249376149`.
- #105: exact head `ac8c9c7f49a585da83476e7e534b1782d3e11b1b`; privacy check succeeded, Linux locked acquisition failed with `runtimes_complete:false`, Windows acquisition succeeded; no submitted independent review. Coordination comment `7249376555`.
- #107: exact head `ef6d951fbb269643ee5d9f048c6ad6c78deda5b4`; native Mailweft/Rust4PM five interoperability tests and direct synthetic OCEL known answer passed ([job](https://github.com/edithatogo/aegisarchive/actions/runs/46196894448/job/141140038734)). Receiving Workbench gate explicitly did not run. Coordination comment `7249376919`.
- #109: exact head `4b58bef89910c73a9e136c0eb3cfd02cff4b5afe`; [run](https://github.com/edithatogo/aegisarchive/actions/runs/46215355416) passed three native provider jobs. Dapane 79 native tests and valuation 150.00; Kairos two replays matched order [1,2,4,3] and summary hash `1d53b73b244a84de`. Pinned BGE (Q8 GGUF) on the eight fictional holdouts: recall@3 0.9375, MRR 1.0, nearest-label accuracy 1.0, median 9.91 ms. Scout (Q4_K_M GGUF) executed six generation requests with 0/6 exact matches; raw answers not retained (only hashes), so no diagnosis or promotion. No neural cross-encoder, generated-code execution, real-source evaluation or agent sandbox qualification. All fourteen required check contexts succeeded on #109's provider-only Archive head, not the imported monorepo.

Authenticated exact-history transport remains unavailable here. Do not claim the migration is published, protected receiving-head CI ran, the other owners have acknowledged the handoff, or that managed-device/native agent acceptance is complete.

## Local R11 intake after the privacy merge

The R11 Git bundle downloaded from the producing ChatGPT conversation matched
SHA-256 `a1668902fb954c9cdd3a871522f6ab8af75789cca46d4b890b207e7efda96eef`.
Git verified commit `e09d437680e8e8c5843b6b10429eb9f8b5415cd3`, all five
original heads and four initial import trees, 396 reachable commits and zero
gitlinks. The redacted Gitleaks scan reported zero findings in the incoming history.

Local receiving commit `e861615e5671f3aaf313318580368e9e52015d77` has R11 and
main `46b642cd0b9c0d459f3f09292e02994c356d67e2` as parents. It carries the
merged privacy pin from PR #105 and the archived workflow receipts into the
relocated Archive module. The root staged checks reuse the exact configuration
from main. A trailing blank line was removed from the inactive nested workflow copy.

Local macOS Python 3.15.2 with a physical temporary directory passed 29
Knowledge, 10 Motion, 11 Forge and 24 Workbench tests. The receiving Archive
baseline passed 395 Python tests with 12 capability skips, 19 station tests
and 96 Node tests on Node 26.13.1. Profile, identifier, CLI help and workflow
lint checks passed. The first macOS run used the default temporary-directory
alias and exposed path assertion and strict symlink checks. The rerun
selected the physical path without changing the source guards.

The original publication gate names the earlier main revision. This intake
is local. The receiving workflow still needs the Python 3.15 Atheris
qualification, related PR reconciliation and its own GitHub and native
acceptance.


## Issue 108 receiving branch

The owner authorized the draft transfer against current main on 29 November
2026, followed by qualification and merge-commit integration. The receiver
incorporates base `1a99528e835ef44b564b0b359df3c7234deeb29e`; bundle
head `e09d437680e8e8c5843b6b10429eb9f8b5415cd3` remains exact ancestry.
Knowledge and Forge retain their prior trees. The optional macOS Study code
now lives with Motion. The Archive CLI and Conductor records moved with
Archive. Three snapshot files from #107 match the live Motion module bytes,
and the receiving workflow now calls those live files. The #109 assay uses
the same frozen cohort and model inputs at their relocated paths.

#105 is merged at `46b642cd0b9c0d459f3f09292e02994c356d67e2`. Its privacy
workflow and action pin are unchanged. #91 is held by its owner while the
locked image findings and isolated runner are addressed. Python 3.15 fuzz
and optional native packaging are tracked separately in #112 and #113.

The clean nested mirroring snapshot passed after the repair, and all 28
mirroring tests passed, including existing receipts from the standalone
layout and hidden source-change refusal. The macOS signed Study build
passed timing, review, storage, report and permission checks via the CLI.
On Python 3.15.2 the receiving suite passed 29 Knowledge, 10 Motion, 11
Forge and 24 Workbench tests. Both Workbench and standalone Archive source
archives matched their repeated builds. Hosted and device acceptance
remain open.

## Issue 108 hosted qualification update

The authenticated draft [PR #114](https://github.com/edithatogo/aegisworkbench/pull/114)
began at `54e31a1fe80a6692526f3d3008f280d6e09c1ae4` with all five original
heads reachable. A fresh remote clone verified the exact R11 ancestry.
The repository rename preserved GitHub repository ID `1357780061` and
the 14 required checks in ruleset `22326769`.

The owner merged #91 at `1891f524f5b9ea05856d84decf7b314339977478`.
The receiving branch preserves the merged caller with `enforce_ai: false`.
Offline enforcement remains held pending isolated runner and image
qualification. The #105 privacy caller remains byte-identical to its
merged version. The #112 Atheris runner passed on Python 3.15.2. Eight
source, lock and test files from #113 match the qualified portable files
after relocation into Archive. #113 passed all 14 required checks and
merged at `2cdca620a47f4129c414c0a99b5d3edca249f73e`.

The hosted Windows test verified a medium-integrity standard-user token,
the Workbench launcher and Archive CLI at `f3581b746bbd5627ec8c79687b965c04bf99470e`.
Release preview built both source archives and their provenance. Codecov
accepted the report after the rename. These receipts identify their
tested revision. [Windows acceptance](https://github.com/edithatogo/aegisworkbench/actions/runs/46261901975)
· [Source preview](https://github.com/edithatogo/aegisworkbench/actions/runs/46261901530)
· [Coverage](https://app.codecov.io/github/edithatogo/aegisworkbench/commit/f3581b746bbd5627ec8c79687b965c04bf99470e)

Independent review found that resolving the Archive directory could widen
the selected catalogue scope through a linked directory. The regression
failed on `f3581b7` and passed after adding a guard for the nominal Archive
directory while retaining canonical naming for valid Windows paths.

Three Archive CLI station fixtures timed out on hosted macOS at
`f3581b7`. The first listener used the standard HTTP server and performed
a reverse name lookup. A denied reverse lookup reproduced the startup
failure locally. The fixtures now use the existing numerical-loopback
server used by the real Archive station.

The root workflow audit disabled checkout credential persistence after
[alert 25](https://github.com/edithatogo/aegisworkbench/security/code-scanning/25).
The pinned action, permissions and job name are unchanged. The isolated
workflow scan went from one result to zero with ignores disabled.

## Issue 108 merge verification

PR #114 passed all 14 required checks on
`835deb1e2d89b8745e4f7fe4201898f3d15643c0` and merged at
`487b3eda7d9202eec3db552230309f8c4a55daf1` with the same tree. Both
merge parents, the exact R11 commit and the five original heads were
verified. Ruleset `22326769` retained its 14 required checks.
[Merge and checks](https://github.com/edithatogo/aegisworkbench/pull/114)

The module, browser and measured-mirroring matrices passed on the receiving
head. Code scanning reported zero findings for the PR. The hosted Windows
standard-user receipt verified a medium-integrity token and both launchers.
Two builds of the Windows USB package from the same pinned Python 3.15.2
archive verified 132 immutable files and produced the same archive digest
`2a95693534369f7556944fad63ec3749714865ebe6ea62670917f2cd86809bed`.
[Module acceptance](https://github.com/edithatogo/aegisworkbench/actions/runs/46263430457)
· [Browser acceptance](https://github.com/edithatogo/aegisworkbench/actions/runs/46263430456)
· [Measured mirroring](https://github.com/edithatogo/aegisworkbench/actions/runs/46263430494)
· [Windows standard user](https://github.com/edithatogo/aegisworkbench/actions/runs/46263621144)

The receiving Mac full-native attempt reached the Deep model's 300-second
deadline while the other 13 checks passed. A Mac-only retry was dispatched
on the identical merged source tree. This is separate from the three-OS
module and browser checks. [Mac native retry](https://github.com/edithatogo/aegisworkbench/actions/runs/46264249484)

## Archive diagnostics and local transport

OpenGrep 2.0.0 reproduced 21 findings on the 99 original Workbench scan targets.
The repair limits WARC warnings to failure types and record numbers, reports
fixed or typed status fields, and binds authenticated station requests and
offline replay to the local origin without following redirects. The
Node capture console retains its existing validated numeric station URL.

Python 3.15.2 ran 398 Archive tests with 12 capability skips and passed the 19
station checks. Node 24.22.3 passed all 102 Archive JavaScript tests, including
native capture, checkpoint recovery, and the off-origin rejection control. CLI
help, profile and leak checks passed. The source parent remains the rollback
point for this repair.

## Workbench Conductor root — 8 December 2026

Base `5284e42ab03af3b942de91e4ccfab120cd0c5174` was synchronised with remote
`main`. The monorepo migration moved Archive's Conductor context into its
module. The Workbench root still held a delivery roadmap and an accessibility
track, so the root needed its own index, context and registry.

The [root index](./index.md) now opens both the Workbench planning records and
the existing module entry points. On repo-local CPython 3.15.2, the installed
setup probe reported all five setup artifacts and no remaining setup step.
The status read followed the registry to the [accessibility plan](./archive/accessibility_statement_20261129/plan.md)
and found one pending acceptance task. The Workbench and Archive index links
resolved. The Archive issue form parsed with its existing field IDs and labels,
and its backlog, contract and sample track paths resolved.

The accessibility statement is on `main`. Its recorded acceptance still needs
reconciliation against AC3. Reverting the documentation change restores the
previous root layout while retaining the synced module trees.

## Archive terminal parity — 8 December 2026

The requested console actions use the existing crawler, station and WARC
reader. The [action map](../modules/aegisarchive/conductor/archive/archive_console_parity_20261208/action-map.md)
records the terminal commands, synthetic evidence and remaining boundaries.
The broader consolidation track retains its own original map and scope.

On repo-local CPython 3.15.2 and Node 24.22.3, the Archive baseline passed
400 Python tests with 12 capability skips, 19 station tests and 112 JavaScript
tests. The console suite passed 12 tests; the leak, CLI help and profile checks
passed. One new robots-policy fixture timed out on its first run; later isolated
and full runs passed without extending its timeout. Its cause was not proven.

In a clean checkout of `3821b578825fa4ef09e8cdfb76a6890d55ec262a`, Workbench
tree verification returned `ok: true` for Archive tree
`f71ed9dbd00ea6f594c5d7555c6c96089e3cb017`, and all 32 root synthetic tests
passed. The acceptance log SHA-256 is
`d859e8da3c859dcbe82cc90a42a47d83b5a2d8570235b96301b303559d642ecd`.
The completion commit adds Conductor records only. Target-device, browser
accessibility and hosted acceptance are not established by these local tests.
At that checkpoint the adapter required Node and the full source layout.
The [installed console](../modules/aegisarchive/docs/CLI.md#installed-wheel)
is now included in the locally tested wheel with Node supplied separately. The rollback base is `4fa24ea87fecb3e65379207f864ff02bd06bbafd`.

### Documentation catalogue and review

Both documents below are locally authored, unissued editions as committed in
`59d7adf1e8dc73ff3056a0549aef38ffa179dc95`, catalogued on 8 December 2026.
The date is the catalogue date, not an external publication date. Their source
is the maintained repository; the exact saved editions are identified by SHA-256:

| Document | SHA-256 |
| --- | --- |
| [Archive CLI guide](https://github.com/edithatogo/aegisworkbench/blob/59d7adf1e8dc73ff3056a0549aef38ffa179dc95/modules/aegisarchive/docs/CLI.md) | `d84a02cff8f91d39b4a5734c079c4b9b7b23b8809f090aa0c6b6a2e623e2a477` |
| [Console action map](https://github.com/edithatogo/aegisworkbench/blob/59d7adf1e8dc73ff3056a0549aef38ffa179dc95/modules/aegisarchive/conductor/tracks/archive_console_parity_20261208/action-map.md) | `c45c74811b63306503b59b122c1361e48cc2ed67f02b8b7c5fbcbbac764e7a5d` |

CiteWeft's deterministic core at `e6a7fd88c4b1dc767953014c581abae21f8effa1`
reported no numbered references or callouts and `reference_section_not_found`
for both. Its preview has no Markdown document adapter or CLI, so those results
do not extract Markdown links. Sourceright 0.1.20 detected no sources and raised
126 and 33 provenance issues respectively; its automatic results do not resolve
this format. A manual link check resolved all three local links, checked the
[Fetch Standard](https://fetch.spec.whatwg.org/#http-cors-protocol) source and
traced the CORS behavior to the existing implementation and tests. The action
map identifies the local tests for its operational claims. The machine
diagnostics remain in the local receipt for later format-aware reconciliation.

The AuthenText 3.3.0 technical guidance at
`d4a5a6928bd5a7397f1947c130d71763375521c7` informed a contextual review of the
prose and technical literals; no material editorial finding required a change.
Repo-local Textstat 0.7.13 used `en_AU` on prose excluding headings, lists,
tables, code fences and inline code. Link labels were retained. The guide's
591-word selection scored 56.73 Flesch and 8.17 Flesch-Kincaid grade; the
map's 94-word selection scored 29.83 and 12.99. These scores are advisory.
The exact selections, extraction script, tool outputs and checksums are retained
locally under the Git common directory in `aegis-cli-parity-20261208/`.

## Archive parity functional closure — 8 December 2026

The [current action inventory](../modules/aegisarchive/docs/CONSOLIDATION_CLI_PARITY.md)
and [CLI guide](../modules/aegisarchive/docs/CLI.md) describe the local
implementation and its presentation boundaries. The terminal can export
receipt-backed or in-memory WARC/CDX bytes, select profiles, restore explicitly
selected station settings, show bounded activity and diagnostics, and navigate
saved records. GUI and terminal quick-target, preservation and CSV behavior
share the documented checks. The consolidation receiving track remains open
for its existing owner and hosted/device acceptance. The source-layout console
is not in the standalone Python wheel.

At clean checkout `dff2474c3c4974e23256d9c63afe9a5c2b5ed2b1`, CPython 3.15.2
and Node 24.22.3 passed 402 Archive Python tests with 12 capability skips, 19
station tests, 128 JavaScript tests and all 32 root integration tests. The
Workbench integrity result was `ok: true` with Archive tree
`8891e5d911bb51df445f20aa7b0f66a1f3d0a9f3`. The Archive and root test log
SHA-256 values are `7593b3917e5f99a77e163a68262e5d618287d07ace402251954a56ff87703544`
and `e25795ecab9b23120cd9e1a1e482562d59949dc029f6a5042b668bdcbb8a885b`.
The completion record changes documentation and Conductor evidence only.

For a separate native-interface check, two internal-browser tabs displayed the
same fictional WARC and both visibly cleared after the replay server received
Ctrl+C. The browser inspection interface did not expose service-worker
registration readback; the worker/client fixture verifies the unregister call.
The updated automated browser scenario, browser accessibility, hosted runs and
other target-device checks remain unqualified. Background browser suspension can
delay the cleanup. The rollback base for this local closure is `300ced9`.

### Documentation catalogue and review

The following locally authored, unissued editions were catalogued on 8 December
2026; the date is the catalogue date, not an issue or publication date. Their
maintained repository locations and saved-byte fingerprints are:

| Document | SHA-256 |
| --- | --- |
| [Archive CLI guide](../modules/aegisarchive/docs/CLI.md) | `d6fe79bce199ae637b52a5f7847cb3cfbc66a94360bed5a9958596d496e4e0a7` |
| [GUI to CLI action inventory](../modules/aegisarchive/docs/CONSOLIDATION_CLI_PARITY.md) | `7ffbda4a351cd987a19328ca2ce0f6b4d0e005bad8c2441d81c2ce50daf2d878` |

CiteWeft's deterministic core at `e6a7fd88c4b1dc767953014c581abae21f8effa1`
found no numbered references or callouts and reported `reference_section_not_found`
for both Markdown files. It does not extract Markdown links. Sourceright 0.1.20
detected no sources and reported 197 and 237 provenance issues; those machine
diagnostics remain unresolved for this format. A separate local check found all
17 relative link targets, with fragments reviewed in context. The Fetch Standard
and PR 114 were checked through their official sources; implementation claims
were compared with the linked source and synthetic tests. The inventory check
matched 37 static IDs, 31 handlers, four links and seven generated-control markers.

The AuthenText 3.3.0 technical guidance at
`d4a5a6928bd5a7397f1947c130d71763375521c7` informed a contextual review of prose
and technical literals. The review clarified that an explicit profile request
returns profile contents and distinguished visible browser cleanup from worker
registration readback. Repo-local Textstat 0.7.13 used `en_AU`, excluding
headings, lists, tables, code fences and inline code while retaining link labels.
The guide's 1,093-word selection scored 52.45 Flesch and 9.14 Flesch-Kincaid;
the inventory's 564-word selection scored 45.32 and 10.12. Scores are advisory.
Selections, scripts, tool outputs, links and test logs are retained in the Git
common directory under `aegis-parity-closure-20261208/`.

## Archive installed console distribution — 8 December 2026

The selected contract packages the existing console adapter, its required
project-owned JavaScript and profile data in the Python distribution. Installed
`aegisarchive-console` requires Node 24 or later; the Python package has no Python
runtime dependencies. `aegisarchive-station` starts the existing station headless
with an explicit data root. The installed wheel does not contain the graphical
console or MiniSearch code. The [CLI guide](../modules/aegisarchive/docs/CLI.md)
records commands, test prerequisites and the relocation boundary. This
supersedes the earlier source-layout-only distribution note.

At clean commit `b83079ad730abf992775029b95864c889bb14205`, a Git-based source
distribution and a wheel built from it passed the three distribution tests. The
tests installed into a fresh Python environment, validated profiles through the
console and MCP, captured fictional loopback content, exported WARC and CDX,
and repeated validation, lookup and capture after moving the environment and
using its relocated interpreter. They also checked the editable install, absent
or old Node, installation-tree output refusal and the source licence. The
generated environment scripts retain their original interpreter paths and must
be regenerated after a move. The test used macOS, Python 3.15.2 and Node 24.22.3;
other platforms remain unqualified.

The local sdist SHA-256 is
`5b1cfc6125e41d73f65da0ecb27615b74345a5395eca9c19851bc2782e62b43c` and the
wheel SHA-256 is
`663c55c3662cf9d747aaa61c31478b728b94988ec34f05dabb9d8cb78c71ed6e`.
Their `0.0.0` version is the existing untagged-build fallback; these are local
qualification artifacts, not a published release. The package test log hash is
`8677f18da99b1310e8d1509dbb65e6297b9ec78abe1f72100d075fa0faca86fd`.

The earlier module baseline passed 404 Python tests with 12 capability skips,
19 station tests and 128 JavaScript tests; the subsequent startup message and
licence/package changes were covered by the focused distribution tests. At
`b83079a`, all 32 root integration tests passed and Workbench integrity returned
`ok: true` for Archive tree `fac7e1dd2f33f1cb1182f174a2e8bb80adac0afb`. The root
test log hash is `e75307799df4d8f90a28ef3b4c427a418000258fb178cc5139d63a4a6dc24871`.
The final record changes documentation and Conductor evidence only. Hosted,
target-device and receiving-owner acceptance remain separate; rollback is
available at `8e03579e97ee0fc04dabc55400d9af0230d71058`.

The Git-based source distribution contains the existing MiniSearch 7.1.1 file.
Its retained MIT licence was copied verbatim from the official npm archive
`minisearch-7.1.1.tgz`, SHA-256
`e8922b3d466e1af063f7508331d785d314e5f9cbeaf69ae4be6b5f58e27d9ea7`.
The licence text SHA-256 is
`70d37354d6395629fb99edb28cb37a5d356ffa24a48cd02a5def5b83a300a899`.
Project-owned code remains Apache-2.0; package metadata identifies the
combined source distribution as `Apache-2.0 AND MIT`.

### Documentation catalogue and review

These locally authored, unissued editions were catalogued on 8 December 2026;
the date is the catalogue date. Their repository locations and saved-byte
fingerprints are:

| Document | SHA-256 |
| --- | --- |
| [Archive README](../modules/aegisarchive/README.md) | `9ad17754f04657234603094cf118c1e7f454cf0fa55149d00749bd2132e04a32` |
| [Archive CLI guide](../modules/aegisarchive/docs/CLI.md) | `99f7461167fa719b363b12ab02bb66c14c5dad277fac3aa9e4f7f5af76658e62` |
| [GUI to CLI inventory](../modules/aegisarchive/docs/CONSOLIDATION_CLI_PARITY.md) | `2d22cd16fec8e88ff954105d881558aac2f47ea3ea5521178725a4d28a8c3949` |

CiteWeft's deterministic core at `e6a7fd88c4b1dc767953014c581abae21f8effa1`
found no numbered references or callouts and reported `reference_section_not_found`
for each Markdown file; it does not extract Markdown links. Sourceright 0.1.20
detected no sources and reported 125, 238 and 241 provenance issues respectively.
The diagnostics remain unresolved for this format. A separate check resolved
33 local link targets; three existing GitHub-relative badge paths were classified
separately and their live endpoints were not rechecked. Package and licence
claims were compared with the saved artifacts, source and official npm archive.

The AuthenText 3.3.0 technical guidance at
`d4a5a6928bd5a7397f1947c130d71763375521c7` informed a contextual review; the
guide now distinguishes the installed package tree from the surrounding
environment and states the script-relocation limit. Repo-local Textstat 0.7.13
used `en_AU`, excluding headings, lists, tables, code fences and inline code while
retaining link labels. The README's 362-word selection scored 34.31 Flesch and
11.12 Flesch-Kincaid; the guide's 1,329-word selection scored 50.64 and 9.43;
the inventory's 594-word selection scored 43.90 and 10.34. These scores are
advisory. Artifacts, selections, checks and logs are retained under
`aegis-installed-console-20261208/` in the Git common directory.

## Offline calendar and provenance — 9 December 2026

At `fa04375`, the committed Knowledge tree `6db33a8d50b5da43f88873becc1ed5e421a1cf02` passed all 46 module tests using repo-local CPython 3.15.2 and a separate hash-locked iCalendar provider; all 32 Workbench synthetic tests passed on the same source revision. Workbench tree verification returned `ok: true`. A later 47-test module run at `c204c52` included a fictional event beginning before the selected window. The tests cover DST, exclusions, moved and cancelled events, unknown coverage, revision changes, atomic source withdrawal, collection isolation and transitive removal from search/graph. The provider was also installed into a clean environment from cached hash-locked wheels using `uv` offline mode; this does not establish OS-level network isolation.

These results are local and synthetic. The shared console does not select a calendar-provider executable; native Windows browser/device, hosted platform and live provider qualification remain separate. Historical source bytes and already exported files are not erased. Roll back the increment by reverting its implementation commit and this evidence record together.

The subsequent declared-timezone all-day increment at `83fd8dd` passed all 49 Knowledge tests and all 32 Workbench synthetic tests on local CPython 3.15.2; Workbench integrity returned `ok: true` for Knowledge tree `e1f1b69a2a58440c89184b6088a1b8dff5dd372c`. Its fictional checks include a 23-hour daylight-saving day, an excluded all-day recurrence and refusal to guess a nonexistent midnight. These results do not establish hosted or target-device qualification.

## Local intelligence and SciFact evaluation — 9 December 2026

The implementation and the benchmark ran at source revision `94755251d72730feff7fba7bf6c52dfb837e1ff9`. It adds scoped reranking, extractive source offsets and digests, projections of explicit reviewed identity links, and an opt-in CPU/Metal resource plan. Default retrieval remains unchanged. CPU and Metal embedding indexes have different fingerprints; a stale or withdrawn record refuses the affected output. No record merge or model promotion occurs.

The evaluation used a deterministically selected 2,000 of 5,183 BEIR SciFact documents, chosen by SHA-256 of document ID independently of relevance labels. The BEIR test split supplied 131 queries with at least one cited paper in that sample; 78 of those had an original SciFact dev annotation identifying evidence in a sampled paper. Of 136 sampled cited query-document pairs, 81 had an annotated supporting or contradicting rationale and 55 had no annotated rationale in that cited paper. A missing annotation in the sample is not a global no-answer label. Inputs were truncated to 240 title and 800 abstract characters before ingestion; the evaluated corpus is not a standard full-corpus BEIR result or a representative private-workload test. The model's prior exposure to this public corpus is unknown.

| Retrieval method | Evidence recall@10 | Evidence MRR@10 | Evidence nDCG@10 |
| --- | ---: | ---: | ---: |
| Lexical | 0.9295 | 0.7445 | 0.7881 |
| Lexical plus embeddings | 0.9487 | 0.8263 | 0.8559 |
| Hybrid followed by reranking | 0.9615 | 0.7725 | 0.8182 |

The denominator is the 78 queries with annotated evidence in the sample; both support and contradiction count as evidence and no stance is predicted. The reranker lowered evidence reciprocal rank on 18 of these 78 queries and recall on one compared with hybrid search. It is not promoted. Top reranked extracts had exact source offsets on all 131 queries, but only 53 top documents had an annotated rationale and only 14 top extracts matched a complete single-sentence rationale. A multi-sentence rationale cannot be satisfied by one extract; these figures do not establish factual correctness. On the 81 annotated cited pairs, an oracle given the cited document found a complete single-sentence rationale in 17 with truncated input and 33 with up to 12,000 characters. Full annotated rationales were present in the truncated input for 28 of 81 pairs. Summary quality and no-answer calibration remain open.

The run used Python 3.15.2 on a macOS arm64 M1 Max with 32 GiB physical memory, a locally verified `llama-server` 1.1.1 build 12977 and two threads per model. Embedding and reranking explicitly selected Metal. Observed median query times were 0.027 s lexical, 1.472 s hybrid and 1.954 s hybrid plus reranking, excluding provider startup. The Mac was heavily loaded and the first two checkpoint cases ran while tests were active; these are descriptive observations, not controlled capacity measurements. The resumed invocation reused all 2,000 vectors; its reported embedding time is reuse time, not original build time. A four-passage request limit repaired an earlier 20-passage CPU timeout. An explicit two-case stop and digest-bound resume verified the checkpoint path.

The bundle manifest SHA-256 was `06fe2be84bcb97b3d0ea5be93b125c4796f6dd1d542163eda671002bb59a1059`; the embedding weights were `f046db1dc724cf4f6f0a0c5917e922823b73eb1d27b8f9a9c2797f7866974804`, the experimental third-party [BGE reranker conversion](https://huggingface.co/xinming0111/bge-reranker-base-Q8_0-GGUF) was `4bf3f9269c55954a5ad4d9e0e7fb05b448cb1053818170f497242ff760fd46bb`, and `llama-server` was `8a781366f9865ae46639b68dcaeffbb9e54ec6c752b7a02fee3eb82fba2fc025`. The runtime still depends on Homebrew and system libraries outside that bundle inventory. A verified manifest is not publisher authentication or an OS sandbox; this is not portable-package or target-device qualification.

The [aggregate receipt](evaluations/2026-12-09-scifact-summary.json) has SHA-256 `4764300612986d82b8fcf7aa0c84b7ef20935b91fc46254dcce9f05203267040`. The full per-case report and checkpoint are retained outside Git under `~/.aegis-workbench/evaluations/local-intelligence-20261209/`, with SHA-256 values `48ac18742e042470a202ea0f171ef3ff5cec6b7616286cb4395458d3e1881b42` and `86988f0d67462c37728d5369ab026a45aef06b17080af3e0bf9b4ca89f3f7314`. A separate calculation recomputed every case's recall, MRR and nDCG from predicted IDs and original labels, checked the summary aggregates, and confirmed the source and journal hashes. The [BEIR dataset card](https://huggingface.co/datasets/BeIR/scifact) declares CC-BY-SA-4.0, while the [original SciFact licence](https://github.com/allenai/scifact/blob/master/LICENSE.md) lists CC-BY-4.0 for claims and annotations and ODC-By-1.0 for abstracts; preserve the applicable source terms rather than treating those declarations as identical.

Verification: 49 Archive portable model/provisioning tests and 19 station-hardening tests passed on the implemented source; Python compile, command-help, profile and leak checks passed. The complete 40-test Workbench suite passed on `db119fe` before the explicit embedding-device change. On `9475525`, the seven local-intelligence contracts, two benchmark contracts, five shared-model tests, ten evidence/console tests and the selected Knowledge–Motion–Forge synthetic journey passed. Actual terminal smoke checks exercised the reviewed identity group, exact citation fields, Metal model reranking and Metal-backed grounded retrieval. Hosted checks, Windows, portable dependency closure, calibrated abstention and wider-domain accuracy remain unverified.

## Motion process intelligence continuation — 9 December 2026

On clean implementation revision `dff1fb650fcee56a382c2f157c1c63e47c968d43`,
repository-local CPython 3.15.2 on macOS arm64 passed the complete 28-test Motion
suite and the selected Knowledge–Motion–Forge exactly-once synthetic journey.
The latter took 7.747 seconds. No personal observation was collected. Exact
provider binaries, source pins, fictional native receipts, the public one-person
boundary baseline and the remaining standards and target-device limits are in
`modules/aegis-motion/conductor/verification.md`. A subsequent Rust4PM SQLite
interchange experiment and its security audit are recorded there separately.
On the later clean implementation revision `50df075474ca6f1a1a10e254f03b6143ac6146c1`,
the same selected cross-module journey passed in 6.647 seconds. A subsequent
provider-repair proposal records failed compatibility and audit results; it
does not change the Motion implementation.

## Forge reviewed automation continuation — 9 December 2026

The local implementation at `d16f666e5061d80f7044c188a223f3734148a5de`
passed all 31 Forge tests, the selected existing cross-module synthetic journey,
the new file-effect receipt exchange through Motion and Knowledge, and the
Forge review-queue check using repo-local CPython 3.15.2. Clean-tree Workbench
integrity returned `ok: true`. Two narrow macOS file-write sandbox probes passed;
one used an explicitly reviewed recovery after a recorded Codex CLI argument
failure. Source-bound receipts, limits and rollback are recorded in
`modules/aegis-forge/conductor/verification.md`.

The profile covers one local regular-file destination and cannot constrain or
fully observe the command. Actual browser, desktop and managed Windows
qualification and broader sandbox policy remain open. This local branch has
not been integrated and inherits Motion's Rust4PM security blocker.

## Continuous improvement — 9 December 2026

Implementation revision `5c52be9539e0cb263e7b668b2f3e06f8d7ed9be5` adds
explicit, local telemetry summaries from selected Archive capture receipts,
Knowledge/Motion maintenance health, Motion runs, Forge receipts and benchmark
reports. It reuses owner validation and omits source text, paths, URLs, labels
and collection names from the telemetry projection. The result is not signed;
hashes identify selected bytes and do not establish authority or currency.
Collection is on demand, with no transport or background service.

Frozen comparison requires the exact bytes of the selected baseline and
candidate, checks matching scope/cohort and recomputes paired-case metrics.
A hold exits nonzero. Repair proposals bind evidence and the verified source
revision, offer one bounded review at a time, and grant no execution or
promotion authority. The existing Forge queue now asks Forge to validate
recovery evidence and destination holds before displaying a plan as ready.

Two failures were reproduced with fictional inputs before their fixes: the
old retrieval comparator reported `no_relevance_regression: true` when equal
averages concealed a worsened case; the review queue reported
`ready_for_review` despite an unresolved failed destination. The new focused
tests exercise both, as well as hash mismatch, changed cohort, duplicate JSON
keys, tampered telemetry, provider receipt validation, privacy redaction and
unchanged Knowledge/Forge databases. On repo-local CPython 3.15.2, the complete
Workbench suite passed **54 tests** in 107.570 seconds on the committed source.
Workbench integrity also returned `ok: true`; the normal commit hooks passed.
All data used in the end-to-end check was fictional.

The `project-scifact` adapter then projected the already recorded, hash-bound
public SciFact run into two R8 reports. It did not rerun the models. Among the
78 cases with an annotated evidence document in the sampled corpus, hybrid
mean evidence MRR@10 was 0.82628 and the reranked mean was 0.77250. Eighteen
cases regressed in MRR and one in recall; their union was 18. The frozen
comparison held the candidate with the default zero-case-regression budget,
and a review-only proposal was produced. Independent row-by-row comparison
against the original report matched all projected scores and timings. This
sample is not a full-corpus, stance, answer-correctness or private-workload
evaluation; the previously documented model and input limitations still apply.

Private evidence is under
`~/.aegis-workbench/evaluations/continuous-improvement-20261209.tUWiHW/`.
The original public benchmark report SHA-256 is
`48ac18742e042470a202ea0f171ef3ff5cec6b7616286cb4395458d3e1881b42`;
the hybrid and reranked projections are respectively
`e2b0dc458ec7d27a7e378c3c7933db602cb961702437a1c19e2248780b0267df` and
`f6d035758826a7504414f804d231c80c839cd8a3d4a7c30f5e0fe6461beeacb4`.
The frozen comparison, proposal and independent projection audit hashes are
`bb2ae29157b649af554d28381142106016d57f181b8272aee0ff219ff9629efd`,
`8799419ee8fce51ecdad53f0c3454ad3f1bdb02cdf5e0e935b883670523313b0` and
`449686a95413d2262414a98ebc7d502d01b752d33a84c91db3177db4b1883254`.

### Current guide catalogue and editorial checks

The authored, not issued, [continuous-improvement guide](../docs/CONTINUOUS_IMPROVEMENT.md)
is the edition in source commit `5c52be9`, authored and catalogued 9 December
2026. Its SHA-256 is
`35ff1454d29318325ab83752734e401b088752eda6802ae4e0c5f0eb4e215597`.
The guide contains no scholarly reference list or citation callouts; CiteWeft
was unavailable, so scholarly citation extraction is inapplicable to this
technical command guide and was checked manually. SourceRight 0.1.20 produced
90 unsupported line-fragment claims and three quote-without-citation flags;
its Markdown/code extraction is not source verification. The material command
and safety claims were manually mapped to the committed implementation and
tests in `guide-source-map-v2.json` (SHA-256
`5d1ccf8a0cb83a7d98a8221c6e33a1b1a2acd73b00d2871508b9a845f552a6b0`).
The raw SourceRight result hash is
`9ed5f21b6e0477c3e179e90b4a424263b40c2a3d8e72b2b2d626852a9fda279a`.
Repo-local Textstat 0.7.13 assessed the prose excluding headings and code with
`en_AU` selected and Pyphen's `en` fallback: Flesch reading ease 41.14 and
Flesch–Kincaid grade 10.97. These scores are advisory; technical terms were
retained. The hash-bound Textstat receipt is
`7f31c1a28a50a4f1b1bcd47ae5768ca87f0077b74cb8e8090f324ab274229e1a`.
The maintained AuthenText skill was not available, so that editorial check
remains open; no fully reviewed-document claim is made.

The implementation is local and unpromoted. Real operational telemetry,
representative held-out quality, hosted and target-device qualification, and
the inherited Rust4PM/Archive security gates remain open. Roll back by
reverting the implementation and its Conductor record together; preserve
selected evidence and Forge receipts rather than resetting source state.

## Workbench distribution candidate — 9 December 2026

The tested source revision is `c0244f1e7c9ed80e61ec95db0d91399bfc47ae48`.
The builders export that clean committed tree, record the module tree IDs and
Python/zlib build identity, and create source or platform-specific portable
candidates without asserting a release version or signature. The original
source-only export could not start after relocation without a separately
supplied interpreter. Portable candidates now include pinned Python 3.15.2,
project/module notices and 21 pinned Python/third-party licence texts. Runtime
inputs and licence texts were acquired into the private evidence directory
under reviewed Forge plans and matched their pinned hashes. The Linux runtime
omits only the recorded optional terminfo database to avoid its case-colliding
paths; confined runtime file links are materialized. The package inventory is
an integrity comparison, not publisher authentication.

Two builds of each candidate on macOS ARM64 with Python 3.15.2 and zlib 1.2.12
were byte-identical within that build environment. Their SHA-256 values are:

| Candidate | Archive SHA-256 | Manifest SHA-256 |
| --- | --- | --- |
| Source | `ab556199c2673b5c9485314d011ee514a0aa26ebb09a7bcad8299f85dc53c3d1` | `b37cc9ddb6abfbcfc7e555808c55919ba80b9ea9242a7a50d2670dbb57b57358` |
| macOS ARM64 | `86a097e46acf99b701cc72b82b00672825a8a0f3614acfab8ab0d63ef416e4ba` | `dbd3cc0648345364a8bcc118b019b084378a6013c67fe2d50ab3335e8dc5b8ea` |
| Linux ARM64 | `b8ffa604dbf683f2ec9df22738f2f7dd78f24f96da17e6241ffc3fd9fe10025e` | `34644917f6501f11fb3a208e1655feb6f640685d40e92fe9192d51290a8807f2` |
| Windows AMD64 | `bf832ef88023145053c34528e510000433adc9c0bb252a22ab63501ec9ddc876` | `8b97c65b06a8ac54261864e404aee3d8a3435eea993ad042f1739010f21f0ac8` |

The pinned macOS, Linux and Windows runtime archives respectively have SHA-256
`ca5a25ce351817d7c6fcc7c2f2c327ec28c540f728d2a5c8b4e380ed92c68936`,
`f0d81c7a7490c51676e44462c9630ceb9bed6298af6cfcdb0c05c1c798c971e6` and
`d012f3aa29cf07436dae8aea1fec0fd195c2612a0b059b1f915ae0afb9ad1f62`.

The macOS ARM64 candidate passed relocation on the host. The Linux ARM64
candidate passed in a non-root Apple Container 1.7.1 Ubuntu 24.04 environment
using the pinned image index `168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391`
and ARM64 image `0441d7a15b4d567b3e581c598cea45bd2f38cb2834c3b706550c8bebf075064f`.
Both checks verified exact archive and manifest hashes, relocated to a path with
spaces, ran the bundled interpreter and SQLite FTS5, checked Archive help,
fictional Knowledge and Motion operations, and a reviewed Forge effect and
non-replay. They verified the inventory again afterward. Their receipt hashes
are respectively `39a253d1b3889442755a3422327d1cf81b30cb7d1ebfed535646ac84d01d344e`
and `613c603b97bf731656eeea189f49243b08a4610b222c92b5987d0826349d7a6a`.
These are synthetic core checks; network isolation, optional providers,
managed-device policy and user acceptance were not established.

The first macOS qualification of an earlier candidate stopped because its
test incorrectly expected a `complete` field in the Knowledge ingest receipt.
The test was corrected to check the real record count, checkpoint, external
effects and search result. The revised qualifier retains failure scratch for
reconciliation and includes its fictional Forge plan and receipt in a
successful result. Eight focused packaging tests pass. The root synthetic suite
passed 62 tests on repo-local Python 3.15.2 with `TMPDIR=/private/tmp`; its first
run with macOS's symlinked default temporary path produced 12 failures and
seven errors, including path-refusal failures. The retained passing log has
SHA-256 `1eb1fbb957f038ba152e5e7bbe15ba941bfe833b4d6a77c147e684d40c6f1fbb`.
`actionlint` passed both changed workflows. The prepared hosted workflow has
not run for this revision.

Windows assembly and repeatability were verified on macOS, but the Windows
candidate has not run on Windows: the selected Windows Tailscale peer was
offline and its saved SSH route timed out. Its launcher, embedded Python,
relocation and managed-device behavior remain unqualified. Other declared
architecture pins have not been executed by this track. Windows embedded
runtime component and redistributable rights, the inherited Rust4PM and Archive
security gates, accessibility and any release publication remain open. The
release workflow's provenance is explicitly unsigned. No push or publication
was performed.

The authored [distribution guide](../docs/DISTRIBUTION.md) is the edition at
the tested source revision, authored and catalogued 9 December 2026, SHA-256
`2e1c0c6c9581cc79ebc5ee8563a25ef1e7043edf2622a36c50000a6b0b31388a`.
It has no scholarly reference list or citation callouts, as manually checked;
CiteWeft was unavailable. SourceRight 0.1.20 produced 85 unsupported
line-fragment claims and four quote-without-citation flags, not source
verification. Material claims were manually mapped to exact source and local
receipts in `distribution-source-map.json`, SHA-256
`12f5adabddff81b0bbda75322f7dd34dfc2e0b98eddd123dba4b97c384a9d4f7`;
the raw SourceRight output hash is
`3cef7f485c3a0177459d71e8687384495327d94db58504677658c17d59013d4f`.
Repo-local Textstat 0.7.13 on the prose excluding headings and code, with
`en_AU` and Pyphen's `en` fallback, gave Flesch reading ease 37.32 and
Flesch–Kincaid grade 11.66. These are advisory; the receipt hash is
`5d9eeb84fdf1ed350f7363589c2d4e21132dcef017aa3c126dea6f8441efd458`.
The maintained AuthenText skill was unavailable, so that editorial check is
open and this is not a fully reviewed-document claim.

Private candidate artifacts and receipts are under
`~/.aegis-workbench/evaluations/workbench-distribution-20261209.mF6rSb/`.
Roll back the distribution commits and their Conductor record together; retain
the evidence and reviewed receipts. The track remains open for Windows and the
listed release gates.

## Windows portable runtime — 15 December 2026

The Windows AMD64 ZIP from `c0244f1e7c9ed80e61ec95db0d91399bfc47ae48`
passed the synthetic portable runtime check on Windows 11 Pro build 26200.
The application, launcher, Python 3.15.2 runtime and archive remained unchanged.
The external qualifier was from `867bddbb6354e887f8eb78a1c31dbebcada085ff`.
The archive and manifest hashes match the 9 December table. The Windows receipt
has SHA-256 `609ef97640c7ea6bbd11c6a4823de309dd685b975b152dbd826008d97ad95da7`.
Independent readback checked all 972 files and matched the source and module
revisions to both earlier ARM64 receipts.

The previous NAS Docker store contained the stopped Windows container and all
eight image layer references. A temporary container reused the saved image
filesystem and verified QEMU binaries. KVM ran a disposable overlay over the
read-only guest disk with copied firmware variables, no guest network adapter,
Docker networking disabled and no published ports. A Basic User process
reported no administrator privileges. The Python monitor recorded serial
output and verified the received bytes. Use host observations for the test
timeline because the guest clock was about eight hours ahead of host UTC.

The bundled qualifier escaped the quoted batch command twice, and inventory
verification exited 1 before any Forge effect. The same inventory passed
when cmd.exe received one command line. The corrected runner verified
relocation to a path containing spaces, SQLite FTS5, launcher diagnostics,
Archive help, Knowledge import and search, Motion analysis, a single fictional
Forge file creation, duplicate refusal and the unchanged final inventory.
All 11 packaging tests passed on Windows. On repo-local macOS Python 3.15.3,
64 of 65 root tests passed, including cross-module acceptance. The one
Windows-only batch test ran on Windows.

The first revised handoff reached a 264-character temporary path and stopped
before the Forge step. The final handoff shortens the temporary directory
name and checks its length. Use a private writable TEMP path of at most 55
characters. In a fresh folder, extract
`AegisWorkbench-Windows-qualification-c0244f1-867bddb-r2.zip` and run
`run-windows.cmd` from a non-elevated Command Prompt. This supersedes the
earlier handoffs. The qualifier inside the unchanged candidate still has the
quoting defect. The external qualifier passed with PowerShell execution
policy left at `Restricted`.

| Evidence | SHA-256 |
| --- | --- |
| Final handoff ZIP | `6ec233c1563f2a444858e2ea43e5333201106eb8b71c3e7431e76ac5bb277ece` |
| Windows handoff receipt | `4f53c47d21ebc0c57aa533314b032905745c34f614d8e464582913b86120cf78` |
| Independent verification | `12aff210df4c314b6fb558b3872e4ccd13f5cc45baefe35641893883c6a3bdf1` |

Each successful run used a distinct Forge plan and temporary destination.
The guest shut down normally with exit code 0. Readback confirmed removal
of the temporary container, imported image and test directory. The original
container remained stopped. Its image configuration digest and the sizes,
inodes and modification and change times of all seven storage files matched
the initial observations. The disk check covered metadata only.

The private receipts are in `nas-win11-20261215/` under the 9 December
evidence directory. Roll back the runner repair at `867bddb` and its
Conductor update together, retaining the receipts. This completes synthetic
core relocation on Windows AMD64, macOS ARM64 and Linux ARM64. Windows
Server, managed desktops, optional models and browser workflows remain
unqualified here. Hosted checks and release review remain open. No upload
or publication took place.

## 15 December 2026 — Archive security review and integration

[PR 145](https://github.com/edithatogo/aegisworkbench/pull/145) at
`c7862a7d844990725f07ae89b9887c8fc4e8fbea` preserves the previous application
code. A strict OpenGrep 2.0.0 reproduction on 108 files found 11 terminal,
offline model, loopback and synthetic browser flows. The previous review
predated the source. [Receipt 453](https://github.com/edithatogo/repository-standards/pull/453)
and [pin 454](https://github.com/edithatogo/repository-standards/pull/454)
bound the reviewed coordinates to the exact source, rules and targets. Both
passed 21 hosted checks. Keep the second pin after a linear-history squash
so the selected policy is a permanent ancestor. Changes beyond the caller
pin need a new exact review. A zero-blocker receipt is specific to one tree.

The combined checkout joins the Archive branch and distribution tip
`21a4e83219a704cd7949ded3ec9003b5e3189b23`, which includes Knowledge,
local intelligence, Motion, Forge and continuous improvement. The integration
retains both sets of verification records and Archive lessons. The first
calendar run exposed an exact patch mismatch. The selected worker and its
acceptance job now use Python 3.15.3. The Windows package qualification above
applies to its recorded revision only.

At `9100f0656e44b716eb606e987b25672797e7f11b` the four committed module
trees verified and 65 Workbench tests passed on macOS ARM64 with one
Windows-only skip. The local module checks covered 49 Knowledge, 28 Motion
and 31 Forge tests. Archive's 405 Python cases included 15 skips. All 19
station and 128 JavaScript checks passed. The two read-only reviewers
approved the scoped changes after the permanent policy pin, rejection of
unexpected package data and a fresh-process Motion import test. See the PRs
for final hosted results and merge identities. The optional bridge audit and
native limits are in [Motion verification](../modules/aegis-motion/conductor/verification.md).

Retain the exact reviewed revision for rollback. Reverting a combined merge
requires matching the earlier workflow pin and source as a pair. The checks
do not authorize a release, model promotion, real-data execution or new
target-device claims.

### Receiving checks on 15 December

Archive PR 145 merged at `7d9c3c2a639595935a572cfb367fefa4a48db542`.
The received tree matched the tested revision. Of 38 checks, 35 succeeded
and three were skipped by workflow conditions. The [offline job](https://github.com/edithatogo/aegisworkbench/actions/runs/49409806190/job/152081683795)
reported 11 reviewed and zero blocking findings.

[PR 146](https://github.com/edithatogo/aegisworkbench/pull/146) exposed two
Windows Forge failures at `31f6cd8`. The bundle now copies both licences and
the notice byte for byte. Windows path ctime in CPython 3.15 represents
creation time, while fstat on an open handle also provides change time.
Compare creation timestamps across the two views and verify change time
on the open handle across the read. The regression reproduced the original
failure and also rejects a changing handle. All 32 Forge tests passed on
macOS. The hosted Windows check remains the native oracle.

The neural job rejected the pre-integration adapter hashes. Both reviewed
source pins now match the accumulated code. The independent model lock
and benchmark expectations are unchanged. Use the final PR checks for
the result at the reviewed source and workflow pin.

Windows passed the complete module job at `d9ba194`, and the pinned neural
benchmark and three portable jobs passed. The macOS first-run server timed
out at 30 seconds on two hosted runs. A local test that refuses reverse DNS
reproduced a lookup during HTTPServer binding. Workbench now uses the
Archive station's numeric loopback binding pattern. The original deadline,
token, Host, Origin and parity checks remain in force.

### Final receiving results for PRs 145 and 146 on 15 December

Both merge trees matched their tested PR heads. Each PR passed all 14
required checks. Three additional jobs skipped by condition on each PR
were the foundation probe, Windows standard-user browser and model test,
and supply-chain evidence. The post-merge counts below are workflow runs.

| PR | Tested head | Merge on main | PR checks passed | Successful runs after merge |
| --- | --- | --- | ---: | ---: |
| [145](https://github.com/edithatogo/aegisworkbench/pull/145) | `c7862a7` | `7d9c3c2` | 35 | 15 of 15 |
| [146](https://github.com/edithatogo/aegisworkbench/pull/146) | `5e272b18cfc443f034356e78f88deb87d8dffbe4` | `c6a4a563287274d51e868e905fc98005ee3ce830` | 38 | 13 of 13 |

The receiving tree is `9b3a70127acf698731d7b0a98bd9557380221a6f`.
Git ancestry checks covered the Conductor repair `4fa24ea`, Archive `c7862a7`, Knowledge `76c99e7`,
local intelligence `1d7252d`, Motion `f0a8d58`, Forge `9d7e6d4`,
continuous improvement `25f7a18` and distribution `21a4e83`. All eight
commits are ancestors of the receiving merge.

The combined [module checks](https://github.com/edithatogo/aegisworkbench/actions/runs/49436823533)
and [browser checks](https://github.com/edithatogo/aegisworkbench/actions/runs/49436823549)
passed. The [security job](https://github.com/edithatogo/aegisworkbench/actions/runs/49436824720/job/152175841299)
matched all 18 reviewed findings across 118 targets with zero blockers.
For rollback, the preceding revisions were `7d9c3c2` before #146 and
`5284e42` before #145. Keep each revision with its matching workflow pin.

### Local integration after the Archive recovery fix

At `3f0f7f0a60b44b9620983a6e38fc72233200de1c`, Python 3.15.3 on macOS
ARM64 verified all four module trees with `workbench.py verify`.
`python -B -m unittest discover -s tests -v` ran 67 tests. Of these, 66
passed and the Windows batch launcher required a Windows interpreter.
Three focused Node tests passed for malformed recovery requests, quick
targets and client protection. The [Archive review](../modules/aegisarchive/conductor/archive/archive_console_parity_20261208/review.md)
covers the correction in `6864892` and its regression test.

The security policy reported `scope_changed` for `3f0f7f0`. It counted all
18 locations as blocking because the source fingerprint changed. A new
review of the exact source and fresh hosted checks are required before
merging that follow-up. The [receiving plan](../modules/aegisarchive/conductor/tracks/consolidation_cli_parity_20261129/plan.md)
retains the device and provider requirements.

## 15 December 2026 — Offline security review after integration

The [Workbench security review](./archive/workbench_security_20261215/review.md)
records the 18 data flows, seven negative controls and the Motion receipt
regression. The original security result at `c6a4a56` remains specific to
that revision. The final source fingerprint belongs in the shared policy.
Verify the policy and workflow references before promoting the consumer.

## Knowledge calendars and provenance — 15 December 2026

See the [Knowledge review](./archive/knowledge_calendars_20261215/review.md)
for the UTC, daylight-saving and transactional withdrawal regressions.
The CLI output remained identical while its source location moved
from line 1370 to 1374. The final security review must bind the archived
source before hosted integration. Keep the original receipts unchanged.

## Local intelligence review — 15 December 2026

The [archived review](../modules/aegisarchive/conductor/archive/local_intelligence_20261209/review.md)
records the six findings, corrections in `5eb5caa` and two local approvals.
The original implementation and its Knowledge base are ancestors of
`c6a4a56`. On the corrected source, 73 Workbench tests passed. The Windows
batch launcher requires its native command interpreter and was skipped on macOS.

The [original public aggregate](evaluations/2026-12-09-scifact-summary.json)
reconciled with the pinned public labels and stored predictions for 131
queries. The original model run remains specific to `9475525`. Hybrid search
remains the default. Rebuild a selected collection's embedding index after
the adapter update. The checkpoint rehearsal used synthetic providers and
refused a changed journal prefix before issuing a new digest.

## Process Intelligence, 15 December 2026

The [review](./archive/process_intelligence_20261215/review.md) records the
fixes in `fd20044` on top of `e44be3f`. On clean `dbbd2c60aa482dedd690f2555ba946859964225b`
the repository Python 3.15.3 interpreter passed `workbench.py verify` and
the root `python -B -m unittest discover -s tests -v` suite. All 73 runnable
tests passed, including the cross-module journey. The Windows command
interpreter was unavailable on macOS ARM64, so one launcher test skipped.
All 34 Motion tests passed. [Motion evidence](../modules/aegis-motion/conductor/verification.md)
records the public baseline, fictional native checks, provider limitations
and rollback. This local review does not qualify hosted or target devices.

## Reviewed Automation, 15 December 2026

[Review and fixes](./archive/reviewed_automation_20261215/review.md) at
`6d0ff76` cover local file plans, workflow outcomes, recovery history and
the Workbench review queue. On clean `f7a52e36e1b0a614b074453657a2bfd766d5b7fa`,
`workbench.py verify` passed and `python -B -m unittest discover -s tests -v`
recorded 73 passes and one Windows-only skip on macOS ARM64, including a
passing file receipt exchange through Motion and Knowledge. All 40 Forge
tests passed. [Forge verification](../modules/aegis-forge/conductor/verification.md)
records the sandbox fixture, prior hosted evidence and device limits.
Revert the combined code and tests together if necessary. Preserve the
ledger, plans and evidence of effects.

## Continuous Improvement review — 15 December 2026

The [review and fixes](./archive/continuous_improvement_20261215/review.md)
cover the work originally merged through PR 146. The starting revision was
`712d18ec1fac376b088544ca27253332cf5e20ce`. Both read-only reviewers held
closure on the original behavior and approved local archiving after reviewing
`54c11d38b34a6641b37602a60597087b5a0330b4`. The integrator ran the tests.

On macOS with repo-local CPython 3.15.3, the 12 existing tests passed before
changes. The new fictional cases reproduced 30 failed assertions. All 19
focused checks passed after the fixes, including legacy paired recall. At
`8c4ac366555bd0c90a2aee8676e261354951d1c5` the suite verified all four module
trees and ran 81 Workbench tests in 168.207 seconds. Eighty passed. The
Windows command interpreter test skipped on macOS. The synthetic journey
checked all five telemetry events, unchanged Knowledge and Forge databases,
distinct evidence references and a review-only regression proposal.

A 956-file source inventory verified before and after running the 19
improvement tests from a moved export with the host interpreter. All passed.
The relocated CLI reproduced the same frozen comparison and bound the
proposal to the exported revision. The source archive SHA-256 was
`3b70d04ffbabe245944fa93221a7c41f3c4e6b5738dff1917240535e7f5cd3fd`.
This check covers the host-supplied runtime only.

### Frozen public sample

The saved 9 December SciFact report and both projections retained their
recorded hashes. An independent check matched IDs, scores, recall and timings
for all 78 labelled queries among 131 sampled queries for each method.

| Method | Mean MRR@10 | Mean recall@10 | Median seconds |
| --- | ---: | ---: | ---: |
| Hybrid | 0.82628 | 0.94872 | 1.470 |
| Reranked | 0.77250 | 0.96154 | 1.951 |

Eighteen cases lost reciprocal rank. One of those also lost recall.
The comparison retained `hold` and exited 2. Its only new field was
`comparison.recall_change`. The proposal identified one benchmark review
and disabled execution, remediation and automatic promotion. No inference
was rerun. The sample cannot qualify a private workload, stance or answer
correctness. Current platform, provider and hosted security checks remain
separate from local acceptance.

Private receipts live in
`~/.aegis-workbench/evaluations/continuous-improvement-review-20261215/`.
The comparison, proposal and projection audit SHA-256 values are respectively
`f254ff006db62a4c9da6f968d317b15fcc2d383997e29c095659ff2964b38f8d`,
`967db9de0d68ea849ed9c1991a983f232056e07c86d1c353349c2e8fe7f0e3d4` and
`d7da7558aa3ef7d5421ddabd421f2102c545301f7c91af287e9926328c4857bb`.

### Operator guide review

The [operator guide](../docs/CONTINUOUS_IMPROVEMENT.md) was revised and
catalogued locally on 15 December at `54c11d3`. The SHA-256 is
`73d12188112e798c70d160ed94f15dbe36a89fb3e53471de65972b817e51b4ab`.
This supersedes the 9 December editorial hold for the current guide.
CiteWeft 0.1.0 detected no bibliography or citation callouts. Sourceright
0.1.20 flagged 93 unsupported Markdown fragments with no source links.
I checked selection flags, comparison decisions, data handling and review
boundaries against the command parser, owner checks, CLI tests and saved
results. The technical guide makes no scholarly citation claims. The
AuthenText 3.2.0 review clarified maintenance options, evidence limits and
the distinction between a hold and an input error. Textstat 0.7.13 with
`en_AU` scored 611 words of body prose at 48.17 reading ease and grade 9.11.
These scores are advisory. The selection and tool receipt is in
`guide-checks.json`, SHA-256
`14c87529b8201a924c2cf6e0601f6486c06daf51adec164865beba9434e0c632`.

## Distribution and release review — 15 December 2026

The [review](./archive/distribution_20261209/review.md) compares the package
implementation with `864a587`. Two read-only reviewers accepted `9bc3007`
for local archive. One flagged a parent-relative path. At `29fc1c1` the
actual CLI accepted `--package ../macos-arm64-a` and the reviewer confirmed
the fix. The [operator guide](../docs/DISTRIBUTION.md) records the workflow.

### Repeated builds and relocation

Tested clean commit `29fc1c150d6e75945a3669ea2b0f4b618f5d3319` with
repo-local CPython 3.15.3 on macOS ARM64. Two runs of `scripts/build_bundle.py`
and two runs per target of `scripts/portable_bundle.py build` gave identical
archives and identical manifests in this build environment. Counts exclude the
outer manifest. All extracted packages verified against the selected hashes.
All portable packages include 25 pinned licence texts and the runtime licence.

| Selection | Files | Check after extracting to a new location | Archive SHA-256 |
| --- | ---: | --- | --- |
| Workbench source | 958 | Inventory and revision with host interpreter | `6825a26f021d442524bf364198f177e4ead9794078e3597909a5c5ec16f8f9bd` |
| macOS ARM64 | 2852 | Bundled runtime passed | `5936861d96cdf70e52b939d3ac20b808aff989c1c3544cd7c1e9e31054f5817b` |
| Linux ARM64 | 2853 | Bundled runtime passed | `99a95174352e3270a55da1c9e1879581bf18230ee68b6dd52577baa3c31b2d58` |
| Windows AMD64 | 1025 | Inventory only | `24a895ad888a2336a1e0c6826afdb80f0452dd50df462a15bce8c723b8d6b69f` |
| macOS x86_64 | 2849 | Inventory only | `d0799ee5e2bea4124a88838b1336f3123837f2cb20b35d01e4fe4131a78aa250` |
| Linux x86_64 | 2853 | Inventory only | `60666360d49364996dd2601999f2be7e30bb749b46be8744e876dd65182bb9d4` |

The release build step ran locally with scratch output paths and a local
preview identifier. The extracted Workbench tree matched staging. The
separate Archive module source export reproduced with SHA-256
`004bb81b63717be286f8cc5bab59c740e88cf29353f04c4d1833d8ca5ed553f3`.
Both subject digests in the unsigned statement matched the actual archives.
No tag, signature, release or upload was created.

Both ARM64 runs used `scripts/qualify_portable.py` with expected archive
and manifest digests. They exercised paths with spaces, CPython 3.15.3,
SQLite FTS5, diagnostics, Archive help, Knowledge import and search, Motion
analysis, one fictional Forge write, duplicate refusal and unchanged package
contents. Linux ran as UID 1000 on Ubuntu 26.04.1 under Apple Container
1.7.1 with a read-only root and loopback only. The macOS check did not
establish network isolation. Receipt SHA-256 values follow.

- macOS ARM64 — `cd7ecb37e5a10a33f05e44dc29c11236db42f471f6b5aff21975be04f3e9904d`
- Linux ARM64 — `d07dce67311c36d197c79f4906c08f50c5cf934694dc0426657b95319190a457`

### Tests and documentation

The first regression run had nine failures and two errors. Five follow-up
subcases reproduced the parent-relative path issue. After the fixes,
`python -B -m unittest discover -s tests -v` ran 88 Workbench tests,
including the cross-module journey. Eighty-seven passed. The Windows batch
test requires the Windows interpreter. The unchanged module trees passed
the Archive gate (390 passes, 15 skips, 19 station and 129 Node passes),
21 provisioning tests and 40 Forge tests. Temporary storage filled during
the initial Archive run. All 18 affected cases and then the complete gate
passed with external scratch space.

The guide SHA-256 is `8f53b7c70c3fa94e1743609d4d740b282ca8634d46447a564e582dc655056f8d`.
CiteWeft 0.1.0 found no numbered references. Sourceright 0.1.20 extracted
97 fragments without source links. Checked technical claims directly
against the commands, package contents and receipts. The AuthenText 3.2.0
review kept runtime limits explicit. On 673 selected prose words, Textstat
0.7.13 (en_AU) gave reading ease 44.63 and grade 9.97. Scores are advisory.

### Earlier results and release hold

The [hosted run](https://github.com/edithatogo/aegisworkbench/actions/runs/49435283198)
passed on Windows AMD64, Linux x86_64 and macOS ARM64. The downloaded
receipts identify temporary merge `45dedae8c59ec1e33add9e3314c7b1ae768d3600`
for PR head `5e272b18cfc443f034356e78f88deb87d8dffbe4`. They and the
[Windows guest run](#windows-portable-runtime--15-december-2026) used
Python 3.15.2. The saved NAS routes failed resolution or timed out during
this review. There is no Windows runtime result for the new package.

Retain the [release gates](./beta-readiness.md#qualification-and-release-gates).
The hosted workflow needs an approved public push. Neither a guest nor a
hosted runner establishes managed-device acceptance. Preserve the selected
commit and separate digests with each receipt so a later build cannot
inherit an earlier qualification.

## Accessibility statement — 15 December 2026

The [review](./archive/accessibility_statement_20261129/review.md) closes the
statement evidence task with a historical timing exception. It supersedes
the open status in the 8 December snapshot. Conformance with WCAG 2.2 AA
remains unassessed.

### Original statement

[PR 115](https://github.com/edithatogo/aegisworkbench/pull/115) proposed
the statement and five Conductor records. The reviewed head was
`2fa17401f62116bad8bfc2a2f5e90c18dfbe346a`, tree
`12b514d1a03f21841f5c1d8b41c812c7fc18fdd9`. The receiving merge
`9ff2e2a4f1fd3a810668535c489c5095c43c9ce3` on 29 November retained
the exact statement and left the README unchanged.

The [independent Codex review](https://github.com/edithatogo/aegisworkbench/pull/115#issuecomment-7255470921)
at 11:57:59 UTC preceded the 12:34:32 UTC merge. Its
[summary](https://github.com/edithatogo/aegisworkbench/pull/115#issuecomment-7255402304)
identifies that head and no findings. The submitted review list was empty.
No formal approval or complete pre-merge panel is established.

Hosted [schema, station and leak checks](https://github.com/edithatogo/aegisworkbench/actions/runs/46259697221/job/141336306420),
[Python tests](https://github.com/edithatogo/aegisworkbench/actions/runs/46259697395/job/141336307486)
and [Gitleaks](https://github.com/edithatogo/aegisworkbench/actions/runs/46259697193/job/141336306535)
passed before merge. The head had 26 successful checks, two skips and
two cancelled offline security checks. The merge had 23 successes, one
skip and one cancellation.

The [retrospective receipt](https://github.com/edithatogo/aegisworkbench/pull/115#issuecomment-7287826922)
for that exact PR head records 391 Python tests with 12 skips, 19 station
and 101 JavaScript passes, the profile and leak gates, four relative links
and the six-file staged checks. It records CPython 3.15.2 and Node 24.22.3.
This resolves the missing results. It cannot establish that local checks
ran before merge. The original blocked event remains in the track log.

### Published version and reporting route

[PR 121](https://github.com/edithatogo/aegisworkbench/pull/121) broadened
the scope to Workbench after the migration. The statement at `31c22ff`
matches `f3af164` and [PR 136](https://github.com/edithatogo/aegisworkbench/pull/136)
at `4d7de6a`. Qodana failed on `f3af164`. On `4d7de6a` it passed, with
31 successes and two skips overall.

On 15 December the public [Community Standards page](https://github.com/edithatogo/aegisworkbench/community)
listed **Accessibility** under **Additional community file**. Its link
targets `/edithatogo/aegisworkbench/blob/main/ACCESSIBILITY.md`.
Before and after the read, main was `c6a4a563287274d51e868e905fc98005ee3ce830`.
The [published statement](https://github.com/edithatogo/aegisworkbench/blob/c6a4a563287274d51e868e905fc98005ee3ce830/ACCESSIBILITY.md)
had Git blob `8389c6bf17d3783645207908b5821130a695e56b`. The REST community
profile omitted accessibility. Check the actual page and link when
repeating this verification.

The local correction `c79dd54` has statement blob
`ebbb805d9c8567f55a7c461c1ec8fd7d51c52599`. Its reporting guidance,
support paths and issue template passed all 15 selected checks.
Pandoc 3.14 rendered the four Markdown files with named links and matching
reporting anchors. GitHub reported issues and private vulnerability
reporting enabled. Signed-out requests reached sign-in for both intended
destinations. No issue or advisory was submitted.

### Current local checks

On repo-local CPython 3.15.3 and Node 26.15.0, the Archive baseline ran
405 Python tests with 15 skips. All 19 station and 129 JavaScript tests
passed. All three profiles, the three CLI help commands and the leak gate
passed. The Archive tree `58acff807e9153ced3912ed8ac33ee032a200312`
was unchanged throughout. Pre-commit 4.7.0 checked staged whitespace
and secrets. No workflow changed.

At `9f4f7c539cc772b0179630ff878ecb60c92e6432` the Workbench suite passed
87 tests, including the cross-module journey. One Windows-only batch test
skipped on macOS. The [beta ledger](./beta-readiness.md#qualification-and-release-gates)
retains manual keyboard and assistive technology assessment, rendering,
target environments and release acceptance.

## Beta export privacy and Scorecard review, 15 December 2026

The release review of [069f2e6](https://github.com/edithatogo/aegisworkbench/commit/069f2e6c047d255719e4b4112df511a608f8da1d)
found operator home paths and device names in all seven archives. The export
test reproduced the disclosure in both Git archive roots. Workbench and its
five portable builds share the same source selection. The standalone Archive
download uses its own subtree. Keep the original records in Git and omit the
affected raw receipts from both exports. Use portable home references and
device roles in the accompanying notes. Check both export roots for local
paths, the Archive licence and the two frozen evaluation inputs. Reverting
this change restores the earlier selection and its disclosure risk.

The [solo-maintainer policy](https://github.com/edithatogo/repository-standards/blob/51500990198d49a83181624d4d840aa002ca9136/docs/openssf-scorecard-standard.md)
explains the residual branch and review findings. Preserve independent review,
the 14 required checks, conversation resolution and owner recovery. Automated
reviews do not establish GitHub approval by a second maintainer. A public
OpenSSF Best Practices self-assessment remains optional and unclaimed.
Motion's optional Rust4PM bridge still pulls in chrono 0.4.46 through
process_mining 0.7.1. [RustSec](https://github.com/RustSec/advisory-db/blob/main/crates/chrono/RUSTSEC-2026-0543.md)
reports no patched version. Keep the provider blocked and retain its lock
for audit. This review grants no alert waiver or release approval.

The [Windows acceptance run](https://github.com/edithatogo/aegisworkbench/actions/runs/49537860128/job/152518847867)
caught changed line endings in the standalone Archive export. With
`core.autocrlf=true`, the subtree missed the parent rules for the evaluation
plan, notice and runtime lock. The Archive licence also changed in both
exports. Pin LF in Archive itself and compare all four files in both exports
with their committed Git blobs, independently of checkout line endings.

## Keyboard focus during requests, 15 December 2026

At [4b70cf8](https://github.com/edithatogo/aegisworkbench/commit/4b70cf8671d2cbc76fd4b073c3b0c6d78218b15d),
pressing Enter on Grounded context returned the cited record but moved
keyboard focus to the page body. Native disabling removed focus during
the request. Keep the focused action in the tab order and expose its
temporary unavailable state with `aria-disabled`. The shared busy check
continues to reject repeat activation. Unavailable actions retain native
disabling. Avoid moving focus back if the user has already moved on.

The local reproduction failed before the change and passed afterwards
for Grounded context and both refresh buttons. The browser acceptance
case holds the first request, presses Enter twice, checks the request
count and checks focus during and after completion. Reverting this change
restores the previous focus loss. Full assistive technology review and
release approval remain open.

On 16 December the [hosted browser run](https://github.com/edithatogo/aegisworkbench/actions/runs/49559172805)
reported that the request was already handled. The keyboard regression
used a second route over the existing context guard. The guard now pauses
the loopback API request itself, after blocking external destinations.
The test still requires one request for two Enter presses and verifies
focus while busy and on completion.

## 16 December 2026 — Beta Scorecard dispositions

Reviewed [the receiving revision](https://github.com/edithatogo/aegisworkbench/commit/c77546dbcb93562e9a92bbc2ce3dbd53a317d9f8)
and the [Scorecard scan](https://github.com/edithatogo/aegisworkbench/actions/runs/49580358321).
For this beta only, the owner accepts the residual branch protection and
code review findings #1 and #13. Keep both alerts visible. The single-maintainer
ruleset retains owner recovery and zero mandatory human approvals. It requires
14 current checks and dismisses stale approvals. Independent read-only agent
review remains separate from GitHub human approval. Reassess for another
release or a change of maintainers.

The [Motion verification](../modules/aegis-motion/conductor/verification.md)
covers the local fix for #32. Confirm disposition on the default branch
through a fresh Scorecard run. Track #15 through the OpenSSF project record.
No passing badge, clinical acceptance or release approval is claimed.

## Signed release selection — 16 December 2026

The earlier release job rebuilt two sources after publication and omitted the
five tested cores and detached signature. The [release procedure](../docs/DISTRIBUTION.md#signed-release-inventory)
keeps the source preview separate from a signed seven-file selection. Draft
staging is an explicit local operation. Hosted jobs only verify release assets.

A local replay against the retained b0a0eca selection reproduced the signed
inventory from all five exact archive and manifest receipts. The public key
verified that list. The workflow and fictional staging tests cover missing,
changed and additional files, wrong signers, mismatched receipts and incomplete
drafts. The original release workflow failed the new read-only contract.
Native staging, new-revision runtime acceptance, rights clearance and release
authorisation remain separate. To roll back, hold staging and revert the
paired workflow change and policy binding together through review. Preserve
previous signed files and any partial staging receipts.

## Console reflow and session recovery, 17 December 2026

At a366378 the Task recording page needed 417 CSS pixels in a 320-pixel
viewport. The Actor, Case and Task labels exceeded their flex container.
Opening the loopback console without its private link also left a permanent
checking announcement after a refusal, even after changing views.

On the local candidate, the fictional console without a session used 320
pixels across all seven views at 320 by 800. Tab and Enter reached each
view from the skip link. The workspace status kept the private-link recovery
instruction when changing views. The test covered a missing session and
did not verify screen-reader behaviour, managed devices or hosted browsers.
The signed selection remains unchanged. Revert the console and its browser
checks together to roll back this change.

Review also identified the previous portal destination remaining usable after
a failed refresh. Clear the link and form handler when refreshing, and only
restore them from a successful response. The hosted browser test exercises a
single fictional outage followed by a manual refresh. The first local suite
correctly refused a dirty tree and a symlinked temporary directory. With the
initial fix committed and a physical temporary path, 26 tests passed across
the R8 console, cross-module and beta journey suites.
