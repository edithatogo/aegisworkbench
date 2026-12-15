# Local verification record

Date: 2026-11-28 (Australia/Brisbane). Runtime: Linux, Python 3.12.14; Archive also Node 24.22.3. No native Windows/macOS, actual mailbox/calendar account, model inference or desktop recording was tested.

| Scope | Command / evidence | Result |
| --- | --- | --- |
| Archive full baseline | Child track `module_composition_20261128/evidence.jsonl` | 393 Python tests with 12 capability skips; 19 station checks; 96 JavaScript tests |
| Archive independent regression | `python -B -m unittest tests.test_module_storage tests.test_module_mcp -v` | 2 actual relocated/isolated subprocess tests passed |
| Knowledge | `python -B -m unittest discover -s tests -v` in child | 7 passed, including actual transactional/replay/withdrawal/scan/delta/read-only-health behavior |
| Forge | `python -B -m unittest -v` in child | 4 passed after independent receipt-order and ZIP reserved-path corrections |
| Motion native-free profile | Child acceptance and external schema validator | 3 passed, including corrected null task/provider response cases; XES and OCEL positive exports accepted and intentionally broken controls rejected |
| Parent integration and integrity boundaries | `python -B -m unittest discover -s tests -v` | 4 passed, including Knowledge → Motion → Forge and unchanged health database bytes |
| JSON Schema documents | `Draft202012Validator.check_schema` | Both schemas valid |
| Repository skills | Skill creator `quick_validate.py` | Three valid; process skill forward-tested with synthetic artifacts in a fresh agent context |
| Doctor | `python -I -B workbench.py --data-root <temporary-root> doctor` | Real gitlinks matched; capability results were reported without installs or native qualification claims |

Parent independent review reproduced four issues before correction: failed integrity still launching diagnostics, abbreviated root flags, directory symlink acceptance and writable health initialization. A focused re-review reran parent 4/4 and Knowledge 7/7 and found all four corrected.

Motion's external XES schema qualification initially failed and the exporter was corrected; its validator was not weakened. The published OCEL schema URL was unavailable, so the author's original specification PDF schema and its extraction provenance are recorded in Motion's `conductor/verification.md`. These are bounded structural checks, not formal standards certification.

Hosted CI, GitHub publication, the selected Python 3.15.2 distribution, actual provider dependencies and target-account policy remain separate gates. The source export includes no native runtimes or models.

Motion independent review additionally corrected explicit null task references and malformed Mailweft response objects. The provider adapter's output-size check is accurately documented as post-completion, with no memory/process resource isolation; native provider admission remains an open gate.

## Relocated distribution acceptance

The committed parent exported 710 regular source files with exact module revisions and SHA-256 inventory. The application directory was renamed to a path containing spaces. With `PATH` empty (so Git and optional tools were unavailable), the exported verifier passed, all four parent integration tests passed, and verification passed again with unchanged inventory. All test data stayed outside the application. The interpreter was the host's existing Python 3.12.14; no interpreter or native runtime was bundled or certified by this test.

Final child pins: Archive `313b52b4da30fc1ccfdc55842c201388cbea47d3`; Knowledge `990630d40c2e095b6f4d9284adefa7cdd8201dbe`; Motion `e0c79cc5ed1b7bc7e26eb087d6db859e9892b3ba`; Forge `1f806d938541e44b4158fdc7f26c541711670f44`. The parent revision is recorded automatically in each exported release manifest.

## Continuation: censored observation snapshots

On Linux, Python 3.13.5 and Git 2.47.3, Motion commit `89f007756be601ace1cbb7aa0297f4f565428063`
passed its four tests (no skips). The parent verified all four gitlinks and
passed its four existing cross-module tests (no skips). No native provider,
mailbox, calendar or target-device access was exercised. Archive remains pinned
at its prepared composition commit; GitHub main was independently rechecked
at `874685617389121d5e37ae2ef496e98577143f21`. The four new remote repositories
and Archive composition branch were not found. Hosted publication remains held.

## Revision 3: accepted Ponytail repairs

