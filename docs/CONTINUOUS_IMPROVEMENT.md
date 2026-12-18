# Continuous improvement

Run these commands with the repository’s Python interpreter and a data root
outside the application. Each command prints JSON and stops. None schedules
work, sends data, runs repairs or promotes a model. Store reports and hashes
privately because counts, timings and fingerprints can reveal activity.

## Select telemetry

Choose at least one source. You can combine one maintenance check, one
Archive receipt, up to ten Motion receipts, up to twenty Forge plan IDs
and one benchmark report. Supply the SHA-256 of the exact Archive receipt
and benchmark file you reviewed. Replace the example paths and identifiers
with your selections.

```sh
.venv/bin/python -I -B workbench.py --data-root /private/aegis-data telemetry \
  --maintenance --archive-receipt /private/capture.coverage.json --expect-archive RECEIPT_SHA256 \
  --motion-receipt /private/motion-receipt.json --forge-plan-id REVIEWED_PLAN_ID \
  > /private/selected-telemetry.json
```

- `--maintenance` reads health records for the selected root. It flags
  linked Knowledge collections without following them. Telemetry has no
  repair option. The separate `maintain --cloud-event` diagnostic can include
  paths and collection or session names.
- Archive checks the receipt’s counts and completeness assertions.
  Verifying WARC and CDX bytes requires a separate check.
- Motion checks the receipt’s file hashes and recomputes the task metrics,
  snapshot time and censored cases. Forge validates the stored receipt for
  each selected plan.
- Use `--benchmark-kind retrieval` for Archive and Knowledge retrieval
  reports or `--benchmark-kind evaluation` for R8 per-case evaluations.
  Include `--benchmark-report PATH --expect-benchmark SHA256` in either case.

The summaries omit resource URLs, file paths, collection names, task labels
and captured content. Each event carries an evidence hash. The reader
rejects duplicate evidence within an event type, impossible counts and
contradictory execution outcomes. A hash alone cannot establish who supplied
a report or whether it accurately describes the source. Review the original
records before taking action.

## Compare frozen benchmarks

Save the baseline and candidate separately. Record each file’s SHA-256
before comparing them. Retrieval reports must match on collection, case-file
hash, corpus hash and `k`. Keep older reports in their original case order.
Newer reports include case numbers that the reader checks against row order.

```sh
.venv/bin/python -I -B workbench.py --data-root /private/aegis-data frozen-compare \
  --kind retrieval --baseline /private/baseline.json --expect-baseline BASELINE_SHA256 \
  --candidate /private/candidate.json --expect-candidate CANDIDATE_SHA256
```

R8 evaluations must match on dataset, split, task, case IDs and metrics.
The reader checks supplied summaries against the case rows. Retrieval and
SciFact ranking evaluations require recall for every case. Older classification
reports can supply recall for the same subset on both sides. To include an
evaluation in telemetry, supply recall for every case or omit it throughout.

The default allows zero case regressions and at most twice the baseline
median latency. Use `--max-case-regressions` and `--max-latency-ratio` to set
explicit limits. A case that loses both score and recall counts once. A drop
in either mean always triggers a hold, even within the case budget. Timing
describes these runs only.

`frozen-compare` exits 0 for a candidate eligible for human review. Exit 2
with a JSON decision of `hold` means a comparison failed a check. Exit 2
with an error means the reader could not compare the evidence. The older
`benchmark-compare` command also reports paired losses. Inspect its JSON
result for the decision.

Use `project-scifact --report PATH --expect-report SHA256 --provider PROVIDER`
with `lexical`, `hybrid` or `reranked`. Save two projections and compare them
with `frozen-compare --kind evaluation`. The projection checks supplied query
IDs and selected aggregate metrics against the saved rows. It uses only
queries with annotated evidence in the sample and reports reciprocal rank
and recall at ten. Both supporting and contradicting documents count.
The command does not rerun models or measure stance or answer correctness.
The sampled public results cannot establish quality on a private workload.

## Produce a bounded proposal

Select saved telemetry, a frozen pair or both. Supply a hash for every
selected file. Workbench rechecks the comparison and verifies the source
revision and module trees before and after reading the evidence. In a source
export the manifest must agree with the inventoried release metadata.

```sh
.venv/bin/python -I -B workbench.py --data-root /private/aegis-data repair-propose \
  --telemetry /private/selected-telemetry.json --expect-telemetry TELEMETRY_SHA256 \
  --kind retrieval --baseline /private/baseline.json --expect-baseline BASELINE_SHA256 \
  --candidate /private/candidate.json --expect-candidate CANDIDATE_SHA256
```

Each proposal identifies the owner, evidence hash, acceptance check,
competing explanations and rollback point. A Forge ledger warning and
individual failed receipts retain separate evidence references. Review
one proposal at a time and reconcile related records together.

Verify authoritative Knowledge records before authorizing an index rebuild.
Reconcile incomplete captures and failed or uncertain Forge operations
before revising a plan. Check the original evidence and authority again at
execution time. A proposal grants no permission to act. Browser, desktop
and managed-device behavior still require separate qualification.

## Check extractive passages and abstention

