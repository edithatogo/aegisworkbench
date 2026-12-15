# Review Report: Reviewed Automation

## Summary

Both read-only reviewers approved the local file workflow after the fixes in `6d0ff76`, with other destinations and device qualification still tracked in [Forge](../../../modules/aegis-forge/conductor/plan.md).

## Verification Checks

- [x] **Plan Compliance** — The [verification record](../../../modules/aegis-forge/conductor/verification.md) covers simulation, recovery, compensation, the ledger and capability limits.
- [x] **Style Compliance** — Standard library only. Plan review, simulation and execution use one preflight function. Compilation, whitespace and commit checks passed.
- [x] **New Tests** — Eight new Forge cases and expanded coverage of alternative recoveries and Workbench review.
- [x] **Test Coverage** — Synthetic commands, filesystem effects, damaged fictional receipts, workflow ordering, cross-module exchange and one macOS file restriction. No claim of complete coverage.
- [x] **Test Results** — All 40 Forge tests passed. Workbench had 73 passes and a Windows-only skip on macOS at `f7a52e3`.

## Findings

Locations refer to `d3a6a3e`. Forge paths are relative to `modules/aegis-forge/`. All changes below were applied in `6d0ff76`.

### High — Planning could create the selected destination

- **File** — `forge.py` lines 861–865 and 878–899, `file_effects.py` lines 23–42.
- **Context** — Using a missing target for JSON output wrote to that file during planning. A different case spelling of a workspace directory passed the exclusion on this Mac.
- **Applied fix** — Check output paths against effect targets, including in workflows and assessments. Reuse case and Unicode normalisation for protected paths. Reserve the selected ledger, its parents and SQLite journal files.

```diff
- with args.output.open("x", encoding="utf-8") as output:
-     output.write(json.dumps(result, indent=2)+"\\n")
+ write_review(args.output,result,args.data_root)
```

### High — Receipt reuse could lose the file evidence

- **File** — `forge.py` lines 281–295, 498–500 and 589–599.
- **Context** — A successful receipt without its destination, or with a different path hash, could release another workflow step. An output could also disappear before later work began.
- **Applied fix** — Match the stored destination and lineage against each supplied plan. Recheck recorded file outputs before starting pending work. Exact replay still retrieves the receipt without launching the command or needing the original workspace.

```diff
- receipt = lookup_receipt(plan["plan_id"], data_root)
+ receipt = plan_receipt(plan, data_root)
```

### High — A later recovery could overlook a changed original attempt

- **File** — `forge.py` lines 314–367 and 436–466.
- **Context** — A second follow-up accepted an altered or missing ancestor. Reusing an already successful recovery alongside a pending step had the same gap. An alternative recovery could run after resolution if the destination returned to its initial state.
- **Applied fix** — Verify every prior receipt digest, compare the current file with the immediate assessment and reject a second resolution of the same attempt. Require a nonblank reason. A command known to have stopped before launch cannot support compensation.

```diff
+ while lineage is not None:
+     source = lineage['source_plan']
+     prior = lookup_receipt(source['plan_id'], data_root)
+     if prior is None or digest(prior) != lineage['assessment']['source_receipt_sha256']:
+         raise ForgeError('recovery_evidence_or_destination_changed')
+     lineage = source['lineage']
```

### High — A late error hid earlier workflow effects

- **File** — `forge.py` lines 602–606 and 906–907.
- **Context** — When the first step turned a later file target into a directory, the CLI reported that no execution had occurred. Removing its parent also lost the earlier receipt from the result.
- **Applied fix** — Return the blocked step ID together with earlier receipts. Keep ambiguous ledger failures separate and avoid automatic retry.

```diff
- except ForgeError:
+ except (ForgeError, file_effects.FileEffectError, OSError):
```

### Medium — Workbench review and Forge disagreed about eligible plans

- **File** — Root `extensions.py` lines 460–473 and `workbench.py` lines 835–838.
- **Context** — A duplicate JSON key could result in a plan being offered for review which Forge refused. A proposed intervention also missed an unresolved destination hold.
- **Applied fix** — Reuse Forge's duplicate-key rejection and read-only preflight. Neither view grants permission to execute.

```diff
- forge.validate_plan(plan,plan.get('plan_id'));forge.validate_bindings(plan)
+ forge.preflight_plan(plan,data)
```

## Decision and rollback

The reviewers checked the affected source and regressions. The integrator ran the tests and the fictional native probe. The original implementation reached main in PR #146. The changes here remain local.

If required, revert the combined source and tests in `6d0ff76`, reopen this plan and reinstate the affected holds. The previous local baseline is `d3a6a3e`. Preserve all original plans, assessments, reservations and receipts. Rolling back code cannot reverse an external effect.