Date: 28 November 2026 (Australia/Brisbane). Runtime: Linux, Python 3.12.14,
Git 2.56.1; Archive JavaScript tests used Node 24.22.3.

| Scope | Result |
| --- | --- |
| Archive actual-process regressions | 15 focused composition/packaging tests passed. Unchanged relocated package starts with --verify even without -B; changed/missing files, missing/empty package manifests and empty source checksum templates refuse. |
| Archive final full baseline | 395 Python tests OK with 12 existing capability skips; 19 station tests passed; 96 JavaScript tests passed. Leak, profile, compilation, help and whitespace checks passed. |
| Knowledge | 10 tests passed, zero skips. Three new tests failed first; final checks include real HTML-only EML search, plain preference, malformed-body refusal, whole-page Graph atomic failure and private-root exclusion. |
| Motion | 4 tests passed, zero skips. Extended the existing negative test with three failing-before-repair ActivityWatch type cases; each now produces JSON ValueError/exit 2 with no output directory. Censoring/export behavior is unchanged. |
| Forge | Existing 4 tests passed, zero skips after replacing the hash loop with hashlib.file_digest; execution/receipt guards unchanged. |
| Parent | Four gitlinks verified and all 4 cross-module/integrity tests passed. |
| Independent review | Knowledge repair accepted after additional canonical-path controls. Archive/parent reviewer found startup bytecode writes, which were reproduced and repaired; independent fresh-package recheck then found zero .pyc files and an unchanged manifest. |

The interpreter fallback now points outside application inventory at
../runtime/python/python.exe. Its batch execution on Windows remains unqualified;
the package's relocated native-free acceptance is recorded with delivery artifacts.
The unused future artifact-reference schema was removed; the implemented tranche
schema remains. The five recommended cuts remove 29 source/schema lines before
counting the separate defect guards and regressions.

Current child revisions:

- Archive: 31f3b1a739369992d3aeb5c19574de29847d5267
- Knowledge: 8bf456b9055b853ecf185f8093349b862f0c0778
- Motion: 4e2700a648ff1e1bb3f726f1c1b0fab1b58abe83
- Forge: f0ab5cf00e9baa231c6fcbfdb76d29616b6aa83e

No personal source data, live account, model inference or native automation
provider was exercised. External XES/OCEL validators were not rerun because
exporters are unchanged. New hosted repositories, publication/CI and actual
standard-user device acceptance remain open. Archive records local repair
completion as T3; its hosted acceptance remains T4.

## Revision 4 — Knowledge and shared evidence

Linux / Python 3.13.5. Knowledge 18 tests passed, zero skips. Five new tests initially failed (missing functions/old record bound); the damaged-index negative control also failed before the refusal guard. Verified Graph scope/continuation, Gmail baseline/history/deletion and account checks, Google Calendar terminal sync token, 2,002-record FTS scale, current revision withdrawal, complete-scan missing proposals, and observed calendar union. Optional parser test verified explicit unsupported/failed status, not actual PDF/Office extraction.

Parent: six tests passed in the combined invocation before the tool timeout, and the existing seventh cross-module test passed separately (14.020 s). Tests include selected Motion and Forge evidence, tamper refusal, unselected collection exclusion, live Archive policy withdrawal, explicit derived-index repair with authoritative table rows unchanged, and existing integrity/replay tests. No hosted or independent reviewer acceptance claimed.

Native iCalendar packages were unavailable (PyPI acquisition failed); no custom recurrence parser added. Graph/Gmail/Google Calendar HTTP protocol logic was exercised with synthetic provider responses only. No real credentials, native accounts or actual model/device runs.

## R6 local Forge and composition verification

Linux, Python 3.13.5, Git 2.47.3, uv 0.10.0. Forge 11/11 tests passed.
The five initial new tests failed before implementation; extra regressions
reproduced empty existing ledger reinitialization and a newly occupied worktree
destination. Both passed after bounded repairs. A synthetic locked project
created its local environment offline without changing its lock. Real Python
Playwright 1.57.0 and Chromium 144.0.7559.96 executed the synthetic example as
uid 1000 with Chromium sandbox enabled; an exact repeat reused its receipt.
Parent targeted Forge→Motion→Knowledge plus damaged-ledger health regression
failed before timing propagation and passed afterwards. No actual agent,
Windows/UI, local model, user account or hosted workflow was exercised.
Forge commit: 96c5abeeb226a9adef7f74d21bb0e55966fca0f7. Other child pins unchanged.
Full-suite/export/restoration evidence accompanies the R6 delivery archive.