Use a reviewed, private UTF-8 JSON file up to 1 MiB. Supply 1 to 1,000 cases
with opaque unique IDs. Each expected span uses zero-based Unicode code point
offsets into the original field with an exclusive end. A null label means
that the selector should abstain.

```json
{"schema_version":1,"cases":[
  {"id":"case-1","query":"canal","title":"Map","text":"The canal closed.","expected":{"field":"text","start":4,"end":9}},
  {"id":"case-2","query":"ocean","title":"Map","text":"The canal closed.","expected":null}
]}
```

```sh
python -I -B workbench.py evaluate-passages cases.json --expect-cases CASES_SHA256
```

The report retains case IDs, scores, abstentions and timings. Use
`frozen-compare --kind evaluation` with two saved reports from the same
reviewed file. The reader checks case IDs and rejects conflicting labels
across the selected history. A correct abstention and a correct extract
cannot both describe the same case. A point means that the extract contains
the whole labelled span in the designated field or that the selector
abstained as required.
This measures selection on supplied records. It cannot establish retrieval
recall, entailment, model calibration or clinical suitability.

Grounded summaries include only retrieval hits with a literal query term.
Related records and semantic-only hits remain available as context in
`evidence`. A summary abstains when no retrieval hit has a matching term.
The selector uses the indexed text and title, with a 1,200-character extract
limit. An upstream extraction limit still applies.

### Require more words in one passage

The optional `--min-query-coverage` flag on `grounded` and `evaluate-passages`
sets the minimum fraction of distinct query words a passage must match.
Values range from 0 to 1. The default of 0 preserves the literal-match rule.
For example, with `water canal` and a minimum of 1, both words must occur
in the same selected passage. A document containing the words in different
sentences may be retrieved without contributing a summary. Inspect
`evidence` for the original offsets, revision and `query_coverage`.

```sh
.venv/bin/python -I -B workbench.py --data-root "$DATA" grounded "water canal" \
  --collection selected --min-query-coverage 1
```

Matching ignores case and repeated query words. Punctuation alone gives no
match. Coverage measures word overlap. It cannot tell whether a passage
answers a question or contradicts it. A high minimum may hide good
paraphrases. Compare labelled cases first. A net loss of covered spans or
correct abstentions holds a frozen comparison even with a case allowance.

### Check the full annotated SciFact citation set

For the existing hash-pinned BEIR SciFact ZIP and original SciFact data
archive, run the passage selector without loading a model or creating an index.
Use the qualified repository interpreter and choose a new private report path.

```sh
python -I -B scripts/benchmark_scifact.py --passages-only \
  --archive "$BEIR_ZIP" --original "$SCIFACT_TAR" --output "$PRIVATE/new-report.json"
```

This uses all positive test citations, excluding pairs with no annotated
rationale from scoring. Each point requires verified offsets and a complete
annotated sentence after whitespace normalization. The selected document is
supplied to the selector. This does not measure document retrieval, stance or
abstention on unanswerable queries. Use `frozen-compare --kind evaluation`
for reports on the same pairs. The reader checks the ordered case IDs,
coverage, source hashes when supplied, and consistency of each score
with its offset and sentence flags. It cannot recheck a quote without
the original text.

The comparison reports changes in counts for exact offsets, labelled
sentences and complete single-sentence rationales. A case that loses
several measures counts once. A net loss on any measure puts the candidate
on hold even if the mean score stays the same and the case budget allows it.
Keep the public datasets outside Git and
retain the original attribution in the [evaluation record](../conductor/verification.md).

### Test abstention with SQuAD 2.0

Save the original development file from the [Stanford Question Answering
Dataset](https://rajpurkar.github.io/SQuAD-explorer/) outside the checkout.
Keep the dataset under its [CC BY-SA 4.0 licence](https://creativecommons.org/licenses/by-sa/4.0/).
See [Rajpurkar, Jia and Liang (2018)](https://aclanthology.org/P18-2124/)
for the question and annotation design.

```sh
.venv/bin/python -I -B scripts/benchmark_squad.py "$PRIVATE/dev-v2.0.json"
```

The offline reader checks the file digest before scoring. Each question
gets one attempt using its supplied paragraph. For answerable questions
the selected passage must contain at least one complete reference span at
its original offsets. For unanswerable questions only an empty selection
earns credit. The reader ignores suggested wrong answers. It prints counts
for all questions and separately for paragraphs longer than the selector's
1,200-character window. These groups overlap.

This measures passage selection. It cannot establish answer correctness or
retrieval quality. Do not compare it to official SQuAD exact match or F1.

To evaluate a proposed minimum, run the same command with
`--min-query-coverage` and a value from 0 to 1. The comparison counts a
question once even when several reference spans are available. It reports
how many formerly covered questions lost their span and how many unsupported
questions gained a correct abstention. Any lost span returns a hold with exit
status 2. No threshold is installed automatically.

For a separate check, supply the official SQuAD 2.0 training file with
`--training-holdout`. This selects whole articles whose UTF-8 title SHA-256
as a big-endian integer has remainder zero on division by five. Reserve
these articles before choosing the minimum. This subset is part of the
public training file and carries the same licence as the development file.
It does not establish performance on new domains.
