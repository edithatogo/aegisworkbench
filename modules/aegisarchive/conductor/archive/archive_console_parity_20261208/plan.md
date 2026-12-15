# Archive console parity implementation plan

## Status: COMPLETED

- [x] T1 Support Workbench-local Python and profile wizard fields. *(AC1)*
  - **Files**: `optional/browser_capture/archive_console.js`, `tests/js/archive_console.test.js`, `docs/CLI.md`.
  - **Change**: Detect the repo-local interpreter for the monorepo and expose the existing profile wizard fields through profile creation without changing existing requests. Validate using the existing profile schema and retain new-file-only output.
  - **Verify**: `node --test --test-name-pattern='profile' tests/js/archive_console.test.js` with the repo-local Python 3.15 interpreter.
  - **Done when**: A fictional monorepo resolves its local interpreter and valid profile edits round-trip; invalid edits are rejected.
  - **Do not**: Write into application source during runtime, add runtime dependencies or change station controls.
  - **Evidence**: Two focused regressions failed before the change and passed afterward. The Archive baseline passed 400 Python tests with 12 capability skips, 19 station tests and 107 Node tests on CPython 3.15.2 and Node 24.22.3. The leak, profile required-field and three CLI help checks passed.

- [x] T2 Add persistent viewer actions and explicit diagnostic export. *(AC1)*
  - **Files**: `optional/browser_capture/archive_console.js`, `tests/js/archive_console.test.js`, `docs/CLI.md`.
  - **Change**: Use the existing WARC reader for selected record navigation and fresh-path exports; provide diagnostic report export through the existing command protocol.
  - **Verify**: `node --test --test-name-pattern='viewer|checkpoint' tests/js/archive_console.test.js` with the repo-local Python 3.15 interpreter.
  - **Done when**: Fictional WARC selection, filtering, history and download work, and report export preserves its contents and refuses overwrite.
  - **Do not**: Add another archive reader, execute captured content or weaken integrity checks.
  - **Evidence**: The viewer and checkpoint regressions failed before implementation and passed afterward. The Archive baseline passed 400 Python tests with 12 capability skips, 19 station tests and 108 Node tests on CPython 3.15.2 and Node 24.22.3. The leak and three CLI help checks passed.

- [x] T3 Verify lifecycle and reconcile the action map. *(AC1, AC2, AC3)*
  - **Files**: `tests/js/archive_console.test.js`, `optional/browser_capture/archive_console.js` for a reproduced parity defect, `docs/CLI.md`, this track's `action-map.md` and `index.md`.
  - **Change**: Extend fictional end-to-end coverage for explicit capture routes, recovery and terminal outcomes. Record the current CLI mapping and remaining gaps in this track; the earlier map remains owned by the existing consolidation track.
  - **Verify**: Run `node --test tests/js/archive_console.test.js`, the Archive `scripts/gate.py test` and `scripts/gate.py leak` gates, `cli/test_station_hardening.py`, the three CLI `--help` checks and profile validation.
  - **Done when**: Requested actions have command-level fixture evidence and Archive checks are recorded with the runtime and remaining native or hosted limits.
  - **Do not**: Test real targets, relax gate thresholds, or claim target-device acceptance from local fixtures.
  - **Evidence**: The direct console suite passed all 12 tests. The Archive baseline passed 400 Python tests with 12 capability skips, 19 station tests and 112 Node tests; the leak gate, CLI help, profile and diff checks passed on CPython 3.15.2 and Node 24.22.3. A direct comparison with the GUI wizard reproduced and fixed differing seed-tier replacement. The first run of the new robots-policy fixture timed out; its later isolated run and the complete baseline passed without a timeout increase.

- [x] T4 Verify the committed module and root integration. *(AC3)*
  - **Files**: This track's plan, metadata and evidence; `conductor/backlog.md`, `conductor/tracks.md`, `conductor/lessons.md` and root `conductor/verification.md`.
  - **Change**: Record root cross-module acceptance against the committed module tree and the exact tested revisions, capability skips and rollback.
  - **Verify**: Run `workbench.py verify` and `python -B -m unittest discover -s tests -v` using repo-local Python 3.15 against a clean checkout.
  - **Done when**: The committed module tree and root synthetic acceptance pass; evidence identifies the tested tree and preserves the separate native and hosted gates.
  - **Do not**: Treat synthetic results as target-device qualification.
  - **Evidence**: Clean checkout `3821b578825fa4ef09e8cdfb76a6890d55ec262a`, Archive tree `f71ed9dbd00ea6f594c5d7555c6c96089e3cb017`: `workbench.py verify` reported `ok: true` and all 32 root synthetic tests passed on CPython 3.15.2. The completion commit changes Conductor records only. The implementation rollback base is `4fa24ea87fecb3e65379207f864ff02bd06bbafd`; retain the recorded evidence when preparing a revert.

## Phase: Review Fixes

- [x] Task: Apply review suggestions 86a0106
  - The [review](review.md) covers T1 to T4 at `c6a4a56`. The original implementation spans `4fa24ea..d773d25`.
  - Receiving task T2m fixed partial checkpoint and null route handling in `6864892`. The installed console, recovery and export tests passed. The corrected action map links the full GUI inventory.
  - Workbench verified `9e46102` on Python 3.15.3. The later changes are confined to Conductor. The [receiving contract](../../tracks/consolidation_cli_parity_20261129/plan.md) retains G3 and a fresh source review is required before integration.
