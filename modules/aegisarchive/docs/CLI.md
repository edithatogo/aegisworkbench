# Archive command-line guide

Archive provides two command paths. `cli/aegis_cli.py --profile PROFILE --output-dir DIR` runs a standalone static capture and produces WARC, CDX and coverage. The optional console adapter exposes the web console's capture, recovery and offline record operations using the same crawler, storage and WARC reader.

The console requires Python 3.15.3 or later in the 3.15 series and Node 24 or
later on `PATH`; the local checks used Python 3.15.2 and Node 24.22.3. It uses
Node's built-in modules and opens no browser window. The Python package has no
Python runtime dependencies. Choose one of the installed or source layouts
below, and start your own local station for capture.

### Installed wheel

Install the built wheel into a Python 3.15 environment. The wheel contains the
console adapter, its project-owned JavaScript modules and profile data; it does
not bundle Node. From any working directory, with that environment activated:

```sh
python -m pip install /path/to/aegisarchive-VERSION-py3-none-any.whl
aegisarchive-station --data-root /path/outside/application/data --port 8000
aegisarchive-console --help
aegisarchive-console --request '{"command":"profiles"}'
aegisarchive-console --station http://127.0.0.1:8000 --stdio
```

The installed station is headless and requires an explicit writable data root
outside the installed package tree. It serves optional operator-provided inputs from that
root's `station-inputs` directory on its loopback origin; the wheel does not
include the graphical console. Place an optional `resume-settings.json` there
only when the station should serve it. The portable source-bundle `--verify`
operation is not available on the installed station.

Moving a virtual environment leaves its generated executable scripts with their
original interpreter paths. After moving it, use the relocated interpreter's
module entry points, or recreate the environment to regenerate its scripts:

```sh
/new/environment/bin/python -I -B -m aegisarchive_cli.console_station --data-root /path/outside/application/data --port 8000
/new/environment/bin/python -I -B -m aegisarchive_cli.console_entry --station http://127.0.0.1:8000 --stdio
```

The local relocation check used a macOS environment whose interpreter remained
available after the move. Other platforms and interpreter layouts need their
own qualification.

Maintainers can build a source distribution and then its wheel with `uv build`.
From `modules/aegisarchive` in a Workbench checkout, set `AEGIS_ARCHIVE_TEST_SDIST` and
`AEGIS_ARCHIVE_TEST_WHEEL` to those absolute artifact paths and run
`../../.venv/bin/python -B -m unittest tests.test_console_distribution -v`.
The editable-install check also requires `uv` and its build dependencies to be
available locally. Without the artifact paths the distribution tests report
their missing prerequisite as a skip.

### Source checkout

In a Workbench checkout the adapter finds the root `.venv` when the Archive
module has no local `.venv`. When using an assembled station, run the adapter
from the matching full source release. From `modules/aegisarchive`:

```sh
../../.venv/bin/python -I -B cli/launch.py --no-browser --data-root /path/outside/source/data --port 8000
```

Pass the numeric loopback origin printed by the station. Only run one capture owner per station. The adapter uses the station's fixed bootstrap and token checks.

```sh
node optional/browser_capture/archive_console.js --help
node optional/browser_capture/archive_console.js --request '{"command":"profiles"}'
node optional/browser_capture/archive_console.js --station http://127.0.0.1:8000 --stdio
```

In a standalone Archive checkout use its own `.venv/bin/python`. Use `--python /absolute/path/to/python` when the verified Python 3.15 interpreter is elsewhere. The installed console selects its environment's interpreter unless `--python` is supplied. Offline search and record extraction do not require a station. Output files must be new paths outside the application source or installed package tree.

### Command protocol

`--request` takes one UTF-8 JSON object and waits for its result. `--stdio` reads one JSON object per line and continues to handle the current capture. Each reply has `ok` and echoes an optional string `id`. Success has `result`. Failure has `error.code` and `error.message`. A one-shot invocation exits 1 on a rejected command or failed capture and 64 on invalid CLI arguments. Inspect `result.state` for the exact capture outcome, including `incomplete`. EOF finalizes a running capture.

