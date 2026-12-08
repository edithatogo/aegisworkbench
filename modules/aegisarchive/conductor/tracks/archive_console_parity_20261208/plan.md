# Archive console parity implementation plan

## Status: IN PROGRESS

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

- [ ] T3 Verify lifecycle and reconcile the action map. *(AC1, AC2, AC3)*
  - **Files**: `tests/js/archive_console.test.js`, `docs/CLI.md`, this track's `action-map.md` and `index.md`, root `conductor/verification.md`.
  - **Change**: Extend fictional end-to-end coverage for explicit capture routes, recovery and terminal outcomes. Record the current CLI mapping and remaining gaps in this track; the earlier map remains owned by the existing consolidation track.
  - **Verify**: Run `node --test tests/js/archive_console.test.js`, the Archive `scripts/gate.py test` and `scripts/gate.py leak` gates, `cli/test_station_hardening.py`, the three CLI `--help` checks, profile validation and the root cross-module acceptance on the committed source.
  - **Done when**: Requested actions have command-level evidence and all applicable checks are recorded with the runtime and remaining native or hosted limits.
  - **Do not**: Test real targets, relax gate thresholds, or claim target-device acceptance from local fixtures.