## R8 bounded advancement

Retained the four exact R7 child pins. Added parent-level extractive scoped graph context and candidate relationships, optional existing model-hybrid route, frozen-cohort per-case evaluation/guard and local bearer-protected console. Actual scikit-learn 1.8.0 on eight fictional labelled cases: TF–IDF/LSA/logistic pair reranker MRR@3 and recall@3 1.0; multinomial NB 7/8, logistic classifier 6/8. Authored smoke dataset, not an independent or production benchmark. Native generation runner prepared but not executed; no weights/runtime. Reviewed native process CLI contracts and smoke oracles; missing binaries prevent native execution. Windows device unavailable; readiness preflight is not qualification. Hosted publication blocked, no remote mutation. Remaining criteria in `docs/R8_ACCEPTANCE.md`; actual test logs accompany delivery.

## R10 workflow relocation and hosted provider follow-up

The owner expressly requested exact migration publication, owner coordination, workflow path migration and qualification before a history-preserving merge. The exact R9 history and all four imported module trees remain unchanged beneath the R10 follow-up. All ten remaining workflow definitions now exist at root. Static YAML parity compared triggers, job identities, permissions and pinned actions with the preserved originals. Measured mirroring explicitly holds on the old standalone-root snapshot boundary pending owner adaptation. The release preview builds both standalone Archive and complete Workbench source archives; no runtime binary distribution or release upload is claimed.

- #91: exact head `31dfbbf2c61d1298691d4885a663a21e20af5558`; offline-security cancelled, no submitted independent review. Coordination comment `7249376149`.
- #105: exact head `ac8c9c7f49a585da83476e7e534b1782d3e11b1b`; privacy check succeeded, Linux locked acquisition failed with `runtimes_complete:false`, Windows acquisition succeeded; no submitted independent review. Coordination comment `7249376555`.
- #107: exact head `ef6d951fbb269643ee5d9f048c6ad6c78deda5b4`; native Mailweft/Rust4PM five interoperability tests and direct synthetic OCEL known answer passed ([job](https://github.com/edithatogo/aegisarchive/actions/runs/46196894448/job/141140038734)). Receiving Workbench gate explicitly did not run. Coordination comment `7249376919`.
- #109: exact head `4b58bef89910c73a9e136c0eb3cfd02cff4b5afe`; [run](https://github.com/edithatogo/aegisarchive/actions/runs/46215355416) passed three native provider jobs. Dapane 79 native tests and valuation 150.00; Kairos two replays matched order [1,2,4,3] and summary hash `1d53b73b244a84de`. Pinned BGE (Q8 GGUF) on the eight fictional holdouts: recall@3 0.9375, MRR 1.0, nearest-label accuracy 1.0, median 9.91 ms. Scout (Q4_K_M GGUF) executed six generation requests with 0/6 exact matches; raw answers not retained (only hashes), so no diagnosis or promotion. No neural cross-encoder, generated-code execution, real-source evaluation or agent sandbox qualification. All fourteen required check contexts succeeded on #109's provider-only Archive head, not the imported monorepo.

Authenticated exact-history transport remains unavailable here. Do not claim the migration is published, protected receiving-head CI ran, the other owners have acknowledged the handoff, or that managed-device/native agent acceptance is complete.

## Local R11 intake after the privacy merge

The R11 Git bundle downloaded from the producing ChatGPT conversation matched
SHA-256 `a1668902fb954c9cdd3a871522f6ab8af75789cca46d4b890b207e7efda96eef`.
Git verified commit `e09d437680e8e8c5843b6b10429eb9f8b5415cd3`, all five
original heads and four initial import trees, 396 reachable commits and zero
gitlinks. The redacted Gitleaks scan reported zero findings in the incoming history.

