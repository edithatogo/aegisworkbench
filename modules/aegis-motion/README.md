# Aegis Motion

Local observation and time-in-motion exchange for Aegis Workbench. This independent
module turns explicitly supplied observations and manual task events into a
reviewable report, case-centric XES and object-centric OCEL 2.0 JSON.

## Run

The runtime uses Python's standard library. Python 3.15.3 is the current
development and test interpreter. Target interpreters must run the same checks
before promotion.

```sh
python motion.py analyse fixtures/synthetic.json --data-root /path/to/user-data --run-id example
python -m unittest discover -s tests -v
```

`--data-root` is the suite-wide writable root, followed by `AEGIS_DATA_ROOT`, then
`~/.aegis-workbench`. Motion writes reports under `<root>/motion/<run-id>` and explicit recording histories under
`<root>/motion-sessions/<session>.sqlite3`. Existing run
directories are never overwritten. Keep the data root outside source/app trees.
The parent dispatcher passes the root explicitly. No installation, service,
desktop hook, browser extension or mailbox connection is performed. The explicit
`collect-activitywatch` and `observe-activitywatch` commands make bounded loopback
GET requests to a selected running server.

For optional cross-platform desktop UI role context without adding dependencies
to Motion's stdlib core, see [examples/collect_xa11y.py](examples/collect_xa11y.py).
It runs externally (via `uv` and `xa11y`), strips element names/values/typed text
by default, and emits `aegis-motion/1` `focus` observations (`source: "xa11y-roles-only"`):

```sh
uv run examples/collect_xa11y.py \
  --output /private/tmp/session.json \
  --provider-exec /path/to/selected-python \
  --expect-provider-sha256 <64-hex-sha256> \
  --actor operator --case session-1 --interval 10 --duration 30
python motion.py analyse /private/tmp/session.json --data-root /private/tmp/aegis-data --run-id xa11y-demo
```

Each completed run contains `events.json`, `report.json`, `events.ocel.json` and
`events.xes`; stdout returns their SHA256 digests and output location. An interrupted
write can leave a partial run directory; only a successful completion receipt
establishes a completed run. Reconcile that directory before retrying with a new ID.

## Input contract and timing

See the invented [synthetic fixture](fixtures/synthetic.json). Version
`aegis-motion/1` accepts at most 8 MiB and 10,000 events. Event IDs are unique;
timestamps must be explicit UTC `Z`, with nondecreasing start times. Unknown
fields, contradictory lifecycles, invalid task/case references and unfinished
tasks fail by default. To analyse an unfinished session, provide a top-level
`snapshot_at` with an explicit UTC `Z` timestamp. Every effective event start
and observation endpoint must be at or before that cutoff. Open tasks retain
`status: right_censored` and their active/paused state at cutoff; elapsed time
is observed only through that horizon. Cases containing open tasks are excluded
from the completed-activity variant counts. This does not establish case-level
completion for other cases. The original event view and report retain the cutoff;
XES/OCEL contain only observed events, without invented completion events. Use
the report alongside these exports for censoring-aware analysis. Without a cutoff,
unfinished tasks still fail; no heartbeat or system clock is treated as completion.
Revisioned sessions preserve successive corrected views. Native continuous recording remains separate work.

Manual events are `task_start`, `task_pause`, `task_resume`, `task_complete` and
`handoff`. An observation has explicit `at` and `until` endpoints and a state:
`active`, `waiting`, `idle`, `unknown` or `focus`. Observations can explicitly bind
to a task; unbound observations describe the actor's interval and may overlap
manually assigned tasks. Source labels are provenance declarations, not trusted
certification that an observation was collected by a particular sensor.

Durations use interval unions. Overlapping sensors do not multiply time. Explicit
unknown intervals take precedence over idle, then waiting, then active; uncovered
time stays unknown. Focus alone supplies no active-time evidence. Paused time is
reported separately. Per-task times can overlap when an actor declares concurrent
tasks; the global total unions active intervals per actor instead of summing those
tasks. Global time across different actors is person-time, not wall-clock time.
This is observation accounting, not a measure of productivity or effort validity.

