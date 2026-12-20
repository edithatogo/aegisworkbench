# Track 001 — Motion event exchange

## Implemented increment

- [x] Independent local CLI and separate suite data-root convention.
- [x] Explicit UTC observations, closed-task lifecycle and bounded input checks.
- [x] Interval unions, gap/unknown exclusion, waiting, pauses and actor handoffs.
- [x] Manual correction audit with revalidated effective event view.
- [x] Case-centric XES and object-centric OCEL 2.0 export.
- [x] Descriptive completed variants and observational waiting hypotheses.
- [x] ActivityWatch currentwindow/afkstatus file import with content minimisation.
- [x] Reject malformed ActivityWatch event, timestamp and AFK data types through structured CLI errors before creating outputs.
- [x] Explicit SHA256-gated Mailweft subprocess route; synthetic transport only.
- [x] Synthetic end-to-end and negative tests; exact results in verification.md.
- [x] [Process Intelligence review](../../../conductor/archive/process_intelligence_20261215/index.md) completed locally. Tests cover prior cutoffs, changed source intervals, reviewed gaps, tied completions, alternate endings, XES declarations, typed OCEL paths and explicit usage attribution.

## Remaining execution

- [x] R7 thin Rust4PM type-count receiving adapter using existing pinned CLI; synthetic executable only.
- [~] Native Mailweft/Rust4PM known-answer gate passed on one Mac with fictional input; authenticated release/build provenance and target-device qualification remain open. Earlier Cargo/DNS unavailability is historical.
- [ ] Qualify the Mailweft build provenance and runtime on selected target devices. The earlier macOS fictional binary check is retained.
- [x] Five bounded scalar event attributes roundtrip through the selected Rust4PM XES, XML and SQLite checks. See [verification](verification.md#typed-events-on-18-december-2026).
- [x] Preserve timestamped object observations through the selected XES, XML and SQLite paths. See [typed object checks](verification.md#typed-object-observations-on-19-december-2026).
- [x] Preserve explicit qualified links between additional objects. See [relationship checks](verification.md#object-relationships-on-19-december-2026).
- [x] Reject dropped OCEL JSON fields before export to JSON, XML or SQLite. See [first-import checks](verification.md#ocel-json-field-preservation-on-19-december-2026).
- [x] Check OCEL JSON float conversions that yield whole numbers against their original decimal values and reimport the JSON output. See [numeric checks](verification.md#ocel-json-numeric-import-on-19-december-2026).
- [x] Convert selected logs through the CLI and reject unsupported import losses. See [the 13 format pairs and rejection cases](verification.md#event-log-conversion-on-20-december-2026).
- [ ] Full typed OCEL and XES consumer roundtrips, negative extensions and broader
  standards conformance. Never claim certification from a schema check.
- [x] Explicit right-censored task snapshots; retain cutoff, exclude open-task cases from variants, no fabricated completion.
- [x] Explicit revisioned recording snapshots, reviewed correction history, exact replay and read-only integrity checks.
- [x] Selected-window ActivityWatch loopback GET adapter; synthetic server acceptance only.
- [x] Reviewed semantic steps and additional typed OCEL event-object links; preserve XES selected-case view.
- [x] Reviewed sequence comparison, held missing/censored/tied cases and descriptive variant/wait evidence.
- [~] Bounded selected loopback polling, late-data merge and reviewed temporal candidates implemented; native recording and semantic inference remain unqualified.
- [!] Actual Windows/no-admin ActivityWatch capture qualification: target machine,
  executable policy, app accessibility and permitted data scope are not verified.
- [!] Browser extension/native-host qualification subject to device policy.
- [x] Optional labels from an exact reviewed activity-code map, with abstention on mixed or missing evidence and an explicit reviewer override.
- [x] Compare proposed labels against all decisions from an unlabelled proposal in a selected fictional session. Report rejected candidates separately.
- [x] Compare two reviewed maps on identical episodes and count lost matches, new mismatches and new suggestions on rejected episodes, including when totals hide a regression.
- [ ] Validate semantic task inference on independently labelled sessions from multiple people. The public boundary check measured one person's timing only.
- [~] Process-mining conformance through Rust4PM's alignment API on explicit reviewed ordinary Petri nets; broader model validation and real-workflow acceptance remain open. PR #155 replaced chrono with locked sad-chrono in the bridge. The older statistics CLI dependency review remains open.
- [x] [Check transition and final marking coverage](verification.md#petri-net-coverage-on-19-december-2026) on independently replayed paths. Report held cases separately.
- [ ] Independent root-cause identification and prospective intervention validation;
  descriptive variant comparisons and competing explanations delivered, not causal proof.
- [~] Dapane valuation and the Kairos two-station FIFO adapter each passed a fictional native case. Real usage and prices, calibration and workflow validation remain open.
- [ ] Resolve the user's precise meaning of CES; preserve XES/OCEL names meanwhile.

## Parent-owned capabilities

Local hybrid/GraphRAG retrieval, file-understanding/organisation proposals,
incremental email/calendar collection, mailbox rule suggestions, user-reviewed
command/UI/browser execution and portable coding setup belong to the Workbench
integration and its other modules. Motion exchanges evidence through explicit
files and subprocess contracts. This track does not claim those features complete.
