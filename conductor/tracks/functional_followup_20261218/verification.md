# Local implementation and review, 18 December 2026

The branch started at `82e9a69`. The [received baseline](../../verification.md#receiving-baseline-on-18-december-2026)
and its private package signatures remain specific to that revision. The last
runtime and test change in this increment is `69a257e`. This record covers
local engineering only. No personal data, account operation or publication
was needed.

## File views and execution

`89ecb41` added opaque proposal references and a separately reviewed
Workbench file effect. Two read-only reviewers examined the combined work.
The first found that replay after compensation could return an old success
and that a mismatched data root could separate a file from its receipt.
`1be8fa1` binds the selected ledger before any workflow step or reservation,
carries it through compensation, and refuses a new plan for an already
recorded identity.

The [CLI sequence](../../../docs/WORKBENCH_GUIDE.md#save-a-reviewed-file-view)
ran on three fictional files. It created no view during simulation, created
one after explicit review, read the selected references, inspected the receipt
and removed the unchanged view through a second approved plan. The three
originals were byte-identical. Revision changes, withdrawal, changed destination,
wrong ledger and duplicate outcomes have negative tests. This is a selected
collection snapshot. No filesystem monitor or live filing rule is implied.

## Extractive evidence

`fa8863a` added source-window selection and frozen span or abstention checks.
The second reviewer found a missing report provider and ambiguous labels for
context in the console. `270526d` corrected both. Eight additional fictional
cases passed. An isolated DOM check distinguished matches, linked context,
semantic context and abstention after correcting the test double's append
behavior. No new rendered browser or assistive-technology result is claimed.

The [full citation command](../../../docs/CONTINUOUS_IMPROVEMENT.md#check-the-full-annotated-scifact-citation-set)
used the pinned public BEIR and original SciFact archives. The 300 test
queries had 339 positive citation pairs. The 209 with annotated sentences
formed the scoring denominator. Unannotated citations were excluded. This is
an evaluation of selection within supplied documents, with support and
contradiction treated equally.

| Selector | Verified offsets | Exact annotated sentences | Complete single-sentence rationales |
| --- | ---: | ---: | ---: |
| Received baseline | 209 | 94 | 90 |
| First window selector | 209 | 92 | 88 |
| Corrected window selector | 209 | 94 | 90 |

Two titles displaced correct body sentences. In `a369cfc` the title became a
fallback only. Review also established that title-only hits must never receive
abstract credit. The negative test failed before the `69a257e` repair and
passed afterwards. On the fixed public set no individual annotated pair
regressed or improved relative to baseline. The 128 labelled pairs outside
the earlier document sample had 60 exact matches with both selectors.
The report SHA-256 is
`28a48dc6cbed15b65ca2cb50b5bcc184aabcc996ad01321c0d6b7ecb45bed3da`.
This set informed the correction. It is unsuitable as an untouched validation
set for further tuning. No retrieval model was promoted and the earlier
reranker hold remains.

## Process evidence

`262e170` covered [typed exchange](../../../modules/aegis-motion/conductor/verification.md#typed-events-on-18-december-2026).
`f4d09d8` added optional reviewed activity-code suggestions. The default
remains temporal only. Missing codes, source mismatches, gaps, focus and mixed
signals abstain. Acceptance still requires a separate case, task, label and
reason. Reviewed labels can disagree with suggestions. No completion is inferred.
The second reviewer identified signed-zero equality in the append-only
comparison and a permissive boolean oracle. `270526d` checks canonical bytes
and rejects malformed XES booleans. The selected native bridge passed again.

## Checks and remaining work

On macOS ARM64 with repository Python 3.15.3, Knowledge passed 58 tests with
the isolated calendar provider, Motion passed 43 and Forge passed 41. The
Archive gate ran 405 Python tests with 15 skips, 19 station tests and 134
JavaScript tests. Its identifier check passed. The temporary path for Knowledge
had to be physical. Console tests correctly refused a dirty checkout and passed
after commit. At `270526d` the integrated run passed 210 tests with three
platform skips. The later benchmark changes passed 14 focused intelligence
tests and six benchmark tests. The complete final run is retained separately
against the resulting Git head.

The previous offline policy record cannot cover the changed tree. Of 21
reported flows, 18 retain their exact reviewed snippets, two Motion output
calls now carry optional activity-map inputs and one new terminal summary
prints only the private report digest and two counts. Both reviewers checked
the affected output boundaries. The proposed policy record stays private
until separately integrated. Existing protection, checks and alerts stay in
force. No hosted result on this branch is claimed.

Rollback uses reviewed reverts in reverse dependency order to the baseline,
followed by fresh checks. Keep receipts and original records. A code revert
does not compensate an effect. [Deployment acceptance](../dictation_deployment_acceptance_20261215/index.md),
[paired dictation preparation](../dictation_acceptance_preparation_20261215/index.md),
[Archive G3](../../../modules/aegisarchive/conductor/tracks/consolidation_cli_parity_20261129/index.md),
independent task and answer labels, real optional providers and broader
device, accessibility, privacy and redistribution acceptance remain open.

## Receiving checks for PR 159

On 18 December the [policy change](https://github.com/edithatogo/repository-standards/pull/562)
merged at `5b72b71` before [Workbench](https://github.com/edithatogo/aegisworkbench/pull/159)
merged at `d858f2367f91e0d6d36331eff0613a5ef4266edb`. The reviewed trees matched
the merged trees. All three required policy checks and fourteen required
Workbench checks passed. The [image review](https://github.com/edithatogo/repository-standards/actions/runs/50253473291)
verified four glibc and three Python backports, with zero ignored matches.
The [receiving security workflow](https://github.com/edithatogo/aegisworkbench/actions/runs/50270994138)
passed. The strict local check reported 21 reviewed flows with zero blockers.

All ten policy push workflows, fourteen Workbench push workflows and eight
Workbench qualification runs succeeded. The final Workbench check list had
68 successes and six conditional skips. Five superseded reconciliation
runs were cancelled. The last reconciliation succeeded. The local parent
suite ran 215 tests with three platform skips.

[Distribution](https://github.com/edithatogo/aegisworkbench/actions/runs/50271042581)
and [native qualification](https://github.com/edithatogo/aegisworkbench/actions/runs/50271070277)
passed. The private rehearsal verified the detached signature, both sources,
all five portable cores and their runtime receipts. Each selected package was
reproduced. Offline checks covered macOS ARM64 and Linux ARM64 and x86-64
(the latter under Rosetta). Hosted Windows standard-user checks passed.
The new Windows guest run and offline Intel Mac check remain open.
The keyboard and narrow-layout review used fictional data. Assistive
technology, managed-device policy, physical recording, privacy and
redistribution still require separate evidence. No release was published.

## Local passage comparisons

The rehearsal at `9b45531` predates these changes. The signed inventory at `284fbba` includes them. At `ecdaa78`
the comparator held a lost complete rationale even when the headline
score was unchanged. It rejected inconsistent score and offset flags,
changed input hashes, stale splits and incompatible labels across a
four-report history. These regressions were reproduced before correction.
The synthetic challenges used copies of a retained SciFact report.
The real 209-pair result remained 94 exact matches and 90 complete
single-sentence rationales. No model was trained or promoted.

The [offline SQuAD reader](../../../docs/CONTINUOUS_IMPROVEMENT.md#test-abstention-with-squad-20)
at `cf8b0a1` used the [SQuAD 2.0 development file](https://rajpurkar.github.io/SQuAD-explorer/)
from [Rajpurkar, Jia and Liang (2018)](https://aclanthology.org/P18-2124/).
The input SHA-256 was `80a5225e94905956a6446d296ca1093975c4d3b3260f1d6c8f68bc2ab77182d8`.
The dataset remains outside Git under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
A second reviewer independently reproduced the counts.

| Supplied paragraphs | Reference span contained | Correct abstention |
| --- | ---: | ---: |
| All questions | 4,718 / 5,928 | 17 / 5,945 |
| Subset over 1,200 characters | 464 / 587 | 1 / 574 |

The selector frequently returns a passage when the paragraph cannot
answer the question. An exploratory filter required two distinct matching
terms when the query had at least two. It gained 148 correct abstentions
but lost 55 previously covered answers. The trial exceeded the zero-loss limit. The deployed selector is unchanged. This development-set check
does not measure answer generation, entailment or retrieval. Calibrated
abstention and independent evaluation on new inputs remain open.

Two reviewers checked the history and benchmark changes. A real export
nested inside another Git checkout reproduced a wrong revision in the
initial reader. At `cf8b0a1`, both readers used the verified inventory
and rechecked the source before reporting. The SQuAD reports matched
byte for byte across checkout and export. SciFact matched on all case
outcomes with timing excluded. Revert the dependent comparison commits
in reverse order if necessary. Preserve original reports and holds.

## Local abstention trial

After [PR #161](https://github.com/edithatogo/aegisworkbench/pull/161)
the baseline is `284fbba`. The [earlier comparison](#local-passage-comparisons)
is included there. The optional [query coverage setting](../../../docs/CONTINUOUS_IMPROVEMENT.md#test-abstention-with-squad-20)
at `33a0ecd` reached main through [PR #162](https://github.com/edithatogo/aegisworkbench/pull/162). It can withhold a summary when the best
passage contains too few distinct query words. Retrieved evidence keeps
its revision and offsets. The default still requires a literal match.

The pilot used the official [SQuAD 2.0](https://rajpurkar.github.io/SQuAD-explorer/)
training file with SHA-256
`68dcfbb971bd3e96d5b46c7177b16c1a4e7d4bdef19fb204502738552dede002`.
Group questions by article. Interpret the SHA-256 digest of the UTF-8
title as a big-endian integer modulo five. Bucket one supplied the pilot.
The highest tenth retaining at least 95% of its previous span hits was
0.30. Freeze that value before evaluating bucket zero, which contains
92 articles and 27,073 questions. Keep the data outside Git.

| Split | Span hits at default | Span hits at 0.30 | Correct abstentions at default | Correct abstentions at 0.30 |
| --- | ---: | ---: | ---: | ---: |
| Familiar development | 4,718 / 5,928 | 4,535 / 5,928 | 17 / 5,945 | 566 / 5,945 |
| Reserved training articles | 12,745 / 16,938 | 12,120 / 16,938 | 21 / 10,135 | 1,104 / 10,135 |

**Hold.** The reserved articles gained 1,083 correct abstentions but lost
625 covered spans. The development file lost 183. Both exceed the
zero-loss limit. Recounting from the original offsets and selected
passages reproduced both results. The experiment measures containment
in supplied paragraphs. It cannot establish answer quality, calibration
or performance in another domain. Keep the default unchanged. A future
candidate needs fresh labelled articles and a frozen comparison.

Two reviewers checked the proposed changes. Tests cover empty selections,
invalid thresholds, contradictory labels and losses hidden by an overall
score. With networking disabled, the CLI kept the same revision and
quote when it withheld a fictional summary and included the summary at
the exact threshold. To undo the trial, revert the implementation with the
matching workflow pin and preserve the comparison record.

## Functional closeout on 20 December 2026

The [Motion checks](../../../modules/aegis-motion/conductor/verification.md#event-log-conversion-on-20-december-2026)
cover the typed import and conversion work at `65163b8`. Two independent
read-only reviewers approved the corrected implementation. The native
workflow now selects the same statistics revision at its original upstream
and includes three hosted bridge jobs. Hosted results must be checked at
the received revision.

Python 3.15.3 verified the four committed module trees. The root suite
ran 232 tests on macOS ARM64 with 229 passes and three platform skips.
The Windows launcher and two Linux browser checks require their native
runners. The synthetic journey included Knowledge, Motion and exactly-once
Forge execution. Reusing the Motion run ID left the previous result intact.

This closes AC1 to AC4 in the fictional scope. The earlier abstention trial
does not justify a default change. Live destination recovery, independent
labels, real provider calibration, device testing and release acceptance
remain separate. Revert the receiving change with its matching policy
binding to undo this implementation. Retain historical records and receipts.
