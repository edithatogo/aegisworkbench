# Review Report: Continuous Improvement

## Summary

Both read-only reviewers approved local archiving after `54c11d3` corrected the comparison, telemetry and proposal defects, and the reranker remains on hold.

## Verification Checks

- [x] **Plan Compliance** — Checked the [specification](spec.md) against the integrated owners and retained [9 December history](history.md).
- [x] **Style Compliance** — Reused the owner checks and the standard library. All four changed Python files compiled. Whitespace and staged secret checks passed.
- [x] **New Tests** — Seven new unit tests, additional SciFact cases and a stronger end-to-end assertion on Forge evidence.
- [x] **Test Coverage** — Fictional evidence covers selection, redaction, contradictory records, paired metrics, changed revisions and unchanged Knowledge and Forge databases. Also checked the saved public sample and relocated source. These checks do not measure production coverage.
- [x] **Test Results** — At `8c4ac36`, Workbench had 80 passes and one Windows-only skip on macOS. All 19 improvement tests passed after moving the source export to a path with a space.

## Findings

Locations refer to `712d18e`. The fixes below are in `54c11d3`.

### High — A case budget could hide a drop in mean recall

- **File** — `extensions.py` lines 119–160 and 191–193.
- **Context** — Two cases retained score 1. Recall fell from 1 to 0.75 on average. Allowing one case regression incorrectly made the candidate eligible for review.
- **Applied fix** — Hold on a decline in either mean independently of the case count. Keep paired recall for legacy classification subsets. Check per-case values and any supplied summaries, including the median.

```diff
- if change<0 or regressed>max_case_regressions:reasons.append('quality_regression')
+ if change<0 or (recall_change is not None and recall_change<0) or regressed>max_case_regressions:
+     reasons.append('quality_regression')
```

### High — Conflicting outcomes could suppress a Forge review

- **File** — `extensions.py` lines 339–394 and 409–430.
- **Context** — A rehashed summary could claim success without an attempt or despite a failed postcondition. A ledger warning could also hide the evidence reference for a particular failed attempt.
- **Applied fix** — Validate the outcome against Forge’s attempt, timing and destination rules. Require distinct evidence per event type and enforce the collection limits. Preserve every selected failure as a separately reviewable reference. No proposal grants execution authority.

```diff
- if any(item['kind']==code for item in proposals):return
  proposals.append({'kind':code,'owner':owner,'review_action':action,'acceptance':criterion,
```

### High — A package could misidentify the source of a proposal

- **File** — `workbench.py` lines 42–68 and `extensions.py` lines 406–410 and 447.
- **Context** — Changing a module revision in the manifest left the inventory checks green. A proposal could copy an unrelated hash or a path into its revision map.
- **Applied fix** — Cross-check the owner set and Git identifiers against the inventoried release metadata. Recheck the suite and checkout revision before returning a proposal. The inventory cannot authenticate the publisher.

```diff
- 'publisher_signature': 'not_supplied', 'revisions': expected['revisions'],
+ 'publisher_signature': 'not_supplied', 'revisions': revisions,
```

### Medium — The readers accepted ambiguous or inconsistent evidence

- **File** — `workbench.py` lines 146–157, 262–277, 687–688, 720–749 and 964–965, and `extensions.py` lines 207–242 and 287–293.
- **Context** — A repeated JSON key could replace a score. Boolean values passed some numeric checks. Changing a Motion snapshot or dropping a censored case escaped detection after updating its hash. A linked Knowledge collection disappeared from health counts. A SciFact report could contradict its query set or claim half a hit for one labelled document.
- **Applied fix** — Share strict JSON parsing across the readers. Check numeric types, owner counts, snapshot and censoring fields, query hashes, evidence ranks and selected aggregates. Surface linked collections as unhealthy without following them.

```diff
- report=json.loads(files['report.json'])
+ report=evidence_json(files['report.json'])
```

## Decision and rollback

Archive the local implementation. The [verification ledger](../../verification.md) records the public comparison, guide review, test revisions and remaining limits. The [operator guide](../../../docs/CONTINUOUS_IMPROVEMENT.md) describes the manual review path.

Keep the hybrid baseline for this comparison. The sampled evidence cannot qualify another workload or a target device. No repair, model replacement or deployment was authorized. To roll back the implementation, revert `54c11d3` on a review branch and rerun the regression checks. Preserve original reports, operation history and previous receipts.
