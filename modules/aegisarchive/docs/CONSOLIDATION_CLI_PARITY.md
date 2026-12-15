# Archive GUI to CLI action inventory

This is a source and local-fixture comparison, not an acceptance claim for every
GUI action. The initial reconciliation inspected Workbench commit
`9fc883b44304e79c3713e3eab7ed62ed5cd362fc`; subsequent local closure checkpoints
update affected rows below. The earlier map is preserved in Git:
`git show d773d25:modules/aegisarchive/docs/CONSOLIDATION_CLI_PARITY.md`.

The inspected surfaces are [capture](../web/index.html), [viewer](../web/viewer.html),
[reports and rule preview](../web/reports.html), [station status](../web/status.html),
[replay landing](../web/replay.html), and [isolated replay](../web/replay/index.html)
with its [client](../web/replay/app.js). The inventory includes visible controls,
hidden file inputs, generated record and asset links, archive links in replay,
and browser-provided media controls. Passive labels, output tables and status
messages are covered with the actions that produce them. A source cross-check
matched all 37 static interactive element IDs to the rows below; controls
without IDs and generated controls were checked by their handlers.

## Current repository and distribution

The four Workbench modules share one repository. On 15 December 2026,
remote `main` was `c6a4a563287274d51e868e905fc98005ee3ce830`.
[PR 114](https://github.com/edithatogo/aegisworkbench/pull/114) received R11 at
`487b3eda7d9202eec3db552230309f8c4a55daf1`; that commit is an ancestor of the
checked main, and the tracked tree has no Git submodules. The former statement
that R11 was local-only and main still had a standalone layout is historical.
[PR 145](https://github.com/edithatogo/aegisworkbench/pull/145) merged the
console changes at `7d9c3c2`. [PR 146](https://github.com/edithatogo/aegisworkbench/pull/146)
integrated the six Workbench branches at `c6a4a56`.

The chosen [Python package](../pyproject.toml) includes the console adapter,
its required project-owned JavaScript and profile data, with installed
`aegisarchive-console` and headless `aegisarchive-station` entry points. The
console requires separately installed Node 24 or later; there are no Python
runtime dependencies. A clean local wheel installation and a moved environment
using its relocated Python module entry points are tested. Generated executable
scripts retain the environment's original interpreter path. This local package
result does not establish a published release, hosted or other platform
acceptance. Existing provider, licensing, release and rollback boundaries remain
with their owners.

## How to read the comparison

The terminal commands below are JSON requests to
[archive_console.js](../optional/browser_capture/archive_console.js). For
example, `profile {preset}` means `{"command":"profile","preset":"default_polite"}`.
Use `--request` for a single request and `--stdio` for a persistent session;
`start`, live controls and `viewer-*` require `--stdio`. State-dependent
`status`, `assets`, `activity`, `coverage`, `audit` and `report` must be read from the same
session as the capture. `capture` may run as a one-shot request and returns its
final state and, when available, its receipt. A local station requires a numeric
loopback `--station` origin.
Replies are `ok` plus `result`, or an `error` code and message; an optional string
`id` is echoed. A failed one-shot command exits 1; an incomplete capture can
still exit 0, so inspect `result.state`. Invalid CLI arguments exit 64. Output
files require an absolute fresh path outside application source; they do not
overwrite existing files.

- **Local**: a terminal operation exists and its stated behavior has local
  fixture evidence. This does not imply a same-fixture GUI/CLI comparison or
  hosted/device acceptance.
- **Partial**: a related command exists, but a specific difference or missing
  comparison remains.
- **Presentation**: the control changes GUI presentation. The table records
  the terminal disposition; this is not an automatic acceptance of exclusion.
- **Gap**: no equivalent command was found in the inspected terminal surface.

The original [console fixture](../tests/js/archive_console.test.js) ran on
CPython 3.15.2 and Node 24.22.3. Its wizard comparison runs
the GUI save function for one valid multi-tier profile. Other CLI fixtures and
the browser tests listed below are separate evidence unless a row says
otherwise. A first robots-policy fixture run timed out before later isolated
and full runs passed; its cause was not established. See the hosted results below for the later receiving revision.

## Capture page: navigation and profile controls

| GUI control or input | Terminal request, validation and result | Status and evidence |
| --- | --- | --- |
| Viewer and reports links (`viewer.html`, `reports.html`) | Use `viewer-open {archive}` in `--stdio`, or `coverage-report {receipt}`; page switching itself has no terminal state. | Presentation; the actions are compared below. |
| Guide open, close and Got It (`openHelpModal`, `closeModal`) | `help {topic:"guide"}` returns the GUI's four guide sections; `help` without a topic lists commands. | Local: a fixture compares the returned text with the actual GUI. Closing the modal is presentation state; the guide's platform and performance claims are not acceptance evidence. |
| Theme toggle (`themeBtn`, `toggleTheme`) | No terminal theme setting; the GUI toggles the document attribute for the current page. | Presentation: it changes neither stored preferences nor capture behavior. Terminal clients control their own display. |
| Preset selector and custom JSON file input (`profileSelect`, `profileFileInput`, `onProfileSelected`, `handleCustomProfileUpload`) | `profiles` lists presets; `profile-select` validates and retains a preset, inline profile, `profile_path` or station `profile_url` during `--stdio`. `profile` returns it and an explicit source overrides it for that request. | Local: fixtures check selection, override and rejection without replacing the selected profile. The CLI deliberately applies schema and crawler checks before selection; the GUI import checks JSON and `target.allowed_domains` earlier and validates more during capture. |
| Launcher `?profile=` hand-off | GUI accepts a bundled ID or same-origin profile URL. CLI accepts `preset` or `profile_url` on the selected station. | Local: same-origin profile loading, off-origin and redirect rejection, and the 1 MiB response bound are tested. |
| Quick capture address (`simpleTarget`) | `profile-create`, `profile-validate`, `start` or `capture` accepts `target` as an HTTP(S) URL without credentials. It cannot be combined with explicit `allowed_domains` or `seeds`. | Local: a paired source-function fixture verifies that both interfaces clear `domain_aliases` and `sitemap_seeds`, and reject non-HTTP or credential-bearing quick targets before acquisition. |
| Acquisition route and robots policy selectors (`captureRoute`, `robotsPolicy`) | `start` or `capture` accepts `route` (`native` or `browser`) and `robots_policy` (`respect` or `ignore_authorised`). Invalid routes are rejected; the CLI rejects explicit authentication profiles on the browser route. The override is an operator assertion of authority. | The paired fixture compares the default native route with `respect`. Separate console tests cover `browser`, CORS and the authorised override. Omitting `route` on a new capture selects `native`. A null route fails before station access. |
| Configure Profile, name, domains and seeds (`openProfileWizard`, `wizProfileName`, `wizDomains`, `wizSeeds`) | `profile-select`, `profile-create` or `profile-validate` accepts `name`, `allowed_domains` and `seeds`; domains and seeds are arrays. A supplied `seeds` replaces all seed tiers with the core tier, matching the GUI wizard's valid multi-tier fixture. | Local: the wizard fixture compares valid values. CLI selection applies schema and scope validation before retaining edits; GUI required-field handling is not identical. |
| Wizard minimum delay, maximum delay, requests per minute and blacklist (`wizMinDelay`, `wizMaxDelay`, `wizMaxRpm`, `wizBlacklist`) | The same commands accept `min_delay_ms`, `max_delay_ms`, `max_requests_per_minute` and `path_blacklist_regex`; the CLI checks schema, delay ordering and supported matcher syntax. `max_pages` and `max_depth` are additional CLI fields. | Local: fixtures cover valid wizard values and CLI negative cases. Invalid-input timing differs because the CLI validates before retaining the profile; it does not weaken schema or scope checks to match the GUI. |
| Apply, cancel or close the profile wizard (`profileForm`, `saveProfileWizard`, `closeModal`) | `profile-select` applies a validated profile in the current session; `profile-create` returns a profile or writes a fresh `output`. Omit a request to discard unsubmitted edits. | Local: selection is retained until the session ends. Opening and closing an unsubmitted modal are presentation state. |

## Capture page: lifecycle, monitoring and outputs

| GUI control or result | Terminal request, validation and result | Status and evidence |
| --- | --- | --- |
| Start a new capture and confirmation (`btnStart`, `startHarvest`) | `start` starts asynchronously in `--stdio`; `capture` waits. Fields include a profile source, `target`, `route` and `robots_policy`. Sending the request is explicit batch consent; omitting it has no effect. GUI presents a confirmation dialog. | Local: capture and refusal fixtures exist. A paired source-function fixture verifies both client crawlers enforce `respect_retry_after` and `adaptive_ewma_backoff` while leaving checkpoint profile identity unchanged. Native/server and browser acceptance remain separate. |
| Pause and resume (`btnPause`, `togglePause`) | `pause` requires an active crawler; `resume` requires a paused crawler. Both return session `state` and progress. | Local: the console checkpoint fixture pauses and resumes an in-flight fictional capture. |
| Stop and finalize (`btnStop`, `stopHarvest`) | `stop` waits for the current capture to settle and returns final state and storage receipt; `quit` also ends `--stdio`. EOF finalizes an active run. | Local: a fixture checks an incomplete saved prefix. GUI stop initiates finalization asynchronously. |
| Recover previous local session (`btnRecoverNative`, `recoverNativeSession`) | `recover` requires a station and refuses while this CLI owns an active capture; it returns the station recovery result. | Local: abandoned-session and active-owner refusal fixtures. Use an owned station. |
| Select and resume a saved capture (`resumeArchive`, `resumeFromCheckpoint`) | `discover` returns IDs, generations, profile fingerprints and frontier counts. Supply both `archive_id` and `generation` to `start` or `capture`. An incomplete pair fails before station access. Supply the matching profile and route or use `restore_settings: true` to read private station settings. | Local: a fictional checkpoint resumes from station settings; wrong generation, route, profile fingerprint and conflicting edits are rejected before reopening. Current authentication may be supplied separately, and credentials are not stored in checkpoints. |
| Hide resume prompt (`discardCheckpoint`) | GUI clears its pending selection and hides the banner without deleting saved bytes. CLI has no pending selection or banner; do not send a resume request. | Presentation: neither omitting a request nor using `discover` changes or deletes an archive. |
| Debug button and debug status (`btnDebug`, `enableDebug`) | `debug-start` attaches the existing `DebugRecorder`; `debug-status` returns station and terminal-client state. A declared terminal origin distinguishes its client events from GUI events, but is not an identity attestation. | Local: a fictional station fixture records terminal events and pauses/resumes around an injected delivery failure; focused fixtures also cover activation failure, permanent storage failure and acknowledged recovery of the same batch. Browser, hosted and target-device acceptance remain separate. |
| Live telemetry, activity and captured-assets table | `status` returns state, processing, progress, receipt and diagnostic path; `activity` returns the crawler's messages with an incremental sequence and explicit loss count; `assets` returns discovered document rows. | Local: a fictional capture checks start and resume messages, and a bounded-buffer fixture checks overflow. The GUI asset link opens its URL in a browser; terminal output supplies the URL for the user's chosen application. |
| Coverage (`btnCoverage`, `showCoverage`) | `coverage` returns live or final coverage and resource outcomes, including counts. | Local: final coverage is checked by the capture fixture; output presentation differs. |
| Show saved WARC/CDX location or download raw fallback (`btnExportWarc`, `exportWarc`) | `status`, `wait` or `capture` returns receipt paths. In the same `--stdio` capture session, `archive-export {kind,output}` streams a saved WARC/CDX or its in-memory fallback to a fresh absolute path and checks its recorded size and SHA-256. | Local: station capture normally uses a USB streamer and verified receipt. Fixtures exercise receipt-backed terminal export and the no-receipt in-memory result, plus overwrite and tamper refusal. The fallback fixture calls the command handler with fictional blobs; it is not evidence that the normal station path lacks a receipt. |
| Export audit CSV (`btnExportCsv`, `exportAuditCsv`) | `audit` returns `csv`, or writes a new absolute `output`. | Local: GUI and CLI now call the same serializer, including quoted-field escaping, spreadsheet-formula protection and CRLF. A paired synthetic fixture checks identical output for the quoted-comma reproducer. The GUI button is disabled before final results; CLI can return a header-only CSV earlier. |
| Copy diagnostic summary (`copyDiagnosticSummary`) | `summary` returns capture state, outcome, coverage counts, checkpoint and debug state, including a text representation. | Local: a focused fixture checks failed-debug and checkpoint fields. The wording differs from the GUI and the terminal returns text for the caller to copy; it does not mutate the system clipboard. |
| Open diagnostic report, close it, download JSON (`btnReport`, `openReportModal`, `downloadReportJSON`, `closeModal`) | `report` returns the current report and saved diagnostic path, or an explicit no-report message; `report {output}` writes a fresh JSON copy and rejects absent reports. | Local: fixtures cover absence, successful export and no-overwrite cases. Modal state is presentation. |

## Offline viewer

| GUI control or input | Terminal request, validation and result | Status and evidence |
| --- | --- | --- |
| Return to harvester | No terminal page switch; capture and viewer commands share the protocol. | Presentation. |
| Open WARC button, file input and drop zone (`warcFileInput`, `handleWarcFileSelect`, `handleWarcDrop`) | `viewer-open {archive}` opens `.warc` or `.warc.gz` in `--stdio`, rejects parser warnings, and selects the first HTML record or first available record. The one-shot `index {archive}` is also available. | Local: fixtures cover open, invalid archive and selection. On failure the GUI changes its visible empty state while the CLI retains the previous viewer; neither changes the archive. |
| Filter URLs (`urlFilterInput`, `filterUrls`) | `viewer-list {query}` returns matching record metadata; query is text, trimmed and case-insensitive. | Local viewer fixture. |
| Select a generated URL row (`li.onclick`, `selectUrl`) | `viewer-select {url}` selects an exact saved URL; `viewer-current` returns URL, status, MIME, byte count and history availability. An absent URL is rejected. | Local selection fixture. Visual HTML and image rendering is a browser presentation; CLI exposes metadata and exact bytes, or the separate isolated replay server can render them. |
| Follow a link in a rendered record | `viewer-follow {target}` uses the current record as base, returns captured or missing navigation state and never fetches a missing live target. `active_url` preserves the fragment. | Local: shared resolver and viewer fixtures cover the captured fragment and its restoration through history. |
| Back and forward (`history.back`, `history.forward`) | `viewer-back` and `viewer-forward` move through current `--stdio` history; attempting to move past an end is rejected. | Local viewer fixture; CLI history is session-local and capped at 1,000 entries, whereas GUI history belongs to the browser. |
| Download record (`openCurrentInNewTab`) | `viewer-download {output}` writes the exact selected body to a fresh path; `record {archive,url,output}` is a one-shot alternative. Missing or unresolved records are rejected. | Local fixture compares saved bytes and rejects overwrite. GUI uses its browser download surface. |

## Reports and rule preview

| GUI control or input | Terminal request, validation and result | Status and evidence |
| --- | --- | --- |
| Coverage receipt file (`receiptFile`) or `?receipt=` and `sha256` | `coverage-report {receipt,sha256}` reads a local regular file; `receipt_url` reads from the selected station. Both accept UTF-8 JSON up to 16 MiB, use the shared builder and optionally check the exact digest. | Local: fixtures check station input, receipt identity, mismatch and local-file validation. Station URLs cannot redirect or cross the selected origin. |
| Export reconciled JSON report (`exportReport`) | `coverage-report {receipt,sha256,output}` writes a new report and returns the path and receipt digest. | Local report fixture; the GUI uses a browser download. |
| Graph filter and JSON/SVG export (`graphFilter`, `exportGraphJson`, `exportGraphSvg`) | `link-graph {receipt,sha256,filter,format,output}` accepts `all`, `internal` or `external`, and `json` or `svg`; scope filters require recorded hosts. Without `output`, it returns data. | Local fixture checks both scope filters, inert SVG output and overwrite refusal. |
| Allowed hosts, rule JSON, candidate JSON and Preview (`hostsInput`, `rulesInput`, `candidatesInput`, `previewButton`) | `preview-rules {allowed_hosts,rules,resources}` returns per-resource decisions without fetching sources. Shared validation limits resources, hosts, rules and matcher values. | Local: fixtures check decisions and the 262,144-character bound. The GUI measures raw text; CLI measures serialized JSON, so whitespace affects their exact boundary. |

## Isolated replay and station status

| GUI control or input | Terminal request, validation and result | Status and evidence |
| --- | --- | --- |
| Replay landing link to viewer | `viewer-open {archive}` selects the archive in `--stdio`; the landing-page link is GUI navigation. | Presentation plus the viewer actions above. |
| Isolated replay page selector and archived links (`pages`, replay-frame anchors) | `python -B -m cli.replay_serve ARCHIVE` starts a private loopback replay server for a saved `.warc` or `.warc.gz`; `viewer-list`, `viewer-select` and `viewer-follow` provide terminal record navigation. | Local navigation fixtures; visual rendering belongs to the isolated browser surface. The hosted replay fixture checks the viewer fallback. Separate console fixtures check navigation. |
| Stop isolated replay (`stop`) | The GUI clears displayed content, asks the server to stop and unregisters its worker. After Ctrl+C, active replay tabs detect server loss and invoke the same worker clear and unregister path. | Local: synthetic worker/client tests cover two tabs and server loss; an exact-origin server fixture checks health. Two internal-browser tabs visibly cleared after Ctrl+C, but the inspection interface did not expose worker-registration readback. The hosted replay test checks both tabs and verifies zero worker registrations after server exit. Browser suspension can delay cleanup. |
| Browser-provided audio/video controls in a replayed record | `viewer-download {output}` or `record {archive,url,output}` saves the record bytes for a terminal user's chosen media player. | Presentation: playback controls belong to the chosen player; the fixture verifies extraction, not a particular player's behavior. |
| Station status page | `station-status` requires a local station and returns its JSON or `station_unavailable`. The GUI renders the same endpoint or an unavailable message. | Local station-status fixture; formatting differs. |

## Evidence and remaining acceptance

At `c6a4a56` the [hosted browser suite](https://github.com/edithatogo/aegisworkbench/actions/runs/49436823549)
passed on Linux (17 tests), macOS and Windows (16 each, with the Linux-only
WACZ validator skipped). The [paired scenarios](../tests/browser/gui_cli_parity.spec.js)
compare the same fictional success, HTTP 403, robots exclusion, checkpoint
resume and WARC/CDX exports. These runs predate the local checks for incomplete
checkpoint fields and a null route.

Separate GUI fixtures cover capture
and debug behavior in [capture.spec.js](../tests/browser/capture.spec.js),
reports and rule preview in [crawl_controls.spec.js](../tests/browser/crawl_controls.spec.js),
viewer/reload behavior in [mirroring_acceptance.spec.js](../tests/browser/mirroring_acceptance.spec.js),
and worker isolation in [isolated_worker_replay.spec.js](../tests/browser/isolated_worker_replay.spec.js).
The [receiving track](../conductor/tracks/consolidation_cli_parity_20261129/plan.md)
keeps native Windows browser policy, removable media, sync and provider acceptance open.
Search, indexing, WARC.gz/CDXJ/WACZ export and document-lifecycle APIs are
separate terminal or library surfaces; they do not turn an absent GUI control
into a demonstrated GUI/CLI pair.
