# Review Report: Archive GUI/CLI parity

## Summary

The four console tasks meet their local acceptance criteria after the recovery fix in `6864892` and the corrections to the action inventory.

## Verification Checks

- [x] **Plan Compliance** All four tasks meet AC1 to AC3. The [receiving contract](../../tracks/consolidation_cli_parity_20261129/plan.md) retains its separate G3 requirements.
- [x] **Style Compliance** The fix uses the existing validators and console protocol. It adds no dependencies.
- [x] **New Tests** The [regression](../../../tests/js/archive_console.test.js) exercises both commands, checks for zero station requests and confirms the console stays idle.
- [x] **Test Coverage** Local synthetic coverage includes fresh and resumed captures, denial, robots, WARC/CDX exports, viewer history and diagnostics. The inventory check matched 37 control IDs, 31 handlers, four links and seven dynamic checks.
- [x] **Test Results** All 24 focused tests passed. The full baseline ran 405 Python tests (15 skips), 19 station tests and 129 JavaScript tests. All three distribution tests passed with the wheel built from `6864892`. Workbench verified `9e46102` and ran 67 tests (one Windows-only skip). No test failed.

## Findings

### High — incomplete resume requests could start a new capture

- **File** `optional/browser_capture/archive_console.js` lines 568–622 at `c6a4a56`.
- **Context** A generation without an archive ID reached fresh archive initialization. A null route selected native capture. The regression initially received `operation_failed` from the fictional station.
- **Suggestion applied** Validate both checkpoint fields and the route before attaching to the station. The corrected commands return `invalid_request` for these inputs.

```diff
-    let route = request.route ?? 'native';
+    let {route = 'native'} = request;
+    if (!['native', 'browser'].includes(route)) throw new CommandError('invalid_request', 'Choose native or browser route.');
+    const resuming = request.restore_settings || request.archive_id !== undefined || request.generation !== undefined;
+    const id = resuming && text(request.archive_id, 'archive_id');
+    const generation = resuming && positive(request.generation, 'generation');
```

### Medium — the action map predated wheel support and hosted checks

- **Files** `action-map.md` lines 10–25 and `docs/CONSOLIDATION_CLI_PARITY.md` lines 21–28, 85 and 134–135 at `c6a4a56`.
- **Context** The feature map omitted installed commands. The broader inventory still described a local branch and unrun scenarios.
- **Suggestion applied** Link the [installed commands](../../../docs/CLI.md#installed-wheel), [current inventory](../../../docs/CONSOLIDATION_CLI_PARITY.md) and [hosted run at c6a4a56](https://github.com/edithatogo/aegisworkbench/actions/runs/49436823549). Retain the 8 December catalogue links at their original Git revision.

```diff
- full source layout and Node; it is not included in the standalone Python wheel.
+ The wheel includes the console and headless station. Supply Node 24 or later.
```

## Decision

The Archive reviewer lifted the hold after checking the fix. The integration reviewer requested record corrections and preservation of G3. The owner requested fixes and local archiving. The panel recommends archiving the console feature and retaining the separate receiving contract for native Windows browser policy, removable media, sync and provider checks.

The [hosted module checks](https://github.com/edithatogo/aegisworkbench/actions/runs/49436823533) apply to `c6a4a56`. OpenGrep 2.0.0 found the same 18 locations across 118 targets at `9e46102`, with no scanner errors. The shared review binds to the exact source and reports `scope_changed` on this revision. A fresh review and hosted checks are required before merge. This decision grants no GitHub approval or release authority.

For rollback, revert the archive move before the review records. Reverting `6864892` would restore the unsafe request handling. Keep the regression when preparing a replacement.