Local receiving commit `e861615e5671f3aaf313318580368e9e52015d77` has R11 and
main `46b642cd0b9c0d459f3f09292e02994c356d67e2` as parents. It carries the
merged privacy pin from PR #105 and the archived workflow receipts into the
relocated Archive module. The root staged checks reuse the exact configuration
from main. A trailing blank line was removed from the inactive nested workflow copy.

Local macOS Python 3.15.2 with a physical temporary directory passed 29
Knowledge, 10 Motion, 11 Forge and 24 Workbench tests. The receiving Archive
baseline passed 395 Python tests with 12 capability skips, 19 station tests
and 96 Node tests on Node 26.13.1. Profile, identifier, CLI help and workflow
lint checks passed. The first macOS run used the default temporary-directory
alias and exposed path assertion and strict symlink checks. The rerun
selected the physical path without changing the source guards.

The original publication gate names the earlier main revision. This intake
is local. The receiving workflow still needs the Python 3.15 Atheris
qualification, related PR reconciliation and its own GitHub and native
acceptance.


## Issue 108 receiving branch

The owner authorized the draft transfer against current main on 29 November
2026, followed by qualification and merge-commit integration. The receiver
incorporates base `1a99528e835ef44b564b0b359df3c7234deeb29e`; bundle
head `e09d437680e8e8c5843b6b10429eb9f8b5415cd3` remains exact ancestry.
Knowledge and Forge retain their prior trees. The optional macOS Study code
now lives with Motion. The Archive CLI and Conductor records moved with
Archive. Three snapshot files from #107 match the live Motion module bytes,
and the receiving workflow now calls those live files. The #109 assay uses
the same frozen cohort and model inputs at their relocated paths.

#105 is merged at `46b642cd0b9c0d459f3f09292e02994c356d67e2`. Its privacy
workflow and action pin are unchanged. #91 is held by its owner while the
locked image findings and isolated runner are addressed. Python 3.15 fuzz
and optional native packaging are tracked separately in #112 and #113.

The clean nested mirroring snapshot passed after the repair, and all 28
mirroring tests passed, including existing receipts from the standalone
layout and hidden source-change refusal. The macOS signed Study build
passed timing, review, storage, report and permission checks via the CLI.
On Python 3.15.2 the receiving suite passed 29 Knowledge, 10 Motion, 11
Forge and 24 Workbench tests. Both Workbench and standalone Archive source
archives matched their repeated builds. Hosted and device acceptance
remain open.

## Issue 108 hosted qualification update

