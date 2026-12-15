# Continuous improvement

These commands use the existing owner modules and run only when explicitly
invoked. They print JSON to the terminal; they do not start a collector, send
telemetry, schedule work, execute repairs, change source records or promote a
candidate. Keep saved summaries and their hashes in private storage: counts,
timings and content hashes can still be sensitive.

## Select telemetry

Use the trusted repo-local Python and an explicit data root. Select one or
more of `--maintenance`, `--archive-receipt PATH --expect-archive SHA256`,
`--motion-receipt PATH`, `--forge-plan-id ID`, or `--benchmark-kind
retrieval|evaluation --benchmark-report PATH --expect-benchmark SHA256`.
Motion receipts and Forge plan IDs may be repeated within the command's
limits. `--maintenance` checks the explicitly selected data root and its
collections and session ledgers; it is read-only without `--repair-derived`.

```sh
.venv/bin/python -I -B workbench.py --data-root /private/aegis-data telemetry \
  --maintenance --archive-receipt /private/capture.coverage.json --expect-archive RECEIPT_SHA256 \
  --motion-receipt /private/motion-receipt.json --forge-plan-id REVIEWED_PLAN_ID \
  > /private/selected-telemetry.json
```

The result contains content-free CloudEvents-shaped summaries and hashes,
without resource URLs, file paths, collection names, task labels or captured
content. Archive's existing receipt validator checks the selected capture
assertions; the receipt does not prove its WARC or CDX files were verified.
Motion's owner recomputes selected task metrics from the hash-checked run;
Forge validates the selected stored receipt. The retrieval benchmark is the
existing Archive/Knowledge evaluation, and the evaluation form uses the R8
per-case guard. A missing, corrupt or mismatched selected source is refused;
the command does not silently replace it with an empty success. No source is
selected merely because it exists.

The summaries are bounded snapshots. Source hashes establish byte identity,
not publisher authentication or semantic accuracy. Before a later action,
review the original evidence and check that it remains current. `maintain
--cloud-event` remains available for a more detailed local diagnostic; it may
contain paths and collection or session names and should remain private.

## Compare frozen benchmarks

Save the baseline and candidate reports separately, and independently record
the SHA-256 of each exact file before selecting it. Both must refer to the same
labelled cohort and corpus. Retrieval reports must use the same collection,
case-file hash, corpus hash and `k`; newer reports also retain explicit case
ordinals. Older reports can be compared in their frozen case order. R8
evaluation reports must have the same dataset, split, task, case IDs and
metrics. Neither a hash nor a user-supplied label proves the cohort is truly
held out.

```sh
.venv/bin/python -I -B workbench.py --data-root /private/aegis-data frozen-compare \
  --kind retrieval --baseline /private/baseline.json --expect-baseline BASELINE_SHA256 \
  --candidate /private/candidate.json --expect-candidate CANDIDATE_SHA256
```

The default permits zero case regressions and a median latency ratio of at
most two; both limits can be set explicitly. Per-case recall and reciprocal
rank losses are counted even when other cases keep the average unchanged.
Aggregate quality losses and latency-budget breaches also produce `hold`.
The command prints its comparison and exits 2 on a hold or invalid evidence;
an eligible result is for human review and exits 0. Latency is descriptive,
not a statistical comparison. Existing `benchmark-compare` now also reports
paired-case losses and cannot label an offsetting average as no regression.

`project-scifact --report PATH --expect-report SHA256 --provider
lexical|hybrid|reranked` projects the existing sampled public SciFact report
into an R8 evaluation report. It selects only cases with an annotated evidence
document in that sample, binds the source report, sample and labels, and uses
evidence MRR and recall at ten. Save two explicit projections and use
`frozen-compare --kind evaluation` to compare them. The projection does not
rerun the models or independently verify the original report. Support and
contradiction both count as evidence; stance and answer correctness are not
measured. The sample is not a full-corpus or private-workload benchmark.

## Produce a bounded proposal

Select a saved telemetry summary, a frozen benchmark pair, or both. The hashes
are mandatory for every selected file. The proposal rechecks the benchmark
pair and binds the current verified Workbench revision and module trees.

```sh
.venv/bin/python -I -B workbench.py --data-root /private/aegis-data repair-propose \
  --telemetry /private/selected-telemetry.json --expect-telemetry TELEMETRY_SHA256 \
  --kind retrieval --baseline /private/baseline.json --expect-baseline BASELINE_SHA256 \
  --candidate /private/candidate.json --expect-candidate CANDIDATE_SHA256
```

Only recognized conditions produce fixed review proposals. Each identifies
the owner, evidence hash, acceptance check, competing explanations and a
rollback boundary. Review one repair at a time. An inconsistent Knowledge
index requires authoritative-health verification before any separately
authorized derived rebuild. An incomplete Archive capture or a failed Forge
attempt requires reconciliation before a revised action. Recheck evidence
and authority at the moment of any action; a proposal is neither a Forge plan
nor permission to execute. No proposal installs, resets, merges or promotes
anything. Unknown native/browser/managed-device behavior remains unqualified.
