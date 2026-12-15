# Review Report: Process Intelligence

## Summary

Two read-only reviewers approved local archiving after the corrections in `fd20044`, with native recording, semantic inference and process simulation still open in [Motion](../../../modules/aegis-motion/conductor/tracks.md).

## Verification Checks

- [x] **Plan Compliance** — All five local acceptance items have evidence in the [Motion ledger](../../../modules/aegis-motion/conductor/verification.md).
- [x] **Style Compliance** — Python compilation, Rust formatting, staged hooks and whitespace checks passed. The bridge reuses Rust4PM and the adapters retain the existing provider contracts.
- [x] **New Tests** — Added six Motion tests and extended the existing loopback, review, costing and native qualification cases.
- [x] **Test Coverage** — Fictional inputs, changed records, provider refusals, a public boundary proxy and the Workbench journey. No coverage percentage or device acceptance inferred.
- [x] **Test Results** — All 34 Motion tests passed. Workbench at `dbbd2c6` had 73 passes and one Windows-only skip on macOS. Rust4PM and Dapane passed the selected fictional checks.

## Findings

Locations refer to `e44be3f` under `modules/aegis-motion/`. The excerpts show the repairs applied in `fd20044`.

### High — A new completion could predate the last snapshot

- **File** — `motion.py` lines 128–137 and 208–222.
- **Context** — A caller could backdate lifecycle events or replace stream metadata in a manual revision. Clipping before comparison also hid changes to known provider events.
- **Applied fix** — Compare known IDs before clipping. Preserve raw stream inputs on manual correction and route earlier observations through the separate late-data field.

```diff
- if instant(document["snapshot_at"]) < instant(previous["snapshot_at"]):
+ cutoff = instant(previous["snapshot_at"])
+ if any(instant(event["at"]) < cutoff for event in document["events"][len(previous["events"]):]):
+     raise ValueError("new event precedes prior cutoff; use late_observations for late signals")
+ if instant(document["snapshot_at"]) < cutoff:
```

### Medium — Accepted task records lost the gaps in their evidence

- **File** — `motion.py` lines 384–418 and 898–901, `motion_events.py` lines 81–86.
- **Context** — The elapsed span could be mistaken for continuous coverage. Whitespace alone could stand in for a label, explanation or simulation assumption.
- **Applied fix** — Reject blank text and preserve the actor and signal evidence. Completion stays unassessed.

```diff
- 'start':candidate['start'],'end':candidate['end'],'event_ids':candidate['event_ids'],
+ **{k:candidate[k] for k in ('actor','start','end','event_ids','signal_states',
+                             'covered_signal_seconds','unobserved_gap_seconds')},
```

### Medium — Simultaneous completions acquired an arbitrary order

- **File** — `motion_events.py` line 229.
- **Context** — Reversing the two input records changed the reported variant. Both records describe the same instant.
- **Applied fix** — List affected cases separately. Verify both input orders and retain both events in XES and OCEL.

```diff
- variants = Counter(tuple(v) for case, v in completed.items() if case not in censored_cases)
+ variants = Counter(tuple(label for _, label in trace) for case, trace in completed.items()
+                    if case not in censored_cases and case not in tied)
```

### Medium — An unreachable ending masked a valid alignment

- **File** — `optional/rust4pm-bridge/src/main.rs` lines 157–190.
- **Context** — The old executable failed on an unreachable first ending and accepted the reverse order. Rust4PM gives no visit count on failure.
- **Applied fix** — Sort and deduplicate endings, reserve each a share of the trace budget and continue only on a proven unreachable ending. Exhausting a share can leave a large search unassessed.

```diff
- let result = align_trace(net, activities, &options).map_err(|error| error.to_string())?;
+ let result = match align_trace(net, activities, &options) {
+     Ok(result) => result,
+     Err(AlignmentError::SearchError(SearchError::Unreachable)) => continue,
+     Err(error) => return Err(error.to_string()),
+ };
```

### Medium — Returned costing details could exceed the selection

- **File** — `motion.py` lines 840–869.
- **Context** — A recomputed output digest still passed with an added locator, attribution ID or substituted component.
- **Applied fix** — Match both source records, selected quotes, components and attribution. Accept omitted optional source fields only when their values are null.

```diff
- any(line['source'].get(k) != v for k,v in original['source'].items()) or
+ not same_dapane_source(original.get('source'),line.get('source')) or
```

### Low — The XES comparison ignored missing declarations

- **File** — `tests/qualify_rust4pm_bridge.py` lines 35–54.
- **Context** — The comparison still passed with all classifiers and extensions removed.
- **Applied fix** — Compare extension declarations and effective classifier scope and keys. Exercise removal and changed scope as negative controls, and verify Motion OCEL exports and a mixed XML and SQLite path.

```diff
- return traces
+ return extensions, classifiers, traces
```

## Decision and rollback

The recording reviewer lifted the initial hold after checking cutoff, stream and gap regressions. The integration reviewer verified the ordering and declaration controls and reviewed the provider changes. The integrator ran both native binaries. Neither review confers deployment approval.

If the fixes regress, revert `fd20044` as a unit, restore the prior qualification limits and reopen this plan. Retain the original session revisions and provider receipts. The pre-review Workbench baseline is `e44be3f`.
