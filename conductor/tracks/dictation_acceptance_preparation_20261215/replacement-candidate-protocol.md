# Replacement candidate: corrected export and licence bytes

Prospective note, 15 December 2026, before the replacement operation. The frozen
[CPU comparison protocol](cpu-comparison-protocol.md), revision 2, remains
byte-unchanged, as do the existing workflow checks and the G2 requirements.

## Why another candidate is required

[Run 49536576316](https://github.com/edithatogo/aegisworkbench/actions/runs/49536576316)
passed its software checks at application revision
`d7cf9ceeff5ed164d4ba7916fc7f0f3d17253cea`. Its independently verified Workbench
manifest includes 43 files in historical evidence groups that the separate
[PR153](https://github.com/edithatogo/aegisworkbench/pull/153) export repair excludes.
All 43 recorded hashes match the retained source or its exact Windows CRLF
representation; 19 files contain the local-path pattern targeted by that repair.
This conclusion uses the bound manifest and source, not a new download of the
large candidate ZIP.

The strict Dictate allowlist contains none of those historical records. Both
packages nevertheless include Archive's licence as CRLF, while its unchanged
Git blob is LF. The reviewed dependency at
`c4d743eb9e0ba2422040773284bf893abae3154e` retains the records in Git, excludes
them from exports, sanitises exported notes and preserves canonical LF bytes.
Adoption of that dependency does not assert that PR153 has been received or
passed its own gates.

The original candidate, software receipts, failed predecessor and timing results
remain historical evidence. The paired delivery requires replacement because
its exported contents change, not because a different timing result is desired.

## Fixed replacement procedure

Publish and review the committed integration revision before invoking the
existing candidate workflow. Bind `expected_revision` and any reusable workflow
reference to that full SHA. Use the existing locked `whisper-turbo-q8` model and
`windows-dispatch` recipe, including its disclosed startup patch. Do not change
the engine/model locks, public fixture, settings or runtime qualification rules.

Run the existing export regressions and candidate qualification: native and
declared-import checks, all 11 browser checks, repeated standalone assembly,
actual Workbench dispatch with the shared speech payload, source/package
inventories, notices and cleanup. Verify that the corrected exports omit the
excluded records and retain the licence, lock and frozen evaluation inputs as
their Git bytes. Preserve failure diagnostics and require success before upload.

The unchanged candidate workflow requires one fresh conservative-then-dispatch
pair for this replacement source. It is a second, separately source-bound pair;
the original run measured 265.740 seconds conservative and 18.800 seconds dispatch
for the 11-second public fixture. Keep both pairs and any failures separately,
even if the new result is slower or its text differs. Do not pool results,
select the better result, introduce a new threshold or rerun the archived
documentation diagnostic. Prior candidate execution, uncontrolled caches and
full CLI timing retain the limitations in the frozen protocol. These observations
do not establish intended-device speed or representative clinical accuracy.

## Receiving and handover

Record the replacement's actual source, run, archives, manifests, expiry and
verified scope after execution. Until then, the replacement and receiving remain
pending. Preserve the saved d7 addendum and original packet/workbook; provide a
superseding handover rather than silently replacing historical identities.
Neither candidate qualifies G2: intended managed devices, physical microphones,
authorised representative audio, independent references, prospective owner
criteria and specialist adjudication remain required.