The authenticated draft [PR #114](https://github.com/edithatogo/aegisworkbench/pull/114)
began at `54e31a1fe80a6692526f3d3008f280d6e09c1ae4` with all five original
heads reachable. A fresh remote clone verified the exact R11 ancestry.
The repository rename preserved GitHub repository ID `1357780061` and
the 14 required checks in ruleset `22326769`.

The owner merged #91 at `1891f524f5b9ea05856d84decf7b314339977478`.
The receiving branch preserves the merged caller with `enforce_ai: false`.
Offline enforcement remains held pending isolated runner and image
qualification. The #105 privacy caller remains byte-identical to its
merged version. The #112 Atheris runner passed on Python 3.15.2. Eight
source, lock and test files from #113 match the qualified portable files
after relocation into Archive. #113 passed all 14 required checks and
merged at `2cdca620a47f4129c414c0a99b5d3edca249f73e`.

The hosted Windows test verified a medium-integrity standard-user token,
the Workbench launcher and Archive CLI at `f3581b746bbd5627ec8c79687b965c04bf99470e`.
Release preview built both source archives and their provenance. Codecov
accepted the report after the rename. These receipts identify their
tested revision. [Windows acceptance](https://github.com/edithatogo/aegisworkbench/actions/runs/46261901975)
· [Source preview](https://github.com/edithatogo/aegisworkbench/actions/runs/46261901530)
· [Coverage](https://app.codecov.io/github/edithatogo/aegisworkbench/commit/f3581b746bbd5627ec8c79687b965c04bf99470e)

Independent review found that resolving the Archive directory could widen
the selected catalogue scope through a linked directory. The regression
failed on `f3581b7` and passed after adding a guard for the nominal Archive
directory while retaining canonical naming for valid Windows paths.

Three Archive CLI station fixtures timed out on hosted macOS at
`f3581b7`. The first listener used the standard HTTP server and performed
a reverse name lookup. A denied reverse lookup reproduced the startup
failure locally. The fixtures now use the existing numerical-loopback
server used by the real Archive station.

The root workflow audit disabled checkout credential persistence after
[alert 25](https://github.com/edithatogo/aegisworkbench/security/code-scanning/25).
The pinned action, permissions and job name are unchanged. The isolated
workflow scan went from one result to zero with ignores disabled.

## Issue 108 merge verification

PR #114 passed all 14 required checks on
`835deb1e2d89b8745e4f7fe4201898f3d15643c0` and merged at
`487b3eda7d9202eec3db552230309f8c4a55daf1` with the same tree. Both
merge parents, the exact R11 commit and the five original heads were
verified. Ruleset `22326769` retained its 14 required checks.
[Merge and checks](https://github.com/edithatogo/aegisworkbench/pull/114)

The module, browser and measured-mirroring matrices passed on the receiving
head. Code scanning reported zero findings for the PR. The hosted Windows
standard-user receipt verified a medium-integrity token and both launchers.
Two builds of the Windows USB package from the same pinned Python 3.15.2
archive verified 132 immutable files and produced the same archive digest
`2a95693534369f7556944fad63ec3749714865ebe6ea62670917f2cd86809bed`.
[Module acceptance](https://github.com/edithatogo/aegisworkbench/actions/runs/46263430457)
· [Browser acceptance](https://github.com/edithatogo/aegisworkbench/actions/runs/46263430456)
· [Measured mirroring](https://github.com/edithatogo/aegisworkbench/actions/runs/46263430494)
· [Windows standard user](https://github.com/edithatogo/aegisworkbench/actions/runs/46263621144)

The receiving Mac full-native attempt reached the Deep model's 300-second
deadline while the other 13 checks passed. A Mac-only retry was dispatched
on the identical merged source tree. This is separate from the three-OS
module and browser checks. [Mac native retry](https://github.com/edithatogo/aegisworkbench/actions/runs/46264249484)

## Archive diagnostics and local transport

OpenGrep 2.0.0 reproduced 21 findings on the 99 original Workbench scan targets.
The repair limits WARC warnings to failure types and record numbers, reports
fixed or typed status fields, and binds authenticated station requests and
offline replay to the local origin without following redirects. The
Node capture console retains its existing validated numeric station URL.

Python 3.15.2 ran 398 Archive tests with 12 capability skips and passed the 19
station checks. Node 24.22.3 passed all 102 Archive JavaScript tests, including
native capture, checkpoint recovery, and the off-origin rejection control. CLI
help, profile and leak checks passed. The source parent remains the rollback
point for this repair.

## Workbench Conductor root — 8 December 2026

Base `5284e42ab03af3b942de91e4ccfab120cd0c5174` was synchronised with remote
`main`. The monorepo migration moved Archive's Conductor context into its
module. The Workbench root still held a delivery roadmap and an accessibility
track, so the root needed its own index, context and registry.

The [root index](./index.md) now opens both the Workbench planning records and
the existing module entry points. On repo-local CPython 3.15.2, the installed
setup probe reported all five setup artifacts and no remaining setup step.
The status read followed the registry to the [accessibility plan](./tracks/accessibility_statement_20261129/plan.md)
and found one pending acceptance task. The Workbench and Archive index links
resolved. The Archive issue form parsed with its existing field IDs and labels,
and its backlog, contract and sample track paths resolved.

The accessibility statement is on `main`. Its recorded acceptance still needs
reconciliation against AC3. Reverting the documentation change restores the
previous root layout while retaining the synced module trees.

## Archive terminal parity — 8 December 2026

The requested console actions use the existing crawler, station and WARC
reader. The [action map](../modules/aegisarchive/conductor/tracks/archive_console_parity_20261208/action-map.md)
records the terminal commands, synthetic evidence and remaining boundaries.
The broader consolidation track retains its own original map and scope.

On repo-local CPython 3.15.2 and Node 24.22.3, the Archive baseline passed
400 Python tests with 12 capability skips, 19 station tests and 112 JavaScript
tests. The console suite passed 12 tests; the leak, CLI help and profile checks
passed. One new robots-policy fixture timed out on its first run; later isolated
and full runs passed without extending its timeout. Its cause was not proven.

In a clean checkout of `3821b578825fa4ef09e8cdfb76a6890d55ec262a`, Workbench
tree verification returned `ok: true` for Archive tree
`f71ed9dbd00ea6f594c5d7555c6c96089e3cb017`, and all 32 root synthetic tests
passed. The acceptance log SHA-256 is
`d859e8da3c859dcbe82cc90a42a47d83b5a2d8570235b96301b303559d642ecd`.
The completion commit adds Conductor records only. Target-device, browser
accessibility and hosted acceptance are not established by these local tests.
The source-layout adapter requires Node and is not in the standalone Python
wheel. The rollback base is `4fa24ea87fecb3e65379207f864ff02bd06bbafd`.

### Documentation catalogue and review

Both documents below are locally authored, unissued editions as committed in
`59d7adf1e8dc73ff3056a0549aef38ffa179dc95`, catalogued on 8 December 2026.
The date is the catalogue date, not an external publication date. Their source
is the maintained repository; the exact saved editions are identified by SHA-256:

| Document | SHA-256 |
| --- | --- |
| [Archive CLI guide](../modules/aegisarchive/docs/CLI.md) | `d84a02cff8f91d39b4a5734c079c4b9b7b23b8809f090aa0c6b6a2e623e2a477` |
| [Console action map](../modules/aegisarchive/conductor/tracks/archive_console_parity_20261208/action-map.md) | `c45c74811b63306503b59b122c1361e48cc2ed67f02b8b7c5fbcbbac764e7a5d` |

CiteWeft's deterministic core at `e6a7fd88c4b1dc767953014c581abae21f8effa1`
reported no numbered references or callouts and `reference_section_not_found`
for both. Its preview has no Markdown document adapter or CLI, so those results
do not extract Markdown links. Sourceright 0.1.20 detected no sources and raised
126 and 33 provenance issues respectively; its automatic results do not resolve
this format. A manual link check resolved all three local links, checked the
[Fetch Standard](https://fetch.spec.whatwg.org/#http-cors-protocol) source and
traced the CORS behavior to the existing implementation and tests. The action
map identifies the local tests for its operational claims. The machine
diagnostics remain in the local receipt for later format-aware reconciliation.

The AuthenText 3.3.0 technical guidance at
`d4a5a6928bd5a7397f1947c130d71763375521c7` informed a contextual review of the
prose and technical literals; no material editorial finding required a change.
Repo-local Textstat 0.7.13 used `en_AU` on prose excluding headings, lists,
tables, code fences and inline code. Link labels were retained. The guide's
591-word selection scored 56.73 Flesch and 8.17 Flesch-Kincaid grade; the
map's 94-word selection scored 29.83 and 12.99. These scores are advisory.
The exact selections, extraction script, tool outputs and checksums are retained
locally under the Git common directory in `aegis-cli-parity-20261208/`.

## Archive parity functional closure — 8 December 2026

The [current action inventory](../modules/aegisarchive/docs/CONSOLIDATION_CLI_PARITY.md)
and [CLI guide](../modules/aegisarchive/docs/CLI.md) describe the local
implementation and its presentation boundaries. The terminal can export
receipt-backed or in-memory WARC/CDX bytes, select profiles, restore explicitly
selected station settings, show bounded activity and diagnostics, and navigate
saved records. GUI and terminal quick-target, preservation and CSV behavior
share the documented checks. The consolidation receiving track remains open
for its existing owner and hosted/device acceptance. The source-layout console
is not in the standalone Python wheel.

At clean checkout `dff2474c3c4974e23256d9c63afe9a5c2b5ed2b1`, CPython 3.15.2
and Node 24.22.3 passed 402 Archive Python tests with 12 capability skips, 19
station tests, 128 JavaScript tests and all 32 root integration tests. The
Workbench integrity result was `ok: true` with Archive tree
`8891e5d911bb51df445f20aa7b0f66a1f3d0a9f3`. The Archive and root test log
SHA-256 values are `7593b3917e5f99a77e163a68262e5d618287d07ace402251954a56ff87703544`
and `e25795ecab9b23120cd9e1a1e482562d59949dc029f6a5042b668bdcbb8a885b`.
The completion record changes documentation and Conductor evidence only.

For a separate native-interface check, two internal-browser tabs displayed the
same fictional WARC and both visibly cleared after the replay server received
Ctrl+C. The browser inspection interface did not expose service-worker
registration readback; the worker/client fixture verifies the unregister call.
The updated automated browser scenario, browser accessibility, hosted runs and
other target-device checks remain unqualified. Background browser suspension can
delay the cleanup. The rollback base for this local closure is `300ced9`.

### Documentation catalogue and review

The following locally authored, unissued editions were catalogued on 8 December
2026; the date is the catalogue date, not an issue or publication date. Their
maintained repository locations and saved-byte fingerprints are:

| Document | SHA-256 |
| --- | --- |
| [Archive CLI guide](../modules/aegisarchive/docs/CLI.md) | `d6fe79bce199ae637b52a5f7847cb3cfbc66a94360bed5a9958596d496e4e0a7` |
| [GUI to CLI action inventory](../modules/aegisarchive/docs/CONSOLIDATION_CLI_PARITY.md) | `7ffbda4a351cd987a19328ca2ce0f6b4d0e005bad8c2441d81c2ce50daf2d878` |

CiteWeft's deterministic core at `e6a7fd88c4b1dc767953014c581abae21f8effa1`
found no numbered references or callouts and reported `reference_section_not_found`
for both Markdown files. It does not extract Markdown links. Sourceright 0.1.20
detected no sources and reported 197 and 237 provenance issues; those machine
diagnostics remain unresolved for this format. A separate local check found all
17 relative link targets, with fragments reviewed in context. The Fetch Standard
and PR 114 were checked through their official sources; implementation claims
were compared with the linked source and synthetic tests. The inventory check
matched 37 static IDs, 31 handlers, four links and seven generated-control markers.

The AuthenText 3.3.0 technical guidance at
`d4a5a6928bd5a7397f1947c130d71763375521c7` informed a contextual review of prose
and technical literals. The review clarified that an explicit profile request
returns profile contents and distinguished visible browser cleanup from worker
registration readback. Repo-local Textstat 0.7.13 used `en_AU`, excluding
headings, lists, tables, code fences and inline code while retaining link labels.
The guide's 1,093-word selection scored 52.45 Flesch and 9.14 Flesch-Kincaid;
the inventory's 564-word selection scored 45.32 and 10.12. Scores are advisory.
Selections, scripts, tool outputs, links and test logs are retained in the Git
common directory under `aegis-parity-closure-20261208/`.

## Archive installed console distribution — 8 December 2026

The selected contract packages the existing console adapter, its required
project-owned JavaScript and profile data in the Python distribution. Installed
`aegisarchive-console` requires Node 24 or later; the Python package has no Python
runtime dependencies. `aegisarchive-station` starts the existing station headless
with an explicit data root. The installed wheel does not contain the graphical
console or MiniSearch code. The [CLI guide](../modules/aegisarchive/docs/CLI.md)
records commands, test prerequisites and the relocation boundary. This
supersedes the earlier source-layout-only distribution note.

At clean commit `b83079ad730abf992775029b95864c889bb14205`, a Git-based source
distribution and a wheel built from it passed the three distribution tests. The
tests installed into a fresh Python environment, validated profiles through the
console and MCP, captured fictional loopback content, exported WARC and CDX,
and repeated validation, lookup and capture after moving the environment and
using its relocated interpreter. They also checked the editable install, absent
or old Node, installation-tree output refusal and the source licence. The
generated environment scripts retain their original interpreter paths and must
be regenerated after a move. The test used macOS, Python 3.15.2 and Node 24.22.3;
other platforms remain unqualified.

The local sdist SHA-256 is
`5b1cfc6125e41d73f65da0ecb27615b74345a5395eca9c19851bc2782e62b43c` and the
wheel SHA-256 is
`663c55c3662cf9d747aaa61c31478b728b94988ec34f05dabb9d8cb78c71ed6e`.
Their `0.0.0` version is the existing untagged-build fallback; these are local
qualification artifacts, not a published release. The package test log hash is
`8677f18da99b1310e8d1509dbb65e6297b9ec78abe1f72100d075fa0faca86fd`.

The earlier module baseline passed 404 Python tests with 12 capability skips,
19 station tests and 128 JavaScript tests; the subsequent startup message and
licence/package changes were covered by the focused distribution tests. At
`b83079a`, all 32 root integration tests passed and Workbench integrity returned
`ok: true` for Archive tree `fac7e1dd2f33f1cb1182f174a2e8bb80adac0afb`. The root
test log hash is `e75307799df4d8f90a28ef3b4c427a418000258fb178cc5139d63a4a6dc24871`.
The final record changes documentation and Conductor evidence only. Hosted,
target-device and receiving-owner acceptance remain separate; rollback is
available at `8e03579e97ee0fc04dabc55400d9af0230d71058`.

The Git-based source distribution contains the existing MiniSearch 7.1.1 file.
Its retained MIT licence was copied verbatim from the official npm archive
`minisearch-7.1.1.tgz`, SHA-256
`e8922b3d466e1af063f7508331d785d314e5f9cbeaf69ae4be6b5f58e27d9ea7`.
The licence text SHA-256 is
`70d37354d6395629fb99edb28cb37a5d356ffa24a48cd02a5def5b83a300a899`.
Project-owned code remains Apache-2.0; package metadata identifies the
combined source distribution as `Apache-2.0 AND MIT`.

### Documentation catalogue and review

These locally authored, unissued editions were catalogued on 8 December 2026;
the date is the catalogue date. Their repository locations and saved-byte
fingerprints are:

| Document | SHA-256 |
| --- | --- |
| [Archive README](../modules/aegisarchive/README.md) | `9ad17754f04657234603094cf118c1e7f454cf0fa55149d00749bd2132e04a32` |
| [Archive CLI guide](../modules/aegisarchive/docs/CLI.md) | `99f7461167fa719b363b12ab02bb66c14c5dad277fac3aa9e4f7f5af76658e62` |
| [GUI to CLI inventory](../modules/aegisarchive/docs/CONSOLIDATION_CLI_PARITY.md) | `2d22cd16fec8e88ff954105d881558aac2f47ea3ea5521178725a4d28a8c3949` |

CiteWeft's deterministic core at `e6a7fd88c4b1dc767953014c581abae21f8effa1`
found no numbered references or callouts and reported `reference_section_not_found`
for each Markdown file; it does not extract Markdown links. Sourceright 0.1.20
detected no sources and reported 125, 238 and 241 provenance issues respectively.
The diagnostics remain unresolved for this format. A separate check resolved
33 local link targets; three existing GitHub-relative badge paths were classified
separately and their live endpoints were not rechecked. Package and licence
claims were compared with the saved artifacts, source and official npm archive.

The AuthenText 3.3.0 technical guidance at
`d4a5a6928bd5a7397f1947c130d71763375521c7` informed a contextual review; the
guide now distinguishes the installed package tree from the surrounding
environment and states the script-relocation limit. Repo-local Textstat 0.7.13
used `en_AU`, excluding headings, lists, tables, code fences and inline code while
retaining link labels. The README's 362-word selection scored 34.31 Flesch and
11.12 Flesch-Kincaid; the guide's 1,329-word selection scored 50.64 and 9.43;
the inventory's 594-word selection scored 43.90 and 10.34. These scores are
advisory. Artifacts, selections, checks and logs are retained under
`aegis-installed-console-20261208/` in the Git common directory.
