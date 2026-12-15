# Archive console action map

This summary covers the console feature reviewed on 15 December 2026. See the
[command guide](../../../docs/CLI.md), [console tests](../../../tests/js/archive_console.test.js)
and [full GUI inventory](../../../docs/CONSOLIDATION_CLI_PARITY.md) for individual controls.

| GUI action | Terminal route | Local evidence and remaining scope |
| --- | --- | --- |
| Select, load and configure a profile | `profiles`, `profile`, `profile-select`, `profile-create`, `profile-validate` | Profile tests compare the wizard's saved fields and seed-tier replacement with the CLI, and cover invalid input, workbench-local Python and fresh output. `profile-select` retains a validated copy for the current `--stdio` session. |
| Choose native or browser capture and robots policy | `start` or `capture` with `route` and `robots_policy` | Fictional native and browser captures exercise robots decisions, browser CORS restrictions and refusal of browser credentials. A capture request is an explicit operator action. |
| Pause, resume, stop and finalize | `start`, `pause`, `resume`, `suspend`, `stop`, `status`, `wait` | Loopback tests pause an in-flight request, resume, suspend to a checkpoint and finalize an incomplete saved prefix on stop. |
| Find and resume a saved capture | Use `discover`, then `start` or `capture` with both `archive_id` and `generation`. Reuse the profile and route or supply `restore_settings: true`. | The checkpoint test refuses a mismatched generation, reopens the saved archive and verifies completed records without repeating the first page. Both commands reject a partial checkpoint or a null route before station access. |
| Stop an abandoned native session | `recover` | A fixture abandons a paused session, retains its checkpoint, recovers the station and starts a separate capture. Use only on an owned station. |
| Coverage, audit and diagnostics | `coverage`, `assets`, `activity`, `audit`, `report`, `summary`, `debug-start`, `debug-status` | The capture fixture checks counts, CSV, saved diagnostic JSON and new-file-only export. Saved coverage and link-graph commands use the shared report validator. |
| Locate or export WARC/CDX | `status` or `wait` returns receipt paths. Use `archive-export` in the same session with `kind` and a fresh absolute `output`. | Fixtures verify size and SHA-256 for saved and in-memory bytes and reject tampering and overwrite. |
| Read the guide | `help` with `topic: "guide"` | The guide fixture compares all four sections with the GUI. |
| Open, filter, select and navigate saved records | `viewer-open`, `viewer-list`, `viewer-select`, `viewer-follow`, `viewer-back`, `viewer-forward`, `viewer-current`, `viewer-close` | An offline WARC fixture exercises selection, case-insensitive filtering, captured and missing links, history and failed-open recovery. No live fallback is used. |
| Save a selected record | `viewer-download` or `record` with an absolute `output` | The tests compare extracted bytes with the fictional original and refuse overwriting an existing destination. |

The terminal viewer keeps navigation history in its current `--stdio` session.
The GUI's prompt visibility, theme, modal state and operating-system file
dialogs remain presentation state. The wheel includes `aegisarchive-console` and the headless
`aegisarchive-station`. Install Node 24 or later separately. The GUI requires
the source layout. See [installed wheel instructions](../../../docs/CLI.md#installed-wheel)
for relocation.
Local tests do not establish browser accessibility, Windows device policy,
hosted acceptance or complete GUI parity outside the listed actions.
