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
The reader checks supplied summaries against the case rows. The retrieval
and SciFact evaluations require recall for every case. Older classification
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
