# Motion 0.1 verification — 28 November 2026

## Runtime checks

Environment: Linux; Python 3.12.14; Git 2.56.1. The runtime has no non-stdlib
dependencies. These checks do not qualify a managed Windows device.

```sh
python3 -m unittest discover -s tests -v
```

Result: 3 tests passed, no skips, exit 0. The real CLI wrote reports and both
formats under a disposable data root. The independently specified timing fixture
expects a 1,200-second task: 840 active, 120 waiting, 240 unknown. Overlapping
sensor records are unioned; a manual endpoint correction and actor handoff are
retained. A second task adds 60 seconds. A pause/resume variant gives 40 paused
and 20 active seconds. Missing observations produce zero measured-active time.
Negative inputs reject missing starts, non-UTC canonical time, unknown task links,
unpermitted content fields and invalid resume. Existing run overwrite and wrong
provider hash fail. ActivityWatch input drops sensitive content and creates no
semantic task. The provider transport fixture is deliberately fake and proves
only invocation/receipt transport and binary-hash gating.

## External schema checks

The separate qualification command requires optional `jsonschema` and `lxml`;
neither becomes a runtime dependency. It performs no downloads:

```sh
python3 tests/validate_external_schemas.py \
  --ocel-schema /path/to/ocel20-original-schema.json \
  --xes-schema /path/to/xes-ieee-1849-2016.xsd
```

Result: positive fixture passed both schemas; a missing OCEL `events` collection
and missing XES `xes.version` were rejected. Exit 0. Validators: jsonschema 4.26.0,
lxml 6.1.1. This is one fixture's structural validation, not full standards
certification, semantic conformance or downstream application acceptance.

Source evidence:

- XES schema: <https://www.xes-standard.org/downloads/xes-ieee-1849-2016.xsd>.
  SHA256 `e1fa5101dccab735256e211770df5b419732df6685a39e272406822a6b3e4b09`.
  This is the published IEEE 2016-format XSD; no IEEE 2023 certification claim is
  made. Both this XSD and the older `xes.xsd` have no target namespace. The first
  namespaced output failed, as did the initial missing classifier scope. The
  exporter was corrected to emit the actual schema's namespace-free shape and
  explicit event classifier scope; the validator was not weakened.
- The published OCEL schema URL
  <https://www.ocel-standard.org/2.0/ocel20-schema-json.json> returned HTTP 404.
  The author's original specification copy at
  <https://vdaalst.com/publications/p1503.pdf> contains its schema in section 8.2,
  printed pages 42–44. PDF SHA256:
  `853ecff0cbe38b4b518b1dbd2d46e52c7ab19c18c91a7b348be466731a9d8fe0`.
  PyMuPDF extracted that appendix; line numbers/page numbers were removed, the
  remaining JSON parsed and reindented. Extracted schema SHA256:
  `506945c9ef22567f45817fb722f4ddc8cbafcdb722dc6832a6dbc17822bd5978`.
  Its original string-attribute profile is compatible with this export. Broader
  typed values, OCEL 2.1 and later revisions are not qualified by this check.