Corrections name an event, reviewer, reason and complete replacement (or `null` to
exclude it). The original and replacement are retained in the report. Effective
events are revalidated; a correction cannot silently reorder events. Exported
event logs are the corrected view. They should travel with the report and hashes.

Reports include completed-activity variants by the declared case, explicit
handoffs and waiting. When two completions share an instant, Motion lists the
case in `tied_completion_cases` and excludes it from ordered variants. Both
events remain in XES and OCEL. A waiting flag is a hypothesis for review.
The recorded interval alone cannot establish a cause.

## Record, review and compare

Record a cumulative JSON document containing explicit `snapshot_at` and original
ordered events. Use a new session and `--expect-revision none` for its first
snapshot; use the returned SHA-256 as the expected predecessor thereafter.

```sh
python motion.py record /private/initial.json --session study --expect-revision none --data-root /private/aegis-data
python motion.py record /private/next.json --session study --expect-revision PREVIOUS_SHA256 --data-root /private/aegis-data
python motion.py health-session study --data-root /private/aegis-data
python motion.py analyse-session study --expect-revision SELECTED_SHA256 --reference /private/reviewed-reference.json --data-root /private/aegis-data
```

SQLite preserves each canonical snapshot and predecessor in a transaction. Exact
retries are idempotent; conflicting revisions refuse. The original event prefix is
append-only; change earlier observations through reviewed corrections. Start a
separate session for historical backfill. Existing corrections cannot disappear
silently; an explicit reviewed replacement can restore original evidence. Cutoffs
cannot regress. A new primary event must occur at or after the previous
cutoff. Record earlier signals as late observations. Full snapshots are bounded at 8 MiB and 10,000 events, with 100
revisions per session. Late-arriving observations can be appended in a separate
`late_observations` array; the effective view merges them by timestamp without
rewriting the original events. Late lifecycle or task-completion events are not
accepted. Reviewed corrections remain revisioned and apply to either array. The
health check reads hashes and predecessor links without
repairing authoritative history. This detects internal inconsistency, not a malicious
rewrite of the entire database or deletion of its last row; retain verified backups.
No background capture or scheduler starts.

A reviewed `step` event describes a procedure step during an active task; it is
not a completion or elapsed-time measurement. Additional typed object relationships
are explicit declarations, preserved as qualified links in OCEL and metadata in
XES. See `tests/test_recording.py` for the synthetic example. No executable selectors
or typed text are recorded.

A reviewed reference is a separate JSON document:

```json
{"schema_version":"aegis-motion-reference/1","cases":["request-1"],"activities":["Review request","File result"]}
```

`--reference` with `analyse` or `analyse-session` reports matches, first sequence
differences, missing/open-task/tied cases as not assessable, directly-follows counts,
waiting evidence and descriptive variant-level task sums. Overlapping task sums are
not wall-clock duration or person-time. Competing explanations are candidates for
investigation, not causal evidence. The report hashes the reference. This is exact
sequence comparison, not Petri-net conformance or causal identification.

### Propose and review task candidates

