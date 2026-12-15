# Review Report: Workbench security

## Summary

The Archive follow-up changed the source fingerprint. Both read-only
reviewers supported a fresh local review with one correction to the
ActivityWatch retention statement.

## Verification Checks

- [x] **Plan Compliance** At `868c658`, strict OpenGrep 2.0.0 reported 18
  findings in 118 targets with zero scanner errors. The 10 affected files
  matched `c6a4a56`. The prior review correctly blocked all 18.
- [x] **Style Compliance** Retain the shared scanner and existing fixture.
  No change to rules, thresholds, approved locations or application behavior.
- [x] **New Tests** Extended the [Motion polling test](../../../modules/aegis-motion/tests/test_streaming.py)
  in `7baf9b8` to inspect the receipt and stored interval fields.
- [x] **Test Coverage** With the reviewed fingerprint, all 18 findings
  remained visible and zero blocked in the local trial. Different source,
  rules or targets each blocked 18. New and duplicate findings each blocked
  one. Missing findings and scanner errors invalidated the scan.
- [x] **Test Results** Python 3.15.3 on macOS ARM64 passed 28 Motion tests,
  25 focused policy and Conductor tests, and 66 Workbench tests at `78846c2`.
  The Windows launcher test required a Windows interpreter.

## Reviewed destinations

| Destination | Count | Boundary |
| --- | ---: | --- |
| Operator terminal | 13 | Selected Forge, Knowledge, Motion, Archive and Workbench results, benchmark summaries and verified input receipts |
| Browser test log | 1 | Fixed check names and platform metadata from synthetic fixtures |
| Loopback HTTP | 2 | Capture and replay enforce the local origin, restrict routes and reject redirects |
| Offline model | 1 | Manifest verification and explicit acknowledgement for a non-sensitive command-line prompt |
| Benchmark progress | 1 | Completed and total query counts on standard error |

## Findings

### High — the previous review cannot qualify the changed source

- **File** `repository-standards/security/offline-ai/.opengrep/archive-local-flows.json`
  line 3. The policy pinned by the [caller](../../../.github/workflows/offline-ai-security.yml)
  predates the recovery validation change and this archive.
- **Fix** Bind the reviewed flows to the clean final source in the shared
  policy. Include every tracked file in that fingerprint except the caller
  SHA bytes already normalized by the scanner. Recheck the final tree after
  archiving. The fingerprint belongs in the policy repository to avoid
  changing the source it identifies.

### Medium — the ActivityWatch retention description was inaccurate

- **Files** The shared review for Motion lines 972–974 and the
  [polling fixture](../../../modules/aegis-motion/tests/test_streaming.py).
  The original test missed an extra title in a synthetic terminal receipt.
  The strengthened test rejected the altered receipt.
- **Fix** Correct the shared explanation and verify the permitted receipt
  and provenance fields. The collector discards raw responses.

```diff
- Raw events stay in the selected local ledger.
+ The selected ledger stores normalized intervals, source IDs, states and provenance. Raw provider responses are discarded.
```

The shared rollout's missing specification, plan and metadata also prevented
its Conductor check. Restoring the links and files in the policy checkout
resolved that check. The wider rollout remains in progress.

## Rollout and rollback

This archive records the local Workbench review. Before changing the
consumer pin, receive the policy and its immutable workflow reference
through the shared repository checks. Then verify the exact Workbench
candidate on the hosted runners. For rollback, retain the previous
Workbench and policy pair `c6a4a56` and `00af3a8`. A new tree needs its
own review. No device, provider, publication or release approval follows.