| Console operation | CLI command and fields |
| --- | --- |
| Choose a profile | `profiles` lists presets. `profile` returns the chosen preset, inline profile, `profile_path` or station `profile_url`. In `--stdio`, `profile-select` validates and retains a profile for subsequent commands. |
| Read the console guide | `help` lists commands. `help` with `topic: "guide"` returns the four sections shown by the GUI; its platform and performance statements are not acceptance evidence. |
| Configure or import a profile | `profile-create` takes a preset, inline `profile`, `profile_path`, or station `profile_url`, plus optional `target`, `name`, `robots_policy`, `max_pages`, `max_depth`, `allowed_domains`, `seeds`, `path_blacklist_regex`, `min_delay_ms`, `max_delay_ms`, `max_requests_per_minute`, and absolute `output`. `profile-validate` applies the repository schema and checks delay ordering. |
| Start capture | `start` launches asynchronously in `--stdio`. `capture` waits for the final state and file receipt. For a new capture, omit `route` to use `native`, or choose `native` or `browser`. An explicit `null` is invalid. |
| Monitor coverage and asset discovery | `status` shows progress and storage receipt. `activity` returns the current capture's messages, optionally after a `since` sequence. `assets` gives discovered document rows. `coverage` gives states and link edges after completion. `wait` waits for terminal state. |
| Pause, resume and stop | `pause` completes the active request before sleeping. `resume` continues the live run. `stop` finalizes the captured prefix. |
| Find and resume a saved capture | `discover` returns archive ID, generation, profile fingerprint and frontier counts. Send both `archive_id` and `generation` with `start` or `capture`. Use the same profile and route or set `restore_settings: true` to load matching station settings. Sending only one checkpoint field returns `invalid_request` before station access. `suspend` safely exits after the latest durable checkpoint. |
| Stop an abandoned capture on the station | `recover` uses the station's existing recovery command. Use it only for a station you own. |
| Open audit and diagnostics | `audit` returns `csv` or writes a new file at absolute `output`. `report` returns final JSON and the saved diagnostic path, or writes a copy to a new absolute `output`. `summary` returns capture, coverage, checkpoint and debug fields plus a text summary. |
| Record progressive debug events | `debug-start` attaches this terminal session to the station journal. `debug-status` reports saved events and this client's pending, failed and terminal state. Client events use a declared `terminal` origin; this label is not an identity attestation. |
| Export a finalized WARC or CDX | In the capture's `--stdio` session, `archive-export` takes `kind` (`warc` or `cdx`) and an absolute `output`. It streams saved receipt-backed bytes, or writes the in-memory fallback, and verifies the recorded size and SHA-256. |
| Inspect station health | `station-status` returns the JSON shown by the station status page. Pass the local station origin. |
| Reconcile a saved coverage receipt | `coverage-report` takes a local `receipt` path or station `receipt_url`, plus optional `sha256` and absolute `output`. It validates the source bytes and returns totals, storage, redirects, duplicates and missing resources. |
| Export a receipt's link graph | `link-graph` takes `receipt` or `receipt_url`, optional `sha256`, `filter` (`all`, `internal`, `external`), `format` (`json` or `svg`) and an optional absolute `output`. The two scope filters require recorded scope hosts. |
| Preview crawl rules locally | `preview-rules` takes a `rules` object, a `resources` array and an `allowed_hosts` array. It returns a decision for each supplied resource, including any metadata needed for a decision. |
| Browse and download saved records | `index` takes `archive` and optional case-insensitive URL `query`. `record` takes `archive`, exact `url` and optional absolute `output`. It returns response metadata and can save the exact resolved body. Persistent `viewer-*` commands add selection and navigation history. |
| Close a CLI run | `quit` finalizes a live capture and ends `--stdio`. |