`propose-tasks` groups explicitly selected actor observations into temporal signal
episodes. Idle, unknown and waiting intervals split groups. An optional maximum
gap is reported as unobserved time; focus is not evidence of task identity or
completion. The proposal and each candidate bind the exact current session revision
and source event IDs. By default no title, case or task label is inferred. See [optional activity codes](#optional-activity-code-suggestions).

```sh
python motion.py propose-tasks study --expect-revision CURRENT_SHA256 --actor local-user \
  --max-gap-seconds 0 --data-root /private/aegis-data
python motion.py review-tasks /private/review.json --session study --expect-revision CURRENT_SHA256 \
  --actor local-user --max-gap-seconds 0 --data-root /private/aegis-data
```

The review is caller-attested, not identity-authenticated. It binds the returned
`proposal_sha256` and supplies a reviewer and one or more decisions. For example,
an accepted decision has `candidate_id`, `decision: "accept"`, explicit `case`,
`task`, `label` and `reason`; a rejected decision has `candidate_id`,
`decision: "reject"` and `reason`. Its top-level `schema_version` is
`aegis-motion-task-review/1`, with `proposal_sha256`, `reviewer` and `decisions`.
Labels and reasons must contain visible text. Accepted interpretations retain
the actor, signal states, evidence IDs, observed seconds and unobserved gaps.
Unreviewed candidates remain pending. A changed session revision invalidates
the review. The interpretation leaves the recording unchanged and completion
unassessed. Record separately confirmed lifecycle events in a manual session.

An exploratory public-label boundary check is available through
`tests/evaluate_awt.py`; it requires the pinned source dataset outside Git. It
uses only relative, positive-duration focus intervals as input and compares their
boundaries with author-supplied labels. The source's minute precision and one-person,
self-labelled scope limit the result. See [verification](conductor/verification.md).

## Existing providers

### ActivityWatch file import

```sh
python motion.py import-activitywatch exported-bucket.json --actor local-user \
  --provider-version 0.14.3 --data-root /path/to/user-data
```

The version is an operator declaration, not auto-detected acceptance. The importer
supports one `currentwindow`/`afkstatus` bucket or a `buckets` mapping, with positive
intervals no longer than one day. It converts timezone offsets to UTC and drops
window titles, URLs, application names, file paths, hostnames and project names.
It creates observations only: no semantic task, case linkage or work completion
is inferred. File import starts no ActivityWatch process and makes no HTTP requests.
Its collector remains optional and requires actual managed-device qualification.

### Selected ActivityWatch loopback window

Use an already-running approved server and an explicit selection:

```json
{"buckets":["selected-afk-bucket"],"start":"2026-11-28T09:00:00Z","end":"2026-11-28T10:00:00Z"}
```

```sh
python motion.py collect-activitywatch /private/window.json --actor local-user --provider-version OPERATOR_VERSION --data-root /private/aegis-data
```

Uses GET on numeric loopback only (default port 5600; no proxy or redirects).
An explicitly configured approved server can use the local environment variable
`AEGIS_ACTIVITYWATCH_TOKEN`; do not store it in a fixture. Select at most eight
buckets and one day. Bounded responses, clipping and content minimisation retain
only positive observations, not raw titles, applications, URLs or host names.
Returned intervals do not establish complete watcher coverage. The loopback
protocol was exercised against a synthetic server, not native ActivityWatch.

### Selected continuous observation

An attended invocation can poll an already-running, explicitly selected loopback
server into a revisioned session. It starts no watcher or background service.
Choose a bounded UTC window and buckets in the same selection file used above:

```sh
python motion.py observe-activitywatch /private/window.json --session study \
  --expect-revision none --actor local-user --provider-version OPERATOR_VERSION \
  --poll-seconds 30 --max-polls 60 --lookback-seconds 60 --data-root /private/aegis-data
```

The foreground command stops at the selected end or poll limit. Each committed
revision preserves its predecessor, selected source identity and minimised source
intervals; repeated observations are deduplicated and late ones are appended.
Moving lookbacks and increasing durations append only previously unrecorded parts
of each source event. Before clipping a returned event, Motion checks its
known ID for a changed state, shifted start or shrinking duration, including
a drop to zero. A conflict stops polling for review. Omission leaves prior
evidence intact. Only polling may extend a stream. Manual revisions may
change reviewed corrections while preserving the raw events and provenance.
No window titles, app names, URLs or typed content are retained. Coverage remains
unknown; silence is not evidence of idleness or completion.

Resume with the same selection, actor, provider version, port and lookback, and
the latest `--expect-revision`. An interrupted or failed call may have committed
earlier polls: inspect `health-session` and reconcile the head before continuing.
Data arriving before the selected lookback remains outside that poll, and coverage
is not assumed.
The existing 100-revision/session and 10,000-event bounds apply. Start a new
explicit session when a bound is reached; no rotation or data deletion is automatic.
This path has synthetic loopback acceptance only; actual ActivityWatch watcher,
target-device policy and permitted recording scope still require qualification.

### Mailweft evidence conversion

```sh
python motion.py mailweft selected.eml --envelope source-envelope.json \
  --executable /absolute/path/to/mailweft --sha256 OPERATOR_VERIFIED_BINARY_SHA256 \
  --data-root /path/to/user-data
```

This calls only `convert-evidence` using a temporary snapshot of selected raw
EML (16 MiB maximum) and source envelope (64 KiB maximum). The receiver checks
byte length and digest, receipt/selection time, fidelity, coverage, assurance and
pinned schema/parser versions, deterministic source-copy/message and rights/scope
identities, and the receipt's observation event and linked object IDs. The
metadata/producer digests are shape-checked, not independently canonicalized.
No rights, source authenticity, provider provenance or full OCEL validity is
certified by these consistency checks. The complete conversion remains intact.

Both native routes use the operator-selected absolute executable and SHA256,
30-second timeout, a nonzero-exit check, discarded stderr and a post-completion
8 MiB stdout acceptance bound. Rust4PM's output file is read with an 8 MiB cap
but disk writes during execution are not confined. This is trusted-provider
transport, not a streaming resource bound or OS sandbox. Use only approved,
isolated, already-built binaries; source commit does not authenticate the binary.
No native execution is claimed from synthetic fake-executable tests.

### Rust4PM

Reuse [the pinned public Rust4PM candidate](https://github.com/aarkue/rust4pm/tree/85179f2aa80ba0be2bc0855c6c21d771c58264c9)
for further DFG, variant discovery and conformance. Useful actual APIs include
`SlimLinkedOCEL::import_from_path`, `get_dfg_of_object_type`,
`get_variants_of_object_type`, `import_xes_path` and `discover_dfg`.
The R7 receiving adapter calls the existing `r4pm ocel_type_stats --ocel INPUT OUTPUT`
command (not a custom Rust process-mining engine). It reads the explicit JSON
output file, not the mixed stdout diagnostics. The receiver checks declared types,
unique IDs and event/object type-count conservation, permitting omitted declared
zero-count types but not unknown types or inconsistent counts.

```sh
python motion.py rust4pm-stats selected.ocel.json --executable /absolute/path/to/r4pm   --sha256 OPERATOR_VERIFIED_BINARY_SHA256 --data-root /private/aegis-data
```

On an approved offline build host, prepare exact reviewed provider checkouts
and cached Rust dependencies. Verify the source revision and clean tree before
`cargo build --locked --offline --release -p mailweft-cli` in Mailweft, and
`cargo build --locked --offline --release -p r4pm` in Rust4PM. Use their repository
pinned toolchains; do not substitute an unreviewed dependency or relax a lock.
Then run the opt-in synthetic native gate (no real mailbox):

```sh
python tests/qualify_native.py --mailweft /absolute/path/to/mailweft   --mail-hash VERIFIED_MAILWEFT_SHA256 --rust4pm /absolute/path/to/r4pm   --rust-hash VERIFIED_R4PM_SHA256
```

This tests the known-answer one-message conversion, role links, deterministic
replay, rejection of altered source bytes, and native type counts of Mailweft
and Motion exports. Keep the successful receipt and separately authenticated
build provenance. The pinned sources passed this fictional native gate on one
macOS machine; the result does not qualify another machine or real mailbox.

For selected completion traces, the optional `optional/rust4pm-bridge` is a
small stdin/stdout adapter to the locked Rust4PM process_mining 0.7.1 crate.
The separate r4pm statistics executable retains its own source pin.
Build the bridge outside the checkout with Python 3.15.3 and Cargo. Select
the crates.io cache directory containing the four original archives listed in
`prepare.py`. With an empty cache, first run `cargo info --registry crates-io`
for each of `process_mining@0.7.1`, `rusqlite@0.41.1`, `schemars@1.2.3`
and `serde_with@3.25.0` from outside the checkout. Use a new build directory.

```sh
(
  set -e
  python -I -B optional/rust4pm-bridge/prepare.py --crate-cache "$CRATE_CACHE" --output "$BUILD"
  cd "$BUILD"
  cargo fetch --locked  # omit on a fully provisioned offline builder
  cargo build --locked --offline
)
```

The preparer verifies original registry hashes, keeps source and licences intact
and changes only the dependency declarations in copies of four manifests.
This selects `sad-chrono` 0.5.2 for all four paths, including SQLite and
serialization, without altering the registry cache. Keep the lockfile and
preparer together. Verify the resulting executable in `target/debug` and
retain its SHA-256. The independent binary hash is required; a source pin
does not authenticate a binary. A reviewed reference contains an explicit
reviewer, case IDs and an ordinary weighted Petri net in Rust4PM JSON form; see
`fixtures/synthetic-petri-reference.json` for fictional data. Record the
reference file's exact SHA-256 and select the current session revision:

```sh
python motion.py rust4pm-conformance SESSION --expect-revision REVISION \
  --reference /private/reviewed-reference.json --reference-sha256 REFERENCE_SHA256 \
  --executable /absolute/path/to/aegis-motion-rust4pm-bridge --sha256 BINARY_SHA256 \
  --data-root /private/aegis-data --run-id reviewed-alignment
```

Only explicit task completion labels are aligned. Missing, censored and tied
cases are retained as not assessable. The receiver independently replays moves,
checks trace order, enabled transitions, final marking and standard costs, and
records source, reference and executable hashes. This verifies a returned path,
not global optimality, the reference model's validity, case closure or causation.
Review identity is caller-attested. Labels travel through stdin, not arguments.

The `model_coverage` section in `conformance.json` counts the selected cases
that aligned, those held as unassessable and those with zero alignment cost.
It counts log moves separately. For every transition ID, including unused
ones, `synchronous` counts moves matched to a completion and `model_only`
counts moves without a completion. Silent model moves cost zero.
`final_marking_matches` follows the reference list order. Each replay
counts once for each matching entry, including equivalent declarations.
These counts describe the verified paths. An unused transition may be
reachable on a different path or in another case.

### Converting a selected event log

Use the Motion command with the SHA-256 of the selected input and the
separately verified bridge. From the Workbench root, for example, run

```sh
python -I -B workbench.py --data-root /private/aegis-data run motion -- \
  rust4pm-roundtrip /private/study/events.ocel.json --input-sha256 INPUT_SHA256 \
  --from-format ocel.json --to-format ocel.sqlite \
  --executable /absolute/path/to/aegis-motion-rust4pm-bridge --sha256 BINARY_SHA256 \
  --run-id event-exchange
```

For standalone use, start with `python -I -B motion.py rust4pm-roundtrip`
and pass `--data-root` to Motion. Use `xes` or `xes.gz` for both XES options.
For OCEL, choose `ocel.json`, `ocel.xml` or `ocel.sqlite` at either end. The
families have different semantics and cannot be mixed. Use a complete,
closed SQLite file with all transactions checkpointed. The source stays
unchanged. The new `motion/event-exchange/` directory contains the converted
`events.ocel.sqlite` and a `roundtrip.json` receipt recording both formats
and the SHA-256 of the input, executable and result. Choose a new run ID for
each conversion. The receipt records the selected bytes and confers no rights
or independent assurance about their origin.

Motion checks the output container. The bridge reads the selected bytes from
stdin and writes the result to stdout. Its underlying commands are
`roundtrip-xes xes xes.gz` and `roundtrip-ocel json sqlite`, with the
corresponding source and destination formats substituted. Each input,
expanded XES and result is limited to 8 MiB. The provider timeout is 30 seconds.
It verifies the imported provider object against a second import and checks OCEL
type declarations, identities and links. On OCEL JSON input, the bridge
also checks that every supplied field survives the first import. An
unsupported field such as a custom event property stops conversion before
any output is written. Use declared attributes for additional data. Omitted
optional collections are allowed.

When a JSON number or numeric string becomes a whole-valued float, the
bridge checks its original decimal value. For example, it accepts
`9007199254740992` and `9007199254740994` but refuses `9007199254740993`,
which binary64 cannot represent exactly. It also rejects a nonzero value
such as `1e-400` if conversion produces zero. JSON output writes a whole
float with all digits and a decimal point so another import sees the same
value and type, even at `9223372036854775808`. Use the declared integer type
for exact signed 64-bit counts. Fractional float results still have normal
binary64 precision.

The selected bridge refuses warnings during import. The XML checks cover
supported element positions and fields, whole-valued floats and nonzero
timestamp digits beyond nanoseconds. They reject trace-scoped classifiers
and unsupported fields before conversion. Put XES log metadata before the
first trace. XES nesting is limited to 64 elements. An omitted OCEL XML
relationship qualifier defaults to an empty string, an omitted attribute
type to string, and an undated object attribute to the Unix epoch.
OCEL JSON checks include repeated keys in the tested typed records.
Use a declared string for text that resembles a date.

SQLite input must match the provider's table names, column names, declared
types and cell values after re-export, including repeated rows. An extra
data table or a different spelling of a timestamp can therefore stop a
conversion. Indexes and physical row order are outside this comparison.
This is a strict event data profile. Archive the original if you need database
metadata, physical layout, comments or the original XML formatting.

The 0.7.1 bridge preserves the tested XML empty string and distinguishes SQLite
true, false and absent attributes. Its fictional checks cover escaped Unicode,
typed scalars, lifecycle, XES extensions and classifiers, qualified relationships
and the OCEL JSON → XML → SQLite → XML → JSON path. The bridge rejects
explicit null strings and dangling links.

The bridge sorts distinct final markings and divides the 100,000-state trace
budget equally among them. It skips unreachable endings and selects the
lowest cost found. If every ending is unreachable, a search exceeds its share
or another provider error occurs, the case stays unassessed. Rust4PM returns
visit counts only for successful searches, so an unused share cannot be
reallocated safely.

```sh
python tests/qualify_rust4pm_bridge.py --executable /absolute/path/to/aegis-motion-rust4pm-bridge \
  --sha256 BINARY_SHA256
```

The subprocess is trusted code, not sandboxed; its timeout and output bound do
not confine memory, child processes or external effects. Review and qualify the
selected binary and reference before use. Full format coverage, authenticated
provider build provenance and other target platforms remain open.

**Deployment and real-data qualification remain open.** The selected lock
passed the recorded RustSec audit with unmaintained dependencies denied. See the [verification record](conductor/verification.md)
for versions and scope. No broader Rust4PM workspace audit is implied.

[Dapane](https://github.com/edithatogo/dapane) owns quotation and valuation.
`dapane-evaluate` consumes a caller-reviewed bundle containing an explicit
Dapane 0.1 request, reviewer, session, exact source revision and one evidence
binding per usage line. Each binding names a Motion task and its selected event
IDs and states the basis for the separately supplied quantity. See the synthetic
construction in `tests/test_costing.py`. The bundle's exact bytes and the
selected Dapane executable must both match their supplied SHA-256s:

```sh
python motion.py dapane-evaluate SESSION --expect-revision REVISION \
  --reference /private/reviewed-costing-bundle.json --reference-sha256 BUNDLE_SHA256 \
  --executable /absolute/path/to/dapane --sha256 BINARY_SHA256 \
  --data-root /private/aegis-data --run-id reviewed-costing
```

Every usage line must select a quote with explicit components. The adapter
sends the request on stdin and retains the complete report. It checks returned
source records, usage and quote identities, attribution IDs, components and
Dapane's output digest.
Quantities, prices, source declarations and attribution remain caller-supplied;
observed focus or elapsed time never becomes resource use automatically. Censored
task status remains visible and coverage is unknown. Checking the digest is not
independent valuation proof. The tested profile requires Dapane 0.1 and method
`dapane-exact-v0.1.0`; other methods require separate qualification.

[Kairos](https://github.com/edithatogo/kairos/tree/5562bbfc2da9a0149c94de60ace847809ebc103a)
owns simulation. `kairos-handoff` creates a revision-bound file with selected
source events, task status and caller-stated assumptions. The original selection
requires hashes for scenario and seed files. The FIFO selection below instead
provides all model inputs explicitly. Both use the same command.

```sh
python motion.py kairos-handoff SESSION --expect-revision REVISION \
  --reference /private/reviewed-simulation-selection.json --reference-sha256 SELECTION_SHA256 \
  --data-root /private/aegis-data --run-id simulation-handoff
```

Motion prepares evidence without launching a provider. For an authorized run,
use Forge to bind the reviewed selection, source revision, handoff, model inputs,
executable hash and destination. Keep the original scenario and seed files for
the scenario route.

### Two independent FIFO queues

For the pinned Kairos `track111_queueing` example, choose effective
`task_start` events and review the assumption that each represents an arrival.
Replace the illustrative revision and IDs with values from the same session.

```json
{
  "schema_version": "aegis-motion-kairos-fifo-selection/1",
  "session": "study",
  "source_revision": "REVISION",
  "reviewer": "alice",
  "event_ids": ["a", "b"],
  "assumptions": ["Starts represent arrivals. Service and patience are fictional."],
  "queue": {
    "a": {"station": 0, "service_seconds": 5, "patience_seconds": 2},
    "b": {"station": 1, "service_seconds": 7, "patience_seconds": 4}
  }
}
```

Select up to 1,000 distinct starts. Supply exactly one entry per ID and use
both stations. Within each station, order starts by time and break ties by
selection order. Arrival offsets from the earliest selected UTC time must be
whole seconds between 0 and 4,294,967,295. Service and patience are positive
integers in seconds with the same upper bound. Motion preserves censored task
status and never estimates these parameters from observations.

`kairos-handoff.json` preserves the event order, origin, rows and SHA-256 of
`queue.tsv`. The headerless tape contains only station, arrival, service and
patience, separated by tabs. Keep both files private. For a reviewed run,
pass only the tape as data to `track111_queueing serial queue.tsv` or
`track111_queueing pdes queue.tsv`. See `tests/test_simulation_handoff.py`
for a complete fictional selection. The example cannot establish real service
times, intervention effects or suitability for a particular workflow.

## Formats and qualification

The formats are distinct: [XES](https://www.xes-standard.org/start) projects one
declared case per event; [OCEL 2.0](https://www.ocel-standard.org/specification/formats/json/)
preserves typed case/task/actor objects and qualified event links. The user's term
`CES` remains unresolved; it is not treated as a newly invented standard.
Observation state and endpoint survive both formats as attributes. Export shape,
declarations, IDs and links are checked by the synthetic test. External schema
validation and its exact limits are recorded in [verification](conductor/verification.md).
No formal standards certification is claimed.

Capability and provider status is machine-readable in [capabilities.json](capabilities.json).
Implementation and remaining native-device gates are tracked in [Conductor](conductor/index.md).

## Licence

Project-owned code is Apache-2.0; retain LICENSE and NOTICE. Optional providers
retain their own licences. No provider binaries, raw operational records or model
weights are bundled.

### Typed event attributes

A selected event can carry an optional `attributes` object. For example,
`{"reviewed":{"type":"boolean","value":false},"items":{"type":"integer","value":0}}`
records two explicit values. An omitted attribute remains absent. These fields
supply no evidence of task completion or time worked.

Use up to 32 names per event kind. Start with a lowercase ASCII letter and
use up to 39 more lowercase letters, digits or underscores. Keep one type
per name within the kind. The accepted types are `string` (up to 256 printable
characters), `integer` (signed 64-bit), `float` (finite JSON floating-point
number), `boolean` and `time` (the same UTC format as the event). XES uses
`aegis:detail_NAME`. OCEL declares `detail_NAME` on the corresponding event
type. Conflicting declarations, nulls and nested values are rejected.
Select only authorised attributes. No new capture fields are collected.

### Object history

An additional object link can declare a value observed at the event's
`at` timestamp. For example, a fictional request might appear in
`objects` as

```json
{"type":"request","id":"r1","qualifier":"input","attributes":{"items":{"type":"integer","value":0}}}
```

A later event can record a different count for the same request. OCEL
stores both observations with their timestamps on `request:r1`. XES
keeps each original link in the event's `aegis:objects` JSON string.
No value is inferred for intervening events. Use the same five scalar
types and naming rules as event attributes, with a separate 32-name
limit per object type.

Matching values for the same object, name and instant produce one OCEL
observation. Equivalent UTC spellings count as the same time. XES keeps
the source spelling for each link. Conflicts at one instant or inconsistent
types stop export.
Motion checks both original and corrected declarations. Only effective
events contribute to the history. Include only authorised attributes.

### Object relationships

An additional object can declare a directed relationship to another
additional object in the same document. Use its exact exported ID
(`type:id`) and a qualifier. For example, a request can belong to a batch.

```json
[
  {"type":"request","id":"r1","qualifier":"input","relationships":[{"objectId":"batch:b1","qualifier":"part-of"}]},
  {"type":"batch","id":"b1","qualifier":"output"}
]
```

The batch can appear in a later event or a late observation. Motion checks
both the original events and the corrected set. Each target must exist
in the respective set. Case, task and actor IDs cannot serve as targets.
Self-links, repeated pairs within one declaration and more than 32 distinct
outgoing pairs per object stop export. A pair consists of the target ID and
qualifier. Multiple events can declare the same pair.

OCEL keeps each distinct pair once on the source object. It assigns no time
to the relationship. XES retains the declaration on each effective event
in `aegis:objects`. Sharing an event creates no object relationship, and
linking two objects adds no participants to an event. Include only authorised
links that apply across the exported log.

### Optional activity-code suggestions

For selected observations, an operator can supply the string attribute
`activity_code`. Pass the same `--task-map FILE --task-map-sha256 SHA256`
on both `propose-tasks` and `review-tasks`. For example, a private reviewed
map for fictional events could contain

```json
{"schema_version":"aegis-motion-activity-map/1","source":"fixture","reviewer":"reviewer","labels":{"sort":"Sort files"}}
```

Only uninterrupted active signals with a single recognised code from the
declared source receive a suggestion. Focus, gaps, conflicts, other sources
and missing codes produce a null suggestion. The exact map digest enters the
proposal and candidate IDs. The reviewer must still supply a case, task,
label and reason to accept. A reviewer may choose a different label.
No application names, window titles or keystrokes are added to capture.
No task completion, personal performance or model accuracy follows.

### Evaluate task label suggestions

Start with `propose-tasks` **without an activity map**. Have a reviewer
decide every candidate using [the task review format](#propose-and-review-task-candidates)
before seeing the proposed labels. Freeze that review and a separately
reviewed activity map, keeping both outside the repository. Record the
SHA-256 of each file before scoring.

```sh
python motion.py evaluate-task-labels study --data-root /private/aegis-data \
  --actor local-user --expect-revision CURRENT_SHA256 --max-gap-seconds 0 \
  --reference /private/review.json --reference-sha256 REVIEW_SHA256 \
  --task-map /private/map.json --task-map-sha256 MAP_SHA256
```

Use the same actor, revision and gap limit as the original proposal.
The command rejects stale, partial or map-assisted reviews and requires
different reviewer identifiers. It cannot verify identity, independence or
when the review occurred. Repeat for each separately authorised actor and
session. Do not pool sessions as independent people without that evidence.

For accepted tasks, `matched` counts exact label agreement, `mismatched`
counts a different suggestion and `abstained` counts no suggestion. Their
sum equals `accepted`. Rejections have no reference label. Check
`suggestions_on_rejected` against `rejected` separately. A session with zero
accepted tasks supplies no label accuracy estimate. The output contains
counts and fingerprints, omitting task text, reviewer names and source IDs.
It measures labelling of the proposed episodes only. It cannot detect
missed episodes or establish completion or productivity.

### Compare two activity maps

Add both options to the same `evaluate-task-labels` command to compare a
candidate with a baseline on exactly the same unlabelled episodes and decisions.

```text
--baseline-map /private/baseline.json --baseline-map-sha256 BASELINE_SHA256
```

The top-level counts still describe the candidate. In `baseline_comparison`,
read `transitions` from the baseline outcome to the candidate outcome. Only
observed combinations appear. Rejected episodes use `silent_on_rejected` or
`suggested_on_rejected` so they stay outside label agreement.

Check `regressed_candidates` even when totals improve. Each episode counts
once if it loses a match, gains a wrong label after abstention or gains a
suggestion despite rejection. A map that fixes one wrong label and spoils
one correct label has one regression. Inspect these changes before adopting
a map. Zero regressions can also mean both maps abstained throughout.
Comparison never installs a map or changes the recording.
