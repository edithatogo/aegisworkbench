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

The one-repository, four-module Workbench is present on remote `main` at
`5284e42ab03af3b942de91e4ccfab120cd0c5174`, checked on 8 December 2026.
[PR 114](https://github.com/edithatogo/aegisworkbench/pull/114) received R11 at
`487b3eda7d9202eec3db552230309f8c4a55daf1`; that commit is an ancestor of the
checked main, and the tracked tree has no Git submodules. The former statement
that R11 was local-only and main still had a standalone layout is historical.
The CLI-parity implementation remains on a local branch based on the Workbench
Conductor repair; it was not present on that remote main at this check.

The [installed Python package](../pyproject.toml) exposes `aegisarchive`,
`aegisarchive-verify` and `aegisarchive-mcp` with no Python runtime dependencies.
The optional console adapter requires Node and the matching full source layout;
it is not included in the standalone Python wheel. A wheel-distributed adapter
and a source-only distribution are different release choices, not evidence of
function-level parity. Existing provider, licensing, release and rollback
boundaries remain with their owners.

## How to read the comparison

The terminal commands below are JSON requests to
[archive_console.js](../optional/browser_capture/archive_console.js). For
example, `profile {preset}` means `{"command":"profile","preset":"default_polite"}`.
Use `--request` for a single request and `--stdio` for a persistent session;
`start`, live controls and `viewer-*` require `--stdio`. State-dependent
`status`, `assets`, `coverage`, `audit` and `report` must be read from the same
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

The [console fixture](../tests/js/archive_console.test.js) passed 12 tests on
CPython 3.15.2 and Node 24.22.3 on 8 December 2026. Its wizard comparison runs
the GUI save function for one valid multi-tier profile. Other CLI fixtures and
the browser tests listed below are separate evidence unless a row says
otherwise. A first robots-policy fixture run timed out before later isolated
and full runs passed; its cause was not established. Browser tests were not
rerun for this inventory.

## Capture page: navigation and profile controls

| GUI control or input | Terminal request, validation and result | Status and evidence |
| --- | --- | --- |
| Viewer and reports links (`viewer.html`, `reports.html`) | Use `viewer-open {archive}` in `--stdio`, or `coverage-report {receipt}`; page switching itself has no terminal state. | Presentation; the actions are compared below. |
| Guide open, close and Got It (`openHelpModal`, `closeModal`) | `help {topic:"guide"}` returns the GUI's four guide sections; `help` without a topic lists commands. | Local: a fixture compares the returned text with the actual GUI. Closing the modal is presentation state; the guide's platform and performance claims are not acceptance evidence. |
| Theme toggle (`themeBtn`, `toggleTheme`) | No terminal theme setting; the GUI toggles the document attribute for the current page. | Presentation: it changes neither stored preferences nor capture behavior. Terminal clients control their own display. |
| Preset selector and custom JSON file input (`profileSelect`, `profileFileInput`, `onProfileSelected`, `handleCustomProfileUpload`) | `profiles` returns preset names. `profile {preset}` or `profile {profile_path}` returns a profile; inline `profile` is also accepted. `profile-validate` runs schema and crawler checks. Multiple sources are rejected. The GUI file loader checks JSON and `target.allowed_domains`; the CLI validation is stricter. | Partial: both can select a profile, but validation and retained state differ. The CLI passes the chosen profile on later requests rather than maintaining a GUI-style active selection. Local profile fixtures. |
| Launcher `?profile=` hand-off | GUI accepts a bundled ID or same-origin profile URL. CLI accepts a preset, inline object or local `profile_path`; no same-origin URL input is documented. | Partial; no URL-loading equivalence is established. |
| Quick capture address (`simpleTarget`) | `profile-create`, `profile-validate`, `start` or `capture` accepts `target` as an HTTP(S) URL without credentials. It cannot be combined with explicit `allowed_domains` or `seeds`. | Partial: a direct fictional-profile comparison confirmed that the CLI clears `domain_aliases` and `sitemap_seeds` while the GUI quick-target assignment retains them. Compare effective scope before calling them equivalent. |
| Acquisition route and robots policy selectors (`captureRoute`, `robotsPolicy`) | `start` or `capture` accepts `route` (`native` or `browser`) and `robots_policy` (`respect` or `ignore_authorised`). Invalid routes are rejected; the CLI rejects explicit authentication profiles on the browser route. The override is an operator assertion of authority. | Local: route, robots and CORS fixture cases exist. GUI and CLI route behavior has not been compared end to end on the same fixture. |
| Configure Profile, name, domains and seeds (`openProfileWizard`, `wizProfileName`, `wizDomains`, `wizSeeds`) | `profile-create` or `profile-validate` accepts `name`, `allowed_domains` and `seeds`; domains and seeds are arrays. A supplied `seeds` replaces all seed tiers with the core tier, matching the GUI wizard's valid multi-tier fixture. | Partial: the GUI edits the active in-memory profile; the CLI returns a validated profile or creates a new file. GUI required-field handling and CLI schema/scope validation are not identical. |
| Wizard minimum delay, maximum delay, requests per minute and blacklist (`wizMinDelay`, `wizMaxDelay`, `wizMaxRpm`, `wizBlacklist`) | The same commands accept `min_delay_ms`, `max_delay_ms`, `max_requests_per_minute` and `path_blacklist_regex`; the CLI checks schema, delay ordering and supported matcher syntax. `max_pages` and `max_depth` are additional CLI fields. | Partial: local fixtures cover valid wizard values and CLI negative cases; GUI and CLI invalid-input behavior has not been shown equivalent. |
| Apply, cancel or close the profile wizard (`profileForm`, `saveProfileWizard`, `closeModal`) | Apply updates the GUI active profile; cancel/close discards unsaved form edits. `profile-create` only changes state when sent and returns the profile or writes a fresh `output`; the caller must supply it to a later capture. | Partial: comparable result is available, but there is no persistent CLI active-profile selection. Opening or closing the unsubmitted modal is presentation state. |

## Capture page: lifecycle, monitoring and outputs

| GUI control or result | Terminal request, validation and result | Status and evidence |
| --- | --- | --- |
| Start a new capture and confirmation (`btnStart`, `startHarvest`) | `start` starts asynchronously in `--stdio`; `capture` waits. Fields include a profile source, `target`, `route` and `robots_policy`. Sending the request is explicit batch consent; omitting it has no effect. GUI presents a confirmation dialog. | Partial: local fixtures cover capture and refusal; consent is expressed differently. A direct constructor comparison confirmed that CLI forces `respect_retry_after` and `adaptive_ewma_backoff` true while the GUI client passes the selected profile. Server-side behavior was not compared; retain server preservation. |
| Pause and resume (`btnPause`, `togglePause`) | `pause` requires an active crawler; `resume` requires a paused crawler. Both return session `state` and progress. | Local: the console checkpoint fixture pauses and resumes an in-flight fictional capture. |
| Stop and finalize (`btnStop`, `stopHarvest`) | `stop` waits for the current capture to settle and returns final state and storage receipt; `quit` also ends `--stdio`. EOF finalizes an active run. | Local: a fixture checks an incomplete saved prefix. GUI stop initiates finalization asynchronously. |
| Recover previous local session (`btnRecoverNative`, `recoverNativeSession`) | `recover` requires a station and refuses while this CLI owns an active capture; it returns the station recovery result. | Local: abandoned-session and active-owner refusal fixtures. Use an owned station. |
| Select and resume a saved capture (`resumeArchive`, `resumeFromCheckpoint`) | `discover` returns resumable archive IDs, generations, profile fingerprints and frontier counts. `start` or `capture` accepts `archive_id`, `generation`, the same profile and `route`; mismatches are rejected. | Partial: local fixture verifies a checkpoint and rejects a different generation. The GUI can restore matching private `resume-settings.json`; the CLI requires the caller to provide the profile and route. Credentials are not stored in checkpoints. |
| Hide resume prompt (`discardCheckpoint`) | GUI clears its pending selection and hides the banner without deleting saved bytes. CLI has no pending selection or banner; do not send a resume request. | Presentation: neither omitting a request nor using `discover` changes or deletes an archive. |
| Debug button and debug status (`btnDebug`, `enableDebug`) | `debug-start` and `debug-status` call station debug operations and return station results; a native fixture observes saved station events. | Partial: the GUI also uses `DebugRecorder` to send progressive client events, reports gaps and pauses or blocks capture on debug delivery/storage failures. The adapter does not wire that recorder into its crawler. Compare events and failure behavior before claiming parity. |
| Live telemetry, activity and captured-assets table | `status` returns state, processing, progress, receipt and diagnostic path; `assets` returns discovered document rows. Both operate on the current session. | Partial: useful data is available, but the GUI activity stream and exact displayed messages are not a CLI event stream. The GUI asset link opens its URL in a browser; `assets` returns metadata and does not perform that action. |
| Coverage (`btnCoverage`, `showCoverage`) | `coverage` returns live or final coverage and resource outcomes, including counts. | Local: final coverage is checked by the capture fixture; output presentation differs. |
| Show saved WARC/CDX location or download raw fallback (`btnExportWarc`, `exportWarc`) | `status`, `wait` or `capture` returns receipt paths. In the same `--stdio` capture session, `archive-export {kind,output}` streams a saved WARC/CDX or its in-memory fallback to a fresh absolute path and checks its recorded size and SHA-256. | Local: station capture normally uses a USB streamer and verified receipt. Fixtures exercise receipt-backed terminal export and the no-receipt in-memory result, plus overwrite and tamper refusal. The fallback fixture calls the command handler with fictional blobs; it is not evidence that the normal station path lacks a receipt. |
| Export audit CSV (`btnExportCsv`, `exportAuditCsv`) | `audit` returns `csv`, or writes a new absolute `output`. | Partial: CLI CSV quotes and escapes fields, protects spreadsheet formulas and uses CRLF; GUI serialization differs. In a direct synthetic-ledger comparison, a quoted comma in a MIME field produced nine parsed GUI columns and eight CLI columns. This was not a live capture. Keep the CLI protections while reconciling serialization. The GUI button is disabled before final results; CLI can return a header-only CSV earlier. |
| Copy diagnostic summary (`copyDiagnosticSummary`) | `status`, `debug-status` and `report` expose related fields as JSON. | Gap for the exact combined GUI state, outcome, checkpoint and debug text or clipboard action. JSON output can be copied by the caller; it is not the same summary. |
| Open diagnostic report, close it, download JSON (`btnReport`, `openReportModal`, `downloadReportJSON`, `closeModal`) | `report` returns the current report and saved diagnostic path; `report {output}` writes a fresh JSON copy and rejects absent reports. | Partial: local fixtures cover successful export and no-overwrite cases. Without `output`, a pre-report request returns an empty result object; the GUI report button is disabled until a report exists. Modal state is presentation. |

## Offline viewer

| GUI control or input | Terminal request, validation and result | Status and evidence |
| --- | --- | --- |
| Return to harvester | No terminal page switch; capture and viewer commands share the protocol. | Presentation. |
| Open WARC button, file input and drop zone (`warcFileInput`, `handleWarcFileSelect`, `handleWarcDrop`) | `viewer-open {archive}` opens `.warc` or `.warc.gz` in `--stdio`, rejects parser warnings, and selects the first HTML record or first available record. The one-shot `index {archive}` is also available. | Partial: local fixtures cover open, invalid archive and selection. GUI alerts and changes its displayed empty state on a failed load; CLI retains its previous viewer. |
| Filter URLs (`urlFilterInput`, `filterUrls`) | `viewer-list {query}` returns matching record metadata; query is text, trimmed and case-insensitive. | Local viewer fixture. |
| Select a generated URL row (`li.onclick`, `selectUrl`) | `viewer-select {url}` selects an exact saved URL; `viewer-current` returns selected URL, status, MIME, byte count and history availability. An absent URL is rejected. | Partial: selection has a local fixture. GUI renders an inert HTML/image preview; CLI returns metadata and can download bytes, not an inline visual preview. |
| Follow a link in a rendered record | `viewer-follow {target}` uses the current record as base, returns captured or missing navigation state and never fetches a missing live target. | Partial: both use the shared resolver and the CLI fixture checks a fragment. The GUI uses the resolved target with its fragment for selection and browser history; the CLI selects the fragment-free lookup and returns the full target separately. Compare displayed and history behavior. |
| Back and forward (`history.back`, `history.forward`) | `viewer-back` and `viewer-forward` move through current `--stdio` history; attempting to move past an end is rejected. | Partial: local fixture covers CLI history. GUI uses browser history; CLI history is session-local and capped at 1,000 entries. |
| Download record (`openCurrentInNewTab`) | `viewer-download {output}` writes the exact selected body to a fresh path; `record {archive,url,output}` is a one-shot alternative. Missing or unresolved records are rejected. | Local fixture compares saved bytes and rejects overwrite. GUI uses its browser download surface. |

## Reports and rule preview

| GUI control or input | Terminal request, validation and result | Status and evidence |
| --- | --- | --- |
| Coverage receipt file (`receiptFile`) or `?receipt=` and `sha256` | `coverage-report {receipt,sha256}` reads a local regular UTF-8 JSON file of at most 16 MiB, validates it with the shared report builder and optionally checks its exact digest. It returns reconciled report data. | Partial: local fixture checks receipt identity and mismatch. The GUI also accepts a same-origin receipt URL; the CLI request takes a local path. |
| Export reconciled JSON report (`exportReport`) | `coverage-report {receipt,sha256,output}` writes a new report and returns the path and receipt digest. | Local report fixture; the GUI uses a browser download. |
| Graph filter and JSON/SVG export (`graphFilter`, `exportGraphJson`, `exportGraphSvg`) | `link-graph {receipt,sha256,filter,format,output}` accepts `all`, `internal` or `external`, and `json` or `svg`; scope filters require recorded hosts. Without `output`, it returns data. | Local fixture checks both scope filters, inert SVG output and overwrite refusal. |
| Allowed hosts, rule JSON, candidate JSON and Preview (`hostsInput`, `rulesInput`, `candidatesInput`, `previewButton`) | `preview-rules {allowed_hosts,rules,resources}` returns per-resource decisions without fetching sources. Shared validation limits resources, hosts, rules and matcher values. | Partial: local fixture checks decisions. The GUI additionally checks its raw rules text is at most 262,144 characters before parsing; no equivalent raw-text check is exposed by the CLI. |

## Isolated replay and station status

| GUI control or input | Terminal request, validation and result | Status and evidence |
| --- | --- | --- |
| Replay landing link to viewer | `viewer-open {archive}` selects the archive in `--stdio`; the landing-page link is GUI navigation. | Presentation plus the viewer actions above. |
| Isolated replay page selector and archived links (`pages`, replay-frame anchors) | `python -B -m cli.replay_serve ARCHIVE` starts a private loopback replay server for a saved `.warc` or `.warc.gz`; `viewer-list`, `viewer-select` and `viewer-follow` provide terminal record navigation. | Partial: the GUI uses an isolated service worker and inert rendered page; terminal metadata/navigation is not the same visual replay. Browser and CLI fixtures exist separately. |
| Stop isolated replay (`stop`) | The GUI clears displayed content, asks the replay server to stop and unregisters its worker. The terminal server may be stopped with Ctrl+C. | Partial: process termination is available, but it is not demonstrated to perform the GUI's cross-tab clearing and worker-unregistration sequence. |
| Browser-provided audio/video controls in a replayed record | `viewer-download {output}` or `record {archive,url,output}` saves the record bytes. | Partial: no terminal media playback controls are provided. |
| Station status page | `station-status` requires a local station and returns its JSON or `station_unavailable`. The GUI renders the same endpoint or an unavailable message. | Local station-status fixture; formatting differs. |

## Evidence and remaining acceptance

The local console fixture is linked above. Separate GUI fixtures cover capture
and debug behavior in [capture.spec.js](../tests/browser/capture.spec.js),
reports and rule preview in [crawl_controls.spec.js](../tests/browser/crawl_controls.spec.js),
viewer/reload behavior in [mirroring_acceptance.spec.js](../tests/browser/mirroring_acceptance.spec.js),
and worker isolation in [isolated_worker_replay.spec.js](../tests/browser/isolated_worker_replay.spec.js).
Their presence is not a same-input GUI/CLI comparison or a new hosted receipt.

The nearest functional follow-ups are the debug recorder and failure behavior,
quick-target and profile-policy differences, audit serialization and the exact
diagnostic summary. Resolve remaining presentation classifications and
distribution scope explicitly. Then compare GUI and CLI on
shared fictional cases, run the applicable existing hosted and target-device
checks for the receiving revision, and update the open
[receiving track](../conductor/tracks/consolidation_cli_parity_20261129/plan.md).
Search, indexing, WARC.gz/CDXJ/WACZ export and document-lifecycle APIs are
separate terminal or library surfaces; they do not turn an absent GUI control
into a demonstrated GUI/CLI pair.
