# Archive console action map

This map updates the requested action inventory against the current
[command guide](../../../docs/CLI.md) and fictional tests in
`tests/js/archive_console.test.js`. The earlier consolidation map records its
original inspection and remains with that track's owner.

| GUI action | Terminal route | Local evidence and remaining scope |
| --- | --- | --- |
| Select, load and configure a profile | `profiles`, `profile`, `profile-create`, `profile-validate` | Profile tests compare the wizard's saved fields and seed-tier replacement with the CLI, and cover invalid input, workbench-local Python and fresh output. The original profile is preserved. |
| Choose native or browser capture and robots policy | `start` or `capture` with `route` and `robots_policy` | Fictional native and browser captures exercise robots decisions, browser CORS restrictions and refusal of browser credentials. A capture request is an explicit operator action. |
| Pause, resume, stop and finalize | `start`, `pause`, `resume`, `stop`, `status`, `wait` | Loopback tests pause an in-flight request, resume, suspend to a checkpoint and finalize an incomplete saved prefix on stop. |
| Find and resume a saved capture | `discover`; `start` or `capture` with `archive_id`, `generation` and the same profile and route | The checkpoint test refuses a mismatched generation, reopens the saved archive and verifies completed records without repeating the first page. Discovery lists resumable captures. |
| Stop an abandoned native session | `recover` | A fixture abandons a paused session, retains its checkpoint, recovers the station and starts a separate capture. Use only on an owned station. |
| Coverage, audit and diagnostics | `coverage`, `audit`, `report`, `debug-start`, `debug-status` | The capture fixture checks counts, CSV, saved diagnostic JSON and new-file-only export. Saved coverage and link-graph commands use the shared report validator. |
| Locate a saved archive | `status` or `wait` returns the finalized receipt and WARC/CDX paths | The same receipt supplies the selected archive to offline commands. Recovery discovery describes unfinished archives; it is not a catalogue of every finalized archive. |
| Open, filter, select and navigate saved records | `viewer-open`, `viewer-list`, `viewer-select`, `viewer-follow`, `viewer-back`, `viewer-forward`, `viewer-current`, `viewer-close` | An offline WARC fixture exercises selection, case-insensitive filtering, captured and missing links, history and failed-open recovery. No live fallback is used. |
| Save a selected record | `viewer-download` or `record` with an absolute `output` | The tests compare extracted bytes with the fictional original and refuse overwriting an existing destination. |

The terminal viewer keeps navigation history in its current `--stdio` session.
The GUI's prompt visibility, theme, modal state and operating-system file
dialogs remain presentation state. The optional console adapter requires the
full source layout and Node; it is not included in the standalone Python wheel.
Local tests do not establish browser accessibility, Windows device policy,
hosted acceptance or complete GUI parity outside the listed actions.
