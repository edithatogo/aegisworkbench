# Implementation plan

## Status: IN PROGRESS

- [x] T1 Record current consolidation evidence and the GUI to CLI action map. *(AC1, AC2, AC3)*
  - **Files**: `docs/CONSOLIDATION_CLI_PARITY.md` (new), this track's `index.md`, `spec.md`, `plan.md`, `metadata.json`, `evidence.jsonl` (new), `conductor/index.md` and `conductor/tracks.md` (additive links).
  - **Change**: Publish the current source-based action map and R11 receiving
    decision in the listed new documentation. Append one link to the Conductor
    index and one open registry entry. Preserve existing entries and owners.
  - **Verify**:
    ```bash
    .venv/bin/python scripts/gate.py test
    .venv/bin/python scripts/gate.py leak
    .venv/bin/python cli/test_station_hardening.py
    .venv/bin/python cli/launch.py --help
    .venv/bin/python cli/aegis_cli.py --help
    .venv/bin/python cli/warc_verify.py --help
    git diff --cached --check
    .venv/bin/pre-commit run
    ```
    Expected: all return zero; unchanged fixture skips remain recorded, not
    represented as native/device coverage.
  - **Done when**: AC1/AC2 source links are inspected, only listed docs change,
    and AC3 guards pass with recorded counts and tooling.
  - **Do not**: Edit runtime/workflows, import histories, modify another track,
    change existing backlog statuses, claim full parity or promote providers.