The default `native` route uses the station's scoped acquisition and supports explicit authentication profiles. The `browser` route is anonymous and checks cross-origin sharing against the station origin. It gates the preflight and the GET through the crawler's politeness engine. Browser-managed sessions require their own authorized profile or browser context. [Fetch Standard](https://fetch.spec.whatwg.org/#http-cors-protocol)

The GUI's theme, open/close modal state and hidden recovery banner are local
presentation state. They do not change a capture or saved archive. Terminal
clients use their own display settings, send a command only when ready, and
omit a resume request to leave a discovered archive untouched.

Sending `start` or `capture` is an explicit request to begin acquisition;
select an authorised target and scope before sending it. Choosing
`robots_policy: "ignore_authorised"` asserts that the operator has authority
for that exception. `recover` stops the previous native session at the
selected station; use it only for a station you control.

When debug recording is active, the console records bounded client events in
the same journal as native events. A delivery failure pauses a running capture;
resume and suspend are refused while a batch remains unacknowledged. A permanent
storage failure blocks resume, while `stop` and `recover` remain available.
The recorder retries only its frozen, sequence-bound batch. `summary.text` can
be copied or piped by the terminal client; the console does not alter the system
clipboard. `report` returns `report: null` and a message before a report exists.

`activity` is available in the capture's `--stdio` session. It retains the last
1,000 crawler messages in memory and resets when a new capture starts. Each
reply includes `latest_sequence` for the next `since` request and `dropped` for
messages older than the retained window. Messages longer than 4,096 characters
are shortened and marked `truncated`. Activity may contain target URLs; it is
not added to the debug journal or saved as a separate log by this command.

For `profile-create`, `allowed_domains` and `seeds` are JSON arrays. Like the
GUI profile wizard, `seeds` replaces the seed tiers with the supplied core tier.
To retain other tiers, provide a complete profile and omit `seeds`. A quick
`target` cannot be combined with explicit domains or seeds. Saving a profile
creates a new file; it does not overwrite the selected profile.
The GUI and CLI reject quick targets containing credentials and clear prior
domain aliases and sitemap seeds when replacing the target. Both client crawlers
enforce Retry-After and adaptive backoff without changing the profile used for
checkpoint identity.

`profile-select` retains a validated copy only for the current `--stdio` session.
Explicit profile sources override it for that request, without changing the
selection. `profile_url` and `receipt_url` require `--station` and must resolve
to its exact loopback origin; redirects and credentials in URLs are rejected.
Profile and saved-settings responses are limited to 1 MiB, and receipt responses
to 16 MiB. These requests do not send cookies or capture credentials.

To restore private station settings, explicitly send `restore_settings: true`
with the discovered `archive_id` and `generation`. The console reads the selected
station's `resume-settings.json`, checks its route and profile fingerprint, and
then uses the existing checkpoint verification before resuming. An explicitly
supplied or selected profile can provide current authentication settings; its
authentication mode and scope must still match the fingerprint. Profile edit
fields cannot be combined with restoration. Restoration does not put settings or
credentials in its response or capture checkpoint; an explicit `profile`
request returns the selected profile's contents.

### Capture and read back without a UI

Supply a profile for an authorized target. These examples use disposable loopback data:

```json
{"id":"1","command":"start","preset":"default_polite","target":"http://127.0.0.1:8090/"}
{"id":"2","command":"status"}
{"id":"3","command":"pause"}
{"id":"4","command":"resume"}
{"id":"5","command":"wait"}
{"id":"6","command":"coverage"}
{"id":"7","command":"archive-export","kind":"warc","output":"/path/outside/source/copy.warc"}
```

Read the receipt's `warc_path` for offline work:

```sh
node optional/browser_capture/archive_console.js --request \
  '{"command":"index","archive":"/path/to/archive.warc","query":"/about"}'
node optional/browser_capture/archive_console.js --request \
  '{"command":"record","archive":"/path/to/archive.warc","url":"http://127.0.0.1:8090/about","output":"/path/to/about.html"}'
```

The reader accepts WARC and record-compressed WARC, resolves revisit bodies and writes captured content as bytes. Use the verifier for integrity checks. An isolated replay server is also available for human review, and CLI clients can use `record` and `index` against the same input.

### Navigate a saved archive

Start `node optional/browser_capture/archive_console.js --stdio` and send one
JSON request per line:

```json
{"command":"viewer-open","archive":"/path/to/archive.warc"}
{"command":"viewer-list","query":"/about"}
{"command":"viewer-select","url":"https://example.test/about"}
{"command":"viewer-follow","target":"../contact"}
{"command":"viewer-back"}
{"command":"viewer-forward"}
{"command":"viewer-current"}
{"command":"viewer-download","output":"/path/outside/source/record.html"}
{"command":"viewer-close"}
{"command":"quit"}
```

The viewer selects the first HTML record, or the first available record. It
follows captured links using the same offline resolver as the GUI and reports
missing links without fetching them. Selection and history last for the current
`--stdio` session, with at most 1,000 entries. `active_url` retains the fragment
even though `selected.url` identifies the saved record. Downloads preserve the
saved bytes and refuse existing files.

### Report from saved evidence

Coverage and graph commands accept the saved coverage JSON from a capture, up to 16 MiB. Both use the same validation and receipt fingerprint as the web report. The optional `sha256` checks the exact receipt bytes. Exports describe what the receipt records. Use the archive verifier to check the underlying archive. File exports require a fresh path. Rule preview limits the serialized `rules` object to 262,144 characters; the GUI applies that limit to its unparsed text, so whitespace can change the boundary.

```sh
node optional/browser_capture/archive_console.js --request \
  '{"command":"coverage-report","receipt":"/path/to/coverage.json"}'
node optional/browser_capture/archive_console.js --request \
  '{"command":"link-graph","receipt":"/path/to/coverage.json","filter":"internal","format":"svg","output":"/path/to/links.svg"}'
node optional/browser_capture/archive_console.js --request \
  '{"command":"preview-rules","rules":{"version":1,"rules":[]},"resources":[{"url":"https://example.test/","kind":"page","depth":0}],"allowed_hosts":["example.test"]}'
```

### Other Archive commands

| Task | Command |
| --- | --- |
| Verify archive integrity and index spans | `.venv/bin/python cli/warc_verify.py ARCHIVE --cdx INDEX` |
| Produce or verify record-compressed WARC, CDXJ and WACZ outputs | `.venv/bin/python -m cli.export_mirror --help` and the [portable export guide](PORTABLE_EXPORTS.md) |
| Index the text of saved WARC files | `.venv/bin/python -m portable.archive_search_intake --help` |
| Search indexed documents | `.venv/bin/python -m portable.document_search --help` |
| Read or update capture job metadata | The [headless job and MCP contract](HEADLESS_JOBS.md) |
| Start and stop isolated replay | Run `.venv/bin/python -m cli.replay_serve ARCHIVE` and read the printed local URL. Send SIGINT to stop the server. Controlled replay tabs check their server and clear the worker and displayed content when they detect its loss. Use `index` and `record` to navigate and extract without a browser. |

Theme, native file dialogs, browser navigation history and OS permission prompts belong to the host presentation surface. Agents can use paths, exact URLs and existing OS permissions through the commands above.

An active replay tab checks its private server every two seconds, with a
five-second request timeout. An unavailable response fails closed and starts
the same cross-tab worker cleanup as the Stop replay button. Browser scheduling
can delay this while a tab is suspended; terminal process exit alone is not
proof that a browser has cleared its content. Local worker/client fixtures and
a manual two-tab internal-browser check cover the visible cleanup. The browser
inspection interface did not expose service-worker registration readback; the
updated automated browser test and target-device acceptance remain open.