Downloaded schemas and publications remain external qualification inputs and are
not redistributed in this module. The current online
[OCEL JSON description](https://www.ocel-standard.org/specification/formats/json/)
was also read. Independent referential-integrity and declared-attribute checks
are in the synthetic test because schema validation alone does not establish them.

## Native and integration limits

`command -v cargo && cargo --version` exited 1 with no Cargo on PATH. No Rust4PM
build, mining result or native Mailweft receipt was produced. The inspected exact
source candidates and licences are in capabilities.json. Executable hashes must
come from the operator's selected actual binary; source pins are not substitutes.

No real desktop/browser recording, task classification accuracy, mailbox/calendar
read, email send, source rule change, app automation, device install or policy
change occurred. Open tasks, capture interruptions and causal reasoning remain
explicit acceptance work rather than inferred completion.

## Independent-review corrections

Explicit `task: null` is rejected by identifier validation; an unbound observation
omits the field. The regression prevents a null XML attribute during export.
Mailweft conversion, log and receipt must each be JSON objects before use. Five
synthetic malformed-provider results (null/wrong-shape containers) are rejected
as `ValueError`, with no native-provider qualification implied.

The provider output limit is post-completion acceptance only. Captured stdout and
stderr are not stream-bounded and the trusted executable is not resource-isolated.
README and capabilities.json retain this limitation explicitly.

## Continuation: explicit right-censored snapshots

Linux, Python 3.13.5, Git 2.47.3. A new CLI regression initially failed (exit 2,
`unsupported document contract`) before the change. After implementation, all
four Motion tests passed, no skips. The test independently checks a 120-second
open task (60 active, 60 unknown), a 60-second paused task (30 unknown, 30
paused), exclusion of partial variants, completed-task status, unchanged observed
event count, one real completion in each export, cutoff-preserving replay,
rejection of missing/null/too-early cutoffs, and unaffected closed-case variants.
The previous structural schema checks were not rerun; this change does not
modify the standards exporters. Continuous capture, correction evolution, native
Rust4PM/Mailweft execution and target-device acceptance remain unqualified.

## Ponytail review repairs — 28 November 2026

Linux, Python 3.12.14, Git 2.56.1. Added three malformed ActivityWatch exports to
the existing negative CLI test: null AFK data, a non-string timestamp and a
non-object event. Before the repair, the focused test failed three subtests:
the first two emitted tracebacks and exited 1; the third returned a TypeError
instead of an input-validation ValueError. The importer now validates those
types before calling string or mapping methods. No broad AttributeError catch
was added. Every case now returns a JSON ValueError with exit 2, empty stdout
and no output data directory.

The UTC parser's offset recheck was removed because its preceding full-match
validation already requires a terminal UTC Z and the parse substitutes +00:00.
The timestamp grammar and censoring/accounting code are unchanged.

```sh
python3 -I -B -m unittest discover -s tests -p test_motion.py -k test_negative_lifecycle_unknown_and_activitywatch -v
python3 -I -B -m unittest discover -s tests -v
git diff --check
```

The first command was the failing pre-repair check. After the repair, the full
suite passed all four tests with no skips; the diff check passed. No native
provider, managed-device, live recording or additional schema qualification
was performed. Existing capability limits remain in force.

## R5 revisioned recording and descriptive conformance

Linux / Python 3.13.5: `python -B -m unittest discover -s tests -v`: eight
tests passed, zero skips. New tests initially failed before implementation.
Current-head retry and variant-summary regressions also failed before repair.
Verified historical analysis, stale revision refusal, correction retention,
corruption detection, typed object links, procedure/lifecycle separation, missing
and right-censored case holds, selected-window GET/minimisation on synthetic
loopback server. No native ActivityWatch, Mailweft or Rust4PM process ran.
Cargo and native providers were unavailable. Existing external schema checks
were not rerun for new links: structural tests only. No real desktop capture,
causal inference or live account access.

## R7 provider receiving increment

Linux/Python 3.13.5. Exact pinned Mailweft `a45d4a8cdbd9a52073cb3acac0ff015dcf420176`
source receipt/schema and Rust4PM `85179f2aa80ba0be2bc0855c6c21d771c58264c9`
CLI/binding source inspected via GitHub. Initial receiving tests reproduced six
false acceptances and the absent stats adapter; additional source-ID, rights
and scope substitution cases failed before the identity guard. Final complete
`python -B -m unittest discover -s tests -v`: 10 tests, zero skips, 41.179 s.
Synthetic executable tests only. Known-answer native gate refuses unavailable
binaries (exit 2); Cargo/rustc absent, Rust distribution DNS resolution failed.
No native success, build attestation, model/device qualification or full typed
OCEL roundtrip asserted. The fixture independently specifies 11 Motion events,
five objects; local export counts match. Stdout cap is post-completion and
provider subprocesses are not sandboxed; temporary output files have bounded
reads, not a disk-write cap. Metadata/producer digest verification is limited
to shape; other source-selection and identity checks are explicit. No native
mining engine added, no live mailbox or external provider connection.

## Selected continuous observations and late arrivals — 9 December 2026

On macOS arm64 with repository-local Python 3.15.2, the existing ten Motion tests
passed before the change. Afterward `python -B -m unittest discover -s tests -v`
passed 13 tests, including a real foreground CLI against a fictional loopback
server, duplicate polls, late arrival, revision replay, retained corrections,
changed-provider refusal and absence of synthetic private app/window fields.
Open tasks remain right-censored; no complete watcher coverage, task identity or
completion is inferred. These are synthetic transport checks, not real native
ActivityWatch or Windows acceptance. All writable data stayed outside the source.

The pinned Mailweft `a45d4a8cdbd9a52073cb3acac0ff015dcf420176` and Rust4PM
`85179f2aa80ba0be2bc0855c6c21d771c58264c9` sources were separately built with
Rust 1.100.1 and their existing Cargo locks on this Mac. The existing combined
known-answer harness passed the fictional message conversion, deterministic replay,
changed-byte rejection and the known Mailweft and Motion OCEL type counts. Binary
SHA-256 values were `d0645cfe893ec2e27508cdebb3d9f281e01ded913cd61deb0db36c4bd53fd13c`
for Mailweft and `e12a428382fc82f950de28df13397ff9227ec17e28b16500df641a2ef0246ded`
for Rust4PM; the external receipt SHA-256 was
`4c55e68958fea491cbcc6e8e5a98ffd661f3fe681a1289a3009e857df4a300e6`.
This is one local synthetic native behavior check, not authenticated release
provenance, general semantic conformance or another platform's qualification.

## Reviewable task candidates and public boundary baseline — 9 December 2026

Temporal candidates group only selected actor focus/active intervals from the
current exact session revision. Explicit idle, waiting and unknown intervals
split groups; unobserved gaps remain quantified. Candidate acceptance requires a
caller-attested review bound to the proposal digest and source revision. It is a
separate interpretation and never changes raw events or infers task completion.
Fictional tests cover gap accounting, source scope, stale revisions, invalid and
partial review, a real terminal route and preservation of source history.
The complete Motion suite passed 19 tests on repository-local Python 3.15.2.

An exploratory check used the author's public self-labelled [active-window dataset](https://github.com/project-pivot/labelled-awt-data)
at revision `b7331f57bda976cc76b6b71396c2a7002317b7e6`, source SHA-256
`1bd8b749766db363ff5638e345efda99cafb0faaebd22c4fafdcb65b67171d12`;
the repository declares GPL-3.0. No source data or author labels are stored in
this repository. `tests/evaluate_awt.py` used only positive-duration focus
intervals, rebased each source day to synthetic UTC, and withheld app names,
window titles, task labels and case labels from candidate generation. It compared
default zero-gap episode boundaries with activity/case label changes within a
one-minute tolerance on the last five eligible days, with no model fitting.

Of 2,781 holdout rows, 763 had positive duration; 2,018 were zero-duration at the
source's minute precision. Twenty-three same-minute label changes were ambiguous
and excluded. There were 46 distinct eligible labelled boundaries, 116 proposed
boundaries and 26 one-to-one matches: precision 0.2241 and recall 0.5652. This is
one participant's self-labelled data, not independently annotated multi-person
acceptance, semantic task-classification accuracy, productivity or completion.
The machine-readable aggregate receipt at
`~/.aegis-workbench/evaluations/motion-awt-20261209/awt-boundary-report.json`
has SHA-256
`3ab472ab9d885124677a702a579bb5c62ee2bbdc34cfc36a4285e4ab7a4507df`.

## Rust4PM alignment and selected exchange roundtrips — 9 December 2026

The optional bridge links the exact Rust4PM source revision
`85179f2aa80ba0be2bc0855c6c21d771c58264c9`, with its own committed Cargo lock.
`cargo build --locked -j 2` passed on macOS arm64, Rust 1.100.1. The resulting
test executable SHA-256 was
`199103978b672f0edadad7f8ac7382bbc563f17b6e77397b18bd5f57f30fcf69`.
Source and dependency pins do not authenticate the executable or qualify another
build. The explicit native known-answer harness produced receipt SHA-256
`6d4e07af41a611624bdb8453d535d979501c5fa4ca903b63476e1b16b13caf1a`
at `~/.aegis-workbench/evaluations/motion-rust4pm-20261209/synthetic-receipt.json`.

On a fictional A-to-B Petri net, native alignment costs were 0 for A,B, 1 for A,
and 2 for A,C; missing, open and tied cases remained not assessable. The real
Motion CLI matched direct invocation. Synthetic negative tests reject changed
hashes, stale revisions, substituted cases, incorrect ordering, invalid firing
and altered costs. The receiver replays the returned path and marking, but does
not independently prove minimum cost or reference-model validity.

The same executable preserved a synthetic multi-case XES/XES.GZ projection with
Unicode, timestamps, lifecycle and integer/float/boolean attributes, and typed
OCEL JSON/XML with event-object and object-object qualified links. Dangling links
were refused. A separate negative revealed that the Rust4PM XML path changes an
empty string to null; the bridge refuses the changed roundtrip. The bridge checks
the provider's imported object after export and reimport, so content already
discarded by the initial import is not detected. These cases do not establish full
XES/OCEL standards coverage, SQLite, authentication, Windows, or real-workflow
acceptance. The complete Motion suite passed 22 tests on Python 3.15.2.

## Optional costing and simulation handoff — 9 December 2026

The exact selected local Dapane executable had SHA-256
`2fceb8a536c402853c984e253640861e49ba39974820e7f37605287af73a6871`.
Its caller-supplied fictional quantity of five minutes and quotation of AUD 2.00
per minute produced AUD 10.00; the CLI matched direct invocation and a duplicate
component was refused. The separately inspected Dapane checkout was at
`2656ca475b521fc0559dd2fc1fba784e31cacc9e`; this does not authenticate the
pre-existing binary's build. The aggregate receipt at
`~/.aegis-workbench/evaluations/motion-optional-20261209/dapane-receipt.json`
has SHA-256 `5e54285186ecd4df681e83b836df9e90e52c871693d6bd70fafbf4eebeacef3a`.
Synthetic negative tests reject altered source selections, usage quantities,
quotations, output digests and stale bindings. Output digest/identity checks are
not independent verification of economic rates or numerical valuation.

Kairos source revision `5562bbfc2da9a0149c94de60ace847809ebc103a` built with
`cargo build --locked -p kairo-ecs-cli -j 2` on Rust 1.100.1; the workspace
emitted manifest lint-inheritance warnings. Its selected executable SHA-256 was
`304966692ce7c10ab97178573275c28757b7b58eaa088cfc5ec696d60a51e2bf`.
The fixed fictional scheduler fixture, scenario, seed, executable, source ref and
new output destination were bound in Forge plan
`cf8c3ebc37b5f5549deaef752f18fa632a38966d5b8db564871d71a1b8825fb9`;
the single recorded execution succeeded with event order `[1,2,4,3]`. The plan,
receipt and summary are retained under
`~/.aegis-workbench/evaluations/motion-optional-20261209/`; their SHA-256s are
`c9705e2a895aabb88c0127568b8972c752724b97dffd2620c43b89dacc08fbb6`,
`29eb014a0063311e74ac139a55837149645d72b810b323b33ec7feba92481a66`, and
`177cb39f89ae83909f7c8a4a4d2bcaca7e8df1311b76c2f4ee859fbc5f46f7fa`.
Source inspection shows the CLI replay uses fixed in-code scheduler events and
does not consume a Motion process model. Its success is not a domain simulation,
model validation, calibration or intervention result. A separate synthetic
handoff preserves selected source events, assumptions, hashes and censoring.
The complete Motion suite passed 27 tests on repository-local Python 3.15.2.

## Sliding-lookback repair — 9 December 2026

A focused synthetic loopback reproduction showed that moving the lookback window
could append overlapping slices of one unchanged provider event on successive
polls. The collector now subtracts previously recorded intervals for that source
identity and appends only uncovered portions. The reproducer failed before the
repair and passed afterward, including a source event whose endpoint is initially
beyond the poll horizon. Existing late-arrival, correction and conflict tests also
passed. Portable temporary-directory selection replaces two macOS-only test paths;
this does not constitute Windows native acceptance. Older data is not recovered
automatically outside the explicitly selected lookback. The complete Motion suite
then passed 28 tests on repository-local Python 3.15.2.

## OCEL SQLite experiment and dependency blocker — 9 December 2026

The later bridge build enabled Rust4PM's SQLite feature and passed a fictional
JSON → SQLite → JSON roundtrip for string, integer, float and time attributes,
event/object identities and qualified relationships; an independent in-memory
SQLite read confirmed two events, two objects, three event/object links and one
object/object link. A tested boolean was dropped on that provider path. The
bridge compares the normalized imported object after reimport and refuses the
loss; XML empty-string loss and dangling links remain refused. This is limited
profile evidence, not full OCEL conformance. The new selected binary SHA-256 was
`d8541aa10ea45185547d10fc8dd35c0b74d677d1e7818b0e0954512d309dd3e2`;
`~/.aegis-workbench/evaluations/motion-rust4pm-20261209/synthetic-sqlite-receipt.json`
has SHA-256 `0b70a2656c95b8e66dea28d58f01865bf05990320d10c5c46ebf38c7a17cfd47`.

`cargo audit --file Cargo.lock` failed with three vulnerabilities: quick-xml
0.37.5 [RUSTSEC-2026-0194](https://rustsec.org/advisories/RUSTSEC-2026-0194)
and [RUSTSEC-2026-0195](https://rustsec.org/advisories/RUSTSEC-2026-0195), and
bundled libsqlite3-sys 0.36.0
[RUSTSEC-2026-0459](https://rustsec.org/advisories/RUSTSEC-2026-0459). It also
reported chrono 0.4.45 unmaintained. The pinned Rust4PM source requires the
quick-xml 0.37 line and rusqlite 0.38, which brings libsqlite3-sys 0.36; moving to
the advisory's fixed versions needs a compatible provider update and renewed
interoperability checks. No advisory was suppressed. The audit used advisory DB
revision `35cac1c5054654c38bccc4e77818412dd03f1f3d` and lock SHA-256
`dcdb4f9772de612546bfda2e4e6343b0fdebd3ce28d607a5c9177afc73d728e5`.
The failed machine-readable receipt SHA-256 is
`621bf2788d396a92fb568ab37f3eab81784dc1a04aa900203d299da28a60397b`
at `~/.aegis-workbench/evaluations/motion-rust4pm-20261209/dependency-audit.json`.
This is a release/promotion blocker, not an operational approval. The branch
remains local; native provider inputs used here were fictional. After this
experiment, the complete 28-test Motion suite passed in 6.597 seconds on
repository-local Python 3.15.2; the native bridge harness also passed its
fictional known answers while retaining the failed dependency audit.

The subsequent isolated provider dependency candidate compiled and its scratch
bridge audit reported no vulnerabilities, but the fictional OCEL XML gate failed
with escaped Unicode text truncated. The provider's complete workspace audit
also reported 36 vulnerabilities. These are distinct audit scopes, and no
candidate was promoted. Exact candidate revision, receipts and the next bounded
repair are in [the security repair proposal](rust4pm-security-repair-proposal.md).

## 15 December 2026 — Motion bridge and scan qualification

The earlier quick-xml and SQLite findings reproduced on the original lock.
The optional alignment and exchange bridge now uses process_mining 0.7.1,
quick-xml 0.42.0 and libsqlite3-sys 0.39.1. With RustSec advisory database
`7cd1422bbafa6933e799b7fe817d744cbf946ead`, cargo-audit 0.23.0 reported zero
vulnerabilities in the 132-package lock, SHA-256
`9af56715bd88864fce1ca0e9135dfa552fb218a31b8dd38ee099390fcd89a27b`.
RUSTSEC-2026-0543 for unmaintained chrono 0.4.46 remains visible. This
supersedes the bridge findings in the [repair proposal](rust4pm-security-repair-proposal.md).
The previous statistics CLI and full provider workspace retain separate limits.

On macOS ARM64, Cargo and rustc 1.100.1 built the locked debug bridge offline
from cached crates. Formatting passed. The Rust harness contains zero tests.
The Python 3.15.3 native qualification script verified executable SHA-256
`5f9af2d660b2e0e00836c8e3ad9173a2da13cecaa97b58150a926a70f73e3b1d`.
It confirmed alignment costs 0, 1 and 2, alternate final markings, held cases,
independent replay and matching CLI output. XES/GZip and selected OCEL cases
preserved escaped Unicode, XML empty strings, SQLite true, false and missing
attributes, identities and links. Null strings, missing links and unknown final
places were refused. Private result SHA-256
`3b04e4ccc937d7d4275619677391ba43c70913293f09a9df634c35f22eeabea9`.
These fictional checks do not qualify deployment or other machines.

OpenGrep timed out on the combined Motion file. Moving pure event functions
into motion_events.py preserved the 39 function bodies and kept the reads,
provider calls and outputs in motion.py. The first split failed an isolated
Workbench import. Loading the sibling by path fixed that case. All 28 Motion
tests and the new isolated owner regression passed. Revert the extraction
and its import repair together if needed. Roll back the optional bridge and
its lock together and reinstate the original security hold if it regresses.

## Process Intelligence review, 15 December 2026

The 9 December continuation through `f0a8d58` and the bridge update
`9100f06` are ancestors of Workbench `c6a4a56` on main. The local review
started at `e44be3f`. [Review fixes](../../../conductor/archive/process_intelligence_20261215/review.md)
landed locally in `fd20044`. The tested Motion tree at Workbench `dbbd2c6`
was `5bbafdfc3b94aaacf55f74e9d367cb51e2c224da`.

On macOS ARM64 with repository Python 3.15.3, the original 28 tests passed.
New cases reproduced the cutoff, stream, interpretation, ordering and costing
defects. After repair, `python -B -m unittest discover -s tests -v` in Motion
passed all 34 tests. Python compilation, Rust formatting and Git whitespace
checks passed. Workbench verification passed and the root suite recorded 73
passes with the Windows batch launcher skipped. Neither a live watcher nor a
managed desktop was used.

The synthetic report retained 900 actor-seconds of active time and 120
seconds of waiting on `review-1`. All four output hashes matched the CLI
receipt. A queue and a gap in observation are competing explanations.
A future controlled comparison should keep observation coverage fixed and
compare waiting with and without a changed queue. Discard comparisons that
lose coverage or fabricate a completion. No intervention was run.

### Task boundary check

`tests/evaluate_awt.py` reproduced the earlier aggregate SHA-256
`3ab472ab9d885124677a702a579bb5c62ee2bbdc34cfc36a4285e4ab7a4507df`
using the [pinned public dataset](https://github.com/project-pivot/labelled-awt-data/tree/b7331f57bda976cc76b6b71396c2a7002317b7e6)
with input SHA-256 `1bd8b749766db363ff5638e345efda99cafb0faaebd22c4fafdcb65b67171d12`.
On the last five eligible days, 763 of 2,781 rows had positive duration.
There were 23 ambiguous same-minute changes. At a 60-second tolerance,
116 proposals yielded 26 one-to-one matches among 46 eligible boundaries
(22.4% precision, 56.5% recall). These are one person's self-labelled boundaries.
Keep human review and leave semantic task identification unqualified.

### Provider checks

- The previous binary failed with an unreachable first final marking.
  Cargo 1.100.1 rebuilt the locked 0.7.1 bridge offline. The lock digest
  matches the preceding audit, including its chrono warning. The Rust test
  harness has no unit tests. `tests/qualify_rust4pm_bridge.py` verified the
  rebuilt binary `e908379c67ebbe51e53b3aa1f3ef2f7add791fcfa3ce51f7991022d213eb03ea`.
  It checked costs 0, 1 and 2, replay, CLI agreement, both input orders,
  an unreachable ending before a one-cost deviation, no reachable ending,
  and withheld missing, censored and tied cases. XES and gzip checks include
  classifier scope and extensions. Motion OCEL survived XML and SQLite
  roundtrips. A separate typed log passed JSON → XML → SQLite → XML → JSON.
  The script also checked empty strings, optional booleans and invalid links.
  Receipt SHA-256 `d7ee31da0270c1700f10bc4c4e1d2868174485d183c95a9017e668573729e1d4`.
- `tests/qualify_dapane.py` used the same pinned binary recorded on 9 December.
  Five fictional minutes at AUD 2.00 produced AUD 10.00. The CLI agreed
  with direct invocation and duplicate components were refused. The receipt
  matched `5e54285186ecd4df681e83b836df9e90e52c871693d6bd70fafbf4eebeacef3a`
  byte for byte. No real use or prices were verified.
- All three Kairos artefact hashes matched the 9 December plan, receipt and
  summary. The fixed scheduler order was `[1,2,4,3]`. No execution was
  repeated. The reviewed handoff rejects blank assumptions. The selected CLI
  cannot run a Motion process model.

External results remain under `~/.aegis-workbench/evaluations/process-intelligence-review-20261215/`.
Retain session history during rollback. Revert the implementation and tests
together as described in the review and requalify any changed binary.

## 16 December 2026 — Optional Rust4PM bridge

On macOS arm64 with Rust and Cargo 1.100.1, compared the locked bridge
from Workbench `c77546d` against the same Rust sources with `sad-chrono`
0.5.2. All 48 packaged Rust files matched the upstream
[release source](https://github.com/sadco-io/sad-chrono/commit/a40aaf72cbd71a547b0837798a0de0b9fb89751b).
The four original crate archives retain their registry hashes in `prepare.py`.
Only the copies of their Cargo manifests change. No upstream code is vendored.

Both builds passed `cargo build --locked --offline`. The new debug executable
had SHA-256 `07fbde5d2fee7718e526a5f32094b66461542925bb2cad69cc90b0575267ec57`.
The selected executables produced identical fictional results in
`tests/qualify_rust4pm_bridge.py`, including costs 0, 1 and 2, XES and gzip,
OCEL JSON, XML and SQLite, and the invalid input checks. Cargo's own harness
contains zero tests. The Python 3.15.3 Motion suite passed 37 tests including
manifest alias and tampered archive checks. Three tests initially rejected
the macOS temporary directory symlink. A direct private path fixed the test
environment with the same data-root checks.

Cargo Audit 0.23.0 with RustSec database `e6a4960` and
`--deny unmaintained` rejected the old lock for RUSTSEC-2026-0543 and
reported zero vulnerabilities and zero warnings on the new one. No advisories
were ignored. Repeat the audit and verify a fresh executable digest before use.
Other systems, production data and the separate Rust4PM statistics workspace
remain unqualified.

Both reviewers identified a source-export boundary that the initial Git
checkout check missed. The preparer now protects source exports and portable
runtime directories. The documented shell sequence stops on failure.
All 38 Motion tests passed after the change, including a new exported-package
regression. The prepared inputs matched the first build byte for byte.
A fresh offline debug build at a different path produced SHA-256
`80797c491558d26263a54fc8c09479825f31d4d3b7479b148a0207e70b8f66db`
and the same fictional results. Verify each selected binary independently.

## Typed events on 18 December 2026

The first positive fixture failed with unsupported fields. A correction then
exposed a hidden raw type disagreement. Validation now checks the original
declarations before replacement and the resulting declarations afterwards.
All 40 Motion tests passed on macOS ARM64 and Python 3.15.3.

The selected local Rust4PM bridge SHA-256 was
`80797c491558d26263a54fc8c09479825f31d4d3b7479b148a0207e70b8f66db`.
Its manifest, lock and bridge source matched this checkout. The native
known-answer command passed with five Motion scalar types, including
zero, false, XML-sensitive Unicode and fractional UTC. It compared XES via
XES.GZ and OCEL JSON via XML and SQLite. The existing mixed codec, invalid
link, null and Petri-net checks also passed. Scope is the selected fixture
and executable. Other consumers and general standards compliance remain open.

## Task label evaluation on 18 December 2026

The previous CLI could collect a full unlabelled review and separately
suggest labels. It had no way to compare the two. Two new reference tests
first reproduced the missing operation. The first draft of the fixture
was out of order and the recorder refused it. The corrected chronological
fixture exercised the new command on a selected actor.

All 46 Motion tests passed under Python 3.15.3, including ten task review
tests. The fictional CLI run counted one match, one wrong label and one
abstention among three accepted episodes. A fourth episode was rejected
despite receiving a suggestion. A separate all-rejected case reported zero
accepted tasks. The checks covered changed reference and map bytes, actor,
gap and revision mismatches, repeated or missing decisions, a map-assisted
review and a reused reviewer identifier. Session health stayed unchanged.

Two reviewers checked the implementation and its limits. This evaluation
cannot verify reviewer independence, tasks missed by episode detection
or accuracy across people. Those require separate labelled observations
and permission to use them. No recording or provider was started. Revert
the evaluation change to remove this command. Existing proposal and review
files retain their original format.

## Comparing activity maps on 19 December 2026

Two fictional maps each produced one match, one disagreement and one
abstention on the same three accepted episodes. Both also suggested a
label for a rejected episode. Comparing the totals alone concealed one
lost match and one gain. The new optional baseline comparison reports
both changes, counts the loss once and keeps rejections separate.

Both new tests first failed because the evaluator lacked a baseline input.
All 12 task review tests and all 48 Motion tests then passed on Python
3.15.3. The CLI rejected incomplete or changed baseline inputs. Checks
also covered swapped outcomes, map reviewer conflicts, an unchanged map
and silence on rejected episodes. Two read-only reviewers checked all
13 valid outcome transitions. No recording or map was changed by evaluation.

This is a local check on reviewed episodes. Independent labelling across
people, missed episodes and real task accuracy remain open. To roll back,
revert the paired comparison change and retain both reviewed maps and
the original reference outside Git.

## Typed object observations on 19 December 2026

Motion initially rejected a fictional request link carrying a count.
It now reuses scalar validation for event and object values. Two events
can refer to the same object at the same instant without duplicating an
identical observation. Review exposed a false conflict between equivalent
fractional UTC spellings. The regression test keeps both XES spellings,
combines the OCEL observation and rejects a one-microsecond difference.

All 52 Motion tests passed on Python 3.15.3. Checks cover late observations,
correction history, missing and conflicting declarations, signed zero,
receipt digests and refusal before export. Two read-only reviewers examined
the change. The selected macOS ARM64 Rust4PM bridge, SHA-256
`80797c491558d26263a54fc8c09479825f31d4d3b7479b148a0207e70b8f66db`,
preserved five scalar types and two count observations on one object
through OCEL JSON to XML and SQLite and back. XES retained the original
links through gzip. The test harness now locates its own fixture module
under isolated Python. The native check ran with networking denied.

The fixture covers the selected provider only. No additional native
capture or inference is enabled. For rollback, retain the original source
and receipts before reverting the change. Older readers reject links that
contain object attributes.

## Object relationships on 19 December 2026

The original exporter rejected both new relationship fixtures. After the
change all six object tests and all 54 Motion tests passed on Python
3.15.3. A late observation supplies a target. Replacing an event removes
its old relationship from the export but leaves the declaration in the
audit trail. Withdrawing the sole target stops export. Tests also cover
invalid original declarations, duplicates, self-links and the cumulative
limit across events.

With networking denied, the selected macOS ARM64 Rust4PM bridge
(`80797c491558d26263a54fc8c09479825f31d4d3b7479b148a0207e70b8f66db`)
preserved two qualifiers on one directed pair through separate OCEL JSON
roundtrips via XML and SQLite. Compressed XES retained the declarations.
These fictional cases do not establish general format support or a
relationship's validity outside the log. To roll back, preserve source
documents and receipts before reverting the change. Older readers reject
links containing `relationships`.

## Petri net coverage on 19 December 2026

Before this change the two new coverage tests failed because the report
omitted `model_coverage`. All 57 Motion tests then passed on Python 3.15.3.
Fixtures check alternate endings, unused transitions with duplicate labels,
zero-cost silent moves and unavailable alignments.

With networking denied, the selected macOS ARM64 Rust4PM bridge
(`80797c491558d26263a54fc8c09479825f31d4d3b7479b148a0207e70b8f66db`)
and the CLI agreed. Three fictional cases aligned and three were held.
One path cost zero. The second transition matched one observed completion
and appeared twice as a model move. One log move remained. All three
paths reached the reviewed final marking.

Counts depend on the selected cases and the returned paths. They cannot
establish reachability of other paths, model validity or real workflow
acceptance. To roll back, revert the coverage change. Retain the reference,
session and prior reports.

## Two-station FIFO handoff on 19 December 2026

All 61 Motion tests passed with Python 3.15.3. The fictional CLI case used
five effective starts, including a censored task. Motion emitted a headerless
numeric tape with SHA-256
`371ec4796c7174593feaf20da1de4cfa973bdda9cd4af9a0312fdb3458e233bb`.
Tests cover withdrawals, stale revisions, invalid station order, duration
bounds, subsecond offsets and the existing scenario and seed route.

On macOS arm64, the pinned Kairos source
`5562bbfc2da9a0149c94de60ace847809ebc103a` built offline with Rust 1.100.1
using `cargo build --locked --offline -p kairo-ecs-pdes --example track111_queueing --features pdes`.
Two separate Forge plans bound the source, reviewed selection, handoff,
tape and executable
`7f09e26a4e0d46a8b037aa8118e64f825d1f09ac963951733c197a4b5bf43227`.
With networking denied, `serial` and `pdes` returned identical traces.
Four finished and one abandoned at second 1. The customer whose deadline
coincided with a finish started service at second 5. Both queues drained.
The session head stayed unchanged.

This checks one explicit mapping and two executors on fictional inputs.
Real workflow fit, calibration and other platforms remain open. To withdraw
the adapter, revert its change and retain source revisions and run receipts.

## OCEL JSON field preservation on 19 December 2026

The previous bridge silently lost a fictional `review_note` at each of nine
tested locations. Comparing two imported logs could miss that loss. The
bridge now checks the supplied field names and array lengths against the
provider's own serialization before exporting. Optional collections can
still default to empty. No provider or dependency changed.

On macOS ARM64, Rust 1.100.1 built the locked 0.7.1 bridge offline. The
selected binary had SHA-256
`665740a76232d5bdbf1788cdadacfb9776d4f9c6edf54a5adedbfe40bfd5b06e`.
With networking denied, the native qualification script checked 11 positions
across the log, declarations, events, objects, attributes and links. All 33
conversions to JSON, XML and SQLite refused the extra field with exit code 1 and no
stdout. The sparse log with omitted collections passed. Earlier alignment,
XES and OCEL checks stayed green. A regression test distinguishes clean refusal
from partial output, a panic or termination by signal. All 62 Motion tests
passed on Python 3.15.3.

This checks field retention in the selected JSON profile. Value conversions,
duplicate keys, initial imports of other formats and other platforms need
separate evidence. To roll back, revert this bridge change and keep the
original inputs and receipts. Earlier builds can silently drop extensions.

## OCEL JSON numeric import on 19 December 2026

The prior bridge silently rounded `9007199254740993` to `9007199254740992`
in a declared float and turned `1e-400` into zero. Checking two parsed
values missed the loss. The first fix also rejected the representable
`9007199254740991` on JSON reimport. The bridge now uses the existing
serde_json library's raw tokens and float roundtrip support. A whole-valued
float must agree with the original decimal. The provider and lockfile
stayed unchanged.

Both reviewers identified a second conversion on export. The first build
wrote `9223372036854775808` as `9.223372036854776e18`, which the next call
refused. The same failure occurred at two to the power of 62. The bridge
now uses the provider's serializable OCEL with a serde_json formatter that
writes whole floats exactly. Other floats use the standard formatter.

On macOS ARM64, Cargo and Rust 1.100.1 built the locked bridge offline.
The selected executable had SHA-256
`45d3b36f17801c8df38a9f59e3a0adb337d478026345e4a91b3840235a0a18be`.
With networking denied, the native qualification script checked event and
object attributes. Nine loss cases across both attribute kinds and all
three destinations produced 54 refusals with exit 1 and empty stdout.
All 24 JSON controls retained their decimal values and float type on
export and again after a second bridge invocation. The 33 earlier
field refusal cases and all 62 Python 3.15.3 Motion tests also passed.

A separate fictional check used Python Decimal on 114 JSON examples near
powers of two and at exponent boundaries. All 46 accepted values matched
exactly and produced identical JSON bytes on a second pass. The other 68
inexact cases were refused. This finite sample does not
establish general decimal fidelity. Ordinary fractional float results retain
binary64 precision. Duplicate keys and initial imports through other formats
remain separate. To roll back, revert both numeric commits and retain the original
inputs and receipts.

## Event log conversion on 20 December 2026

At `65163b8`, the Motion CLI converted each of the four XES and nine OCEL
format pairs on fictional data. Each Workbench invocation preserved the
selected bytes and wrote the expected result and hash receipt. Changed
input, mixed formats, a lossy value and a reused run ID left no new output
and preserved existing files.

The previous bridge could accept an import warning, discard a field or
round the source value before it began comparing logs. The new checks
compare XML fields with the provider's accepted profile and SQLite cells
with the provider's own export. They use the existing locked versions of
quick-xml, flate2 and rusqlite. Both reviewers found that Rust4PM freezes
XES metadata at the first trace. Review also identified a colon separator
that could hide timestamp precision loss and overstrict treatment of
OCEL XML defaults. Both reviewers accepted the corrected behaviour.

| Check with the selected native bridge | Rejections |
| --- | ---: |
| Malformed XES and XML imports and repeated OCEL JSON keys | 42 |
| Whole-valued floats, timestamp precision and unrepresented XML fields | 69 |
| Missing or misplaced fields, duplicate declarations and gzip limits | 41 |
| Late XES log metadata | 16 |
| Changed or missing SQLite data | 18 |

Each of these 186 checks required exit 1 and empty stdout. The earlier
33 field and 54 numeric checks still passed. Controls included four early
XES headers, empty strings, all three OCEL XML defaults, indexed SQLite
data and an extra column that became a declared attribute. The 114-case
decimal comparison again accepted 46 exact examples and refused 68.
All 66 Motion unit tests passed on Python 3.15.3.

The locked builds ran on macOS ARM64. The native tests ran with networking
denied. Rust 1.99.1 used a fresh crate cache with the workflow's preparation
steps. Rust 1.100.1 used the existing verified archives. Their receipts
agreed except for the executable SHA-256.

| Rust | Executable SHA-256 |
| --- | --- |
| 1.99.1 | `f149cae157cf7335c5dc37b86934d808b66043c40ded6bdec9a1fe65312b9073` |
| 1.100.1 | `e5a79b11ad0960513a18a62979993b1f0a57b9a4a28b16938ccedb57f3185fc1` |

The old statistics checkout returned HTTP 404. The original public project
served the identical commit `85179f2aa80ba0be2bc0855c6c21d771c58264c9`
and tree `17c1ae9cf4e3c704a641256544789c960704458a`. Five upstream
interoperability tests and Motion's separate Mailweft and statistics checks
passed with Rust 1.99.1. Existing deployment limits still apply.

These examples cover a selected profile. Keep the original data. Floating
fractions still use binary64 and different SQLite layouts may be refused.
This evidence does not establish standards certification, executable origin,
managed-device acceptance or performance on personal data. To roll back,
revert the reviewed changes and matching workflow pin together. Preserve
existing receipts and source files.