- [ ] T2 Record receiving-owner acceptance of the missing action contracts. *(AC4)*
  - **Files**: This track's map, plan and evidence, plus the runtime, test and
    guide paths explicitly listed in the user-authorised checkpoints below.
  - **Change**: Link actual commands/action tests and exact receiving results
    supplied by the existing migration and product owners. Gaps remain open.
  - **Verify**: Existing owners' actual receiving-head checks and action-level
    test receipts; no substitute synthetic/native claim is acceptable.
  - **Done when**: Every matrix action is matched to a qualified terminal
    operation and the migration owner has completed G3.
  - **Do not**: Take over #108 or active security/privacy/native provider lanes.
  - **8 December local inventory checkpoint**: The user requested a current
    action-by-action reconciliation. The map now identifies 39 grouped actions,
    matches 37 static interactive IDs, and records CLI inputs, checks, outputs,
    direct synthetic comparisons and remaining differences. Twelve console
    tests and 19 station checks passed; unchanged Archive and Workbench baseline
    evidence was reused. This checkpoint does not satisfy T2 or hosted/device
    acceptance. The document edition and review receipts are in the evidence log.
  - **8 December implementation direction**: The user requested closing and
    testing the functional gaps, including archive export and presentation
    dispositions. This chat owns the bounded checkpoints below. T2's receiving
    and platform acceptance remains open until its own conditions are met.
  - [x] T2a Archive export, guide and presentation dispositions.
    - **Files**: `optional/browser_capture/archive_console.js`, `tests/js/archive_console.test.js`, `docs/CLI.md`, `docs/CONSOLIDATION_CLI_PARITY.md`.
    - **Change**: Export receipt-backed or in-memory WARC/CDX bytes to fresh destinations with integrity checks. Expose guide content and record why theme, modal and prompt state are presentation-only.
    - **Verify**: Run focused archive-export and guide fixtures, including no-overwrite, tampered source and in-memory fallback; run the leak gate and station hardening checks.
    - **Done when**: Both byte sources and their failure paths are tested and the GUI-only state has a documented terminal disposition.
    - **Do not**: Overwrite files, load a whole saved archive merely to copy it, or report unverified bytes as saved.
    - **Evidence**: The two new focused fixtures failed before implementation and passed afterward, including a multi-chunk archive, same-size tamper, no-overwrite and source-tree refusal. The full console suite passed 14 tests; 19 station checks and the leak gate passed. GUI guide extraction needed two fixture-normalization corrections before its exact text comparison passed. Native and hosted acceptance remain separate.
  - [x] T2b Align quick-target scope, preservation flags and audit CSV.
    - **Files**: `web/index.html`, `web/lib/audit_csv.js` (new), `optional/browser_capture/archive_console.js`, focused JS tests, `docs/CLI.md`, `docs/CONSOLIDATION_CLI_PARITY.md`.
    - **Change**: Align effective quick-target scope and client preservation defaults; share the protected CSV serializer across both interfaces.
    - **Verify**: Compare actual GUI and CLI functions on synthetic aliases, policy fields and quoted audit values; run focused crawler and CSV fixtures.
    - **Done when**: Matching inputs yield matching safe scope, preservation flags and CSV data without losing guards.
    - **Do not**: Relax Retry-After, adaptive backoff or spreadsheet-formula protections.
    - **Evidence**: Four paired source-function fixtures passed after the original three discrepancies and unsafe-target regression failed before correction. The targeted JS selection passed 45 tests; five web static checks, 19 station checks, inline script parsing and the leak gate passed. GUI/CLI client preservation settings now match without changing the profile used for checkpoint identity.
  - [x] T2c Reconcile progressive debug and diagnostic summaries.
    - **Files**: `optional/browser_capture/archive_console.js`, `web/lib/debug_recorder.js`, `cli/debug_journal.py`, `cli/capture_bridge.py`, their focused tests, `docs/CLI.md`, `docs/CONSOLIDATION_CLI_PARITY.md`.
    - **Change**: Reuse the existing debug recorder for the CLI, retain accurate browser/terminal event provenance and expose current diagnostic summary fields.
    - **Verify**: Exercise successful recording, failed activation and delivery failure with fictional station fixtures.
    - **Done when**: Debug events and failure handling are observable through terminal actions with no silent capture continuation after a recorded delivery failure.
    - **Do not**: Retry ambiguous mutations outside the existing recorder's acknowledged delivery contract.
    - **Evidence**: The new terminal recorder, client-origin and failure fixtures failed before implementation and passed afterward. A loopback station test exercised pause, identical-batch recovery and resume after an injected delivery failure; focused regressions also cover permanent failure, stop, unacknowledged suspend and an overflow notice following a failed delivery. The targeted JS selection passed 29 tests; 38 journal/bridge tests, 19 station checks, compilation and the leak gate passed. A subsequent saved-count summary regression passed after correction.
  - [x] T2d Reconcile profile, viewer and report-input differences.
    - **Files**: `optional/browser_capture/archive_console.js`, `web/index.html` if a shared behavior requires it, focused JS tests, `docs/CLI.md`, `docs/CONSOLIDATION_CLI_PARITY.md`.
    - **Change**: Address remaining functional differences in profile/session, viewer navigation and report inputs; record justified presentation or distribution boundaries.
    - **Verify**: Run focused fictional comparisons and negative cases for changed actions.
    - **Done when**: Each changed action has a command-level fixture and every remaining difference has an explicit disposition.
    - **Do not**: Add a browser engine, weaken input validation or access private settings without an explicit selected station.
    - **Evidence**: Four new comparisons failed before implementation. The expanded selection passed 24 JS tests, including selected-profile retention, same-origin inputs and redirect/size refusal, checkpoint restore and mismatch refusal, fragment history and the rule limit. Nineteen station checks and the leak gate passed. Isolated replay shutdown is handled as a separate checkpoint below.
  - [x] T2f Clear open isolated replay tabs after terminal shutdown.
    - **Files**: `cli/replay_serve.py`, `web/replay/app.js`, `web/replay/worker.js`, focused replay tests, `docs/CLI.md`, `docs/CONSOLIDATION_CLI_PARITY.md`.
    - **Change**: Let controlled replay pages detect loss of their local server and use the existing worker stop/clear path. Preserve the disposable origin and fail-closed behavior.
    - **Verify**: Use synthetic local server and worker/client fixtures for healthy and stopped servers, clearing and unregistering; retain browser acceptance as a separate qualification.
    - **Done when**: Terminal shutdown has a tested cleanup path and remaining browser scheduling limits are documented.
    - **Do not**: Depend on a live external browser, bypass the worker scope, or claim immediate cleanup while a browser has suspended a page.
    - **Evidence**: Worker and local-server health fixtures failed before implementation and passed after it. Ten focused JS replay/navigation tests, seven Python replay/static tests, 19 station checks and the leak gate passed. Two internal-browser tabs subsequently displayed a fictional WARC and visibly cleared after Ctrl+C. The browser inspection interface did not expose registration readback, and the updated automated browser scenario has not been run. Browser suspension can delay cleanup.
  - [x] T2g Expose live capture activity and reconcile empty reports.
    - **Files**: `optional/browser_capture/archive_console.js`, focused JS tests, `docs/CLI.md`, `docs/CONSOLIDATION_CLI_PARITY.md`.
    - **Change**: Expose the crawler's GUI activity messages in the current terminal session with a bounded, explicitly loss-aware buffer; describe an unavailable diagnostic report clearly.
    - **Verify**: Exercise real fictional capture messages, incremental reads, overflow and the no-report case.
    - **Done when**: The activity stream and report absence are available from terminal requests without silently writing sensitive source URLs to a new log.
    - **Do not**: Persist activity beyond the session, weaken debug privacy or treat an empty report as capture success.
    - **Evidence**: The new activity fixture failed before implementation. Twenty-five focused console, parity and debug tests then passed, including actual fictional capture messages, incremental reads, buffer loss and truncation, and explicit report absence. Nineteen station checks, CLI help and the leak gate passed. Activity is session-only and debug journal sanitization is unchanged.
  - [x] T2h Package the installed console and qualify relocation.
    - **Files**: `pyproject.toml`, `MANIFEST.in`, `NOTICE`, the upstream `web/lib/minisearch.LICENSE.txt`, installed-console and headless-station adapters and `capture_bridge.py` in `cli/`, `mcp/server.py`, `optional/browser_capture/archive_console.js`, focused distribution tests, `README.md`, `docs/CLI.md`, `docs/CONSOLIDATION_CLI_PARITY.md`, `conductor/lessons.md`, root `conductor/verification.md`, and this track's plan and evidence.
    - **Change**: Adopt the user's installed-wheel contract: ship the existing Node adapter and required project-owned assets, provide executable entry points, and document the Node prerequisite and supported relocation route.
    - **Verify**: Reproduce the missing installed command; build from clean source, install the wheel into an isolated Python 3.15 environment, run offline and fictional loopback station/capture actions, move the installation and repeat the supported relocated invocation. Check missing Node and package contents.
    - **Done when**: The installed and relocated commands work without the source checkout and their prerequisite and limits are explicit.
    - **Do not**: Add Python runtime dependencies, distribute third-party assets without their upstream notices, edit protected station files, write application source at runtime, or claim hosted/device qualification from local tests.
    - **Evidence**: At `b83079ad730abf992775029b95864c889bb14205`, a clean Git-based sdist and its wheel passed three distribution tests: clean install and fictional WARC/CDX capture/export, editable install, and retained MiniSearch licence. The moved environment repeated profile validation, record lookup and capture through its relocated interpreter. The earlier module baseline passed 404 Python tests with 12 capability skips, 19 station tests and 128 JS tests; changed package and licence behavior was then checked on the committed artifact. All 32 root integration tests and tree verification passed at `b83079a`. See root verification for artifact hashes and limits.
  - [x] T2i Compare fictional GUI and CLI behavior and prepare hosted qualification.
    - **Files**: `tests/browser/playwright.config.js`, `tests/browser/launch_station.cjs`, `tests/browser/gui_cli_parity.spec.js`, `package.json`, this track's plan and evidence.
    - **Change**: Run paired fictional success, denial, robots and checkpoint/export scenarios through both interfaces. Give the hosted browser station an explicit temporary data root outside the source tree.
    - **Verify**: Check the station wrapper and paired test discovery locally, compare the actual interfaces on the current Mac, and run the existing hosted matrix on the committed branch when available.
    - **Done when**: Results identify exact revisions, comparable outcomes, WARC/CDX verification, and any platform or device gaps.
    - **Do not**: Treat hosted runners as target-device acceptance, weaken existing checks, write runtime captures into the source tree, or touch personal capture data.
    - **Local evidence**: At `7696423`, matching loopback GUI/CLI runs agreed on captured, HTTP 403, robots-excluded and resumed resource outcomes and payload hashes. Both recovered WARC/CDX pairs passed integrity verification; nine responses were recovered in each. At that checkpoint the new browser tests had been discovered but not run on a hosted browser. The isolated station wrapper reported an external temporary data root. The Archive gate passed 405 Python tests (15 capability/artifact skips), 19 station checks and 128 JS tests. Hosted and Windows device checks were still open.
    - **Platform evidence**: At `ea1ec52fb0a161bb0b89b7e13ed4143f996c5088`, hosted [browser capture](https://github.com/edithatogo/aegisworkbench/actions/runs/48080903346) and [module acceptance](https://github.com/edithatogo/aegisworkbench/actions/runs/48080903586) passed on Linux, macOS and Windows; [measured macOS/Windows mirroring](https://github.com/edithatogo/aegisworkbench/actions/runs/48080903386) passed. A Windows x64 target passed paired fictional station and terminal scenarios, and the qualification wheel passed clean install, capture/export and relocated entry points there. The GUI was controlled from the internal browser on a Mac through a loopback tunnel; native Windows browser, physical media and real sync acceptance remain open.
    - **Integration boundary**: The user requested integration through the repository checks. The exact-head [offline security run](https://github.com/edithatogo/aegisworkbench/actions/runs/48080903878) failed with `scope_changed`: 108 files scanned, 11 reported and blocking flows, and no matching source/target-bound review. A strict local reproduction at the same revision identified nine prior coordinates and two changed or moved coordinates; this comparison is not a security review. That failure held PR 145 until the renewed review and passing checks recorded below. R11 itself was merged by [PR 114](https://github.com/edithatogo/aegisworkbench/pull/114); receiving acceptance for this parity change and the device limits above remain separate.
  - [x] T2j Repair security findings in parity test helpers.
    - **Files**: `tests/browser/gui_cli_parity.spec.js`, `tests/js/archive_console.test.js`, this track's plan and evidence.
    - **Change**: Serve only fixed fictional fixture bodies and compare guide text without a general tag-stripping expression.
    - **Verify**: Retain the existing GUI/CLI outcome and guide assertions, run focused tests and the hosted browser/security checks.
    - **Done when**: The original findings are resolved and the original behavior remains covered.
    - **Do not**: Suppress alerts or weaken the capture, guide, security or platform checks.
  - [x] T2k Restore the unavailable repository lint check.
    - **Files**: root and Archive `.github/workflows/repository-health.yml`, this track's plan and evidence.
    - **Change**: Replace the inaccessible action with its same-version PyPI release binary, installed with a pinned wheel hash in a repo-local Python environment. Keep `.alint.yml` and untrusted mode unchanged.
    - **Verify**: Confirm release version and source commit, check the existing repository and a synthetic missing-required-file control, and rerun hosted lint and workflow security checks.
    - **Done when**: The original rules run and reject the negative control, with hosted results recorded.
    - **Do not**: Disable the check, broaden exceptions, alter rules or bypass the wheel hash.
  - [x] T2l Repair Windows abandoned-session test cleanup.
    - **Files**: `tests/js/archive_console.test.js`, this track's plan and evidence.
    - **Change**: Wait for the owned fictional station to exit before removing the abandoned-session fixture directory.
    - **Verify**: Reproduce the Windows writer-lock failure, then rerun the exact test and the focused console suite without forced process exit; retain capture and recovery assertions.
    - **Done when**: The fixture exits normally on the Windows target and leaves no owned station process behind.
    - **Do not**: Suppress the failure, retry the mutation, remove another process's lock or weaken the test timeout.
    - **Evidence**: On the user-selected Windows device, the original abandoned-session case produced `EBUSY` and left a test process open; the hosted Windows log subsequently reported the same lock failure before its job timed out. At `909a682`, the corrected target test exited normally, and the complete console file passed 18 tests with one POSIX-only capability skip. No candidate test processes or scratch entries remained. The [Windows module job](https://github.com/edithatogo/aegisworkbench/actions/runs/49436823533) subsequently passed at `c6a4a56`.
  - [x] T2e Verify the committed module and root integration.
    - **Files**: This track's plan, metadata and evidence; `conductor/lessons.md` and root `conductor/verification.md`.
    - **Change**: Record the final local baseline, cross-module acceptance, rollback and remaining native or hosted limits.
    - **Verify**: Run the Archive baseline and leak gate, station checks, module integrity and root synthetic acceptance on the committed source.
    - **Done when**: Local results and exact tested revisions are recorded; receiving and platform gates stay separate.
    - **Do not**: Treat local fixtures as hosted or device acceptance.
    - **Evidence**: At clean checkout `dff2474c3c4974e23256d9c63afe9a5c2b5ed2b1`, Archive passed 402 Python tests (12 capability skips), 19 station tests and 128 JS tests. All 32 root integration tests passed and Workbench tree verification returned `ok: true`. The later completion record changes documentation and Conductor evidence only. See root `conductor/verification.md` for log hashes, manual browser scope and document review.

  - [x] T2m Reject incomplete checkpoint requests and invalid routes before contacting the station. (commit `6864892`)
    - **Files**: `optional/browser_capture/archive_console.js`, `tests/js/archive_console.test.js`, `docs/CLI.md`, `docs/CONSOLIDATION_CLI_PARITY.md`, this track's records and registry entry.
    - **Change**: Validate the request shared by `start` and `capture`. Reconcile hosted evidence for the received revision.
    - **Verify**: Run `node --test tests/js/archive_console.test.js tests/js/gui_cli_parity.test.js`, Archive test and leak gates and Workbench acceptance.
    - **Done when**: Either missing checkpoint field and an explicit null route return `invalid_request` without station traffic. Fresh captures and verified resumes still work.
    - **Do not**: Change fingerprint, route, authentication or G3 acceptance requirements.
    - **Evidence**: The new test failed on a generation-only request before the fix. Both commands now reject partial checkpoints, missing restoration fields and null routes with zero station requests. All 24 focused tests and 129 JavaScript tests passed. At `9e46102`, Workbench verified the committed trees and passed 66 tests with one Windows-only skip. The shared policy requires a new source review before integration.

The [receiving PR](https://github.com/edithatogo/aegisworkbench/pull/145)
records the independent reviews, hosted checks and merge revision. The
15 December policy refresh covers the tested source at `c7862a7`. T2 remains
open for G3, including native Windows browser policy, actual removable-media
and sync behavior and the remaining provider acceptance. Repository integration
alone cannot close the device gate.
