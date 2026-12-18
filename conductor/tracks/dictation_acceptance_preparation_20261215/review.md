# Dictation acceptance preparation review

## Initial review of PR #152

This records review of preparation changes based on received source
`069f2e6c047d255719e4b4112df511a608f8da1d`, first published as
`d28a76115657f75fff59216f902a1329c5766cb4` in PR #152. The integrator must add
the final committed source and hosted evidence before treating this as a
received result. Native Windows builds, actual rendered-browser qualification
and the CPU comparison are pending. G2 remains unchanged and unverified.

## T1: evidence exports

The implementation agent checked the production UI handlers and the updated
browser acceptance assertions. Explicit downloads reuse the prepared WAV and
existing Blob download mechanism. The raw-result envelope preserves the ASR
result, source hashes and `document.reviewed: false`, including empty results.
Draft edits, formatting and document review do not alter that raw export.
Reviewed-document exports retain their existing review gate. Clear resets the
new controls; no automatic save or leave-page-warning bypass was introduced.

Focused local checks under the prepared Python 3.15.3 runtime and existing Node:

| Command | Actual result |
| --- | --- |
| `node --test modules/aegisarchive/tests/js/dictation_ui.test.js` | 5 passed; the same five cases initially failed against the missing controls |
| `.venv/bin/python -I -B -m unittest discover -s tests -p 'test_dictation_ui.py' -v` | 11 passed |
| `node --check scripts/dictation_browser_acceptance.cjs` | Passed |
| `git diff --check` | Passed |

The Node cases exercise the real production handlers with deterministic browser
API boundaries: exact WAV preservation, raw results before and after edits,
empty recognition, Clear/reset, and failed recognition. They are not rendered
browser evidence. The local Chromium launcher has no underlying executable;
no substitute browser was installed and no local browser pass is claimed.

The upstream/provider agent independently reviewed the T1 UI and browser diff,
reran the five handler tests successfully, and confirmed that the 11 distinct
browser checks match the qualifier's strict contract. No blocking raw-versus-
reviewed, privacy or lifecycle finding remained. This source review does not
establish browser-internal storage behavior.

The hosted browser contract now requires 11 checks, adding prepared-WAV
preservation, unreviewed-result preservation and an explicitly synthetic empty
result. The receipt records exactly one native ASR request and one synthetic
ASR response. Synthetic media and responses remain software checks, not
physical-microphone or clinical evidence.

## T2: independent comparison and native-provider review

The UI implementation agent independently read the integrator's
`scripts/compare_dictation_cpu.py`, native import inventory observation,
provider profile and packaging validation changes. No material correctness
finding remained in that reviewed diff.

The comparison binds both provider manifests, the same upstream source and model,
the fixed public fixture and settings, and each native executable identity. It
retains attempt failures, rechecks package/provider inventories and assigns a
passed result only after scratch cleanup. The exact Windows DLL inventory is
shared by preparation and package validation; missing or additional native
payloads are refused. Import observation covers every manifest-bound native
image. The bounded native process keeps a fixed CPU backend mask and excludes
external backend environment injection.

The stated limits are appropriate: one ordered timing pair with no controlled
cache/warmup or statistical generalisation; declared import names without
observed loaded-module paths or clean/managed-device qualification. Local tests
and source inspection do not establish actual Windows dispatch selection or
performance. Those conclusions require the source-bound hosted run.

## T3: independent workflow and paired-package review

The UI agent independently reviewed the candidate workflow, paired Workbench
qualification helper, its tests and distribution instructions. The focused
command below passed all nine cases:

```bash
.venv/bin/python -I -B -m unittest discover -s tests -p 'test_qualify_dictation_workbench.py' -v
```

Ordinary pull requests retain the three-platform reference recipe. Candidate
retention requires an explicit input, the named repository and a hosted Windows
runner, and occurs only after the package/ASR/browser and selected comparison
checks succeed. Diagnostics remain available on failure. The source checkout
must match the requested full SHA; direct manual invocation also binds its event
SHA. A reusable caller's event SHA is recorded separately. The operator must
review and pin that caller's reusable-workflow reference to the same source;
the caller's event SHA is not proof of the called workflow version.

The reusable input surface does not expose standard-user account creation or
the archived diagnostic. The paired helper reuses core qualification, accepts
only the fixed public audio hash, checks both source/runtime inventories and
the complete ASR identity/settings, and preserves failed status when inventory
verification or cleanup fails. No private recording input or raw transcript is
added to its receipt. Runtime licence bytes and notice conditions are checked
before success-only delivery; full Workbench and standalone scopes stay distinct.

One evidence wording finding was sent to the integrator before protocol freeze:
the workflow qualifies the dispatch candidate before preparing the conservative
build and timing the ordered pair. The protocol must state this actual order
and prior candidate execution, rather than imply an unexecuted/cold candidate.
This does not change the single conservative-then-dispatch timing pair or its
absence of cache control. No code blocker was found in this review.

## Remaining verification

The protocol and receipt now state the preceding candidate execution and cache limits.
Final source binding, corrected hosted native/browser results, the CPU
comparison and receiving review remain pending.
The deployment track retains its attended device, physical-microphone and
representative-documentation acceptance requirements.

## First hosted review and corrections

The clean first-published tree passed the root acceptance command: 191 tests,
one existing optional skip. Its prior dirty-checkout failure is preserved.
The Archive and root source checks do not establish a native device result.

Run `49532149214` retained three platform failures. Native builds, identical
assemblies, real CLI transcription and ten browser checks passed; the last
`synthetic_microphone` check failed on Linux, macOS and Windows. The qualifier
correctly refused these incomplete browser receipts. The new harness-only
playback Blob fetch was replaced by an ordinary download and an actual-byte
hash comparison under the unchanged CSP. The original privacy-safe failure
category does not recover the exact exception, so the Blob-fetch explanation
is an inference. All eleven checks and actual/synthetic ASR counts remain
required. Syntax and targeted contract tests pass; corrected hosted execution
remains required.

Run `49532149095`, job `152498964601`, stopped at a stale exact source hash
before model acquisition or inference. The shared process helper changed only
to fix the bounded ASR backend mask to CPU; the benchmark uses its unchanged
unbounded invocation branch. The workflow now binds the reviewed helper SHA-256
`534c10a2a0e2d12270afb82450abdfb1ea6fd551a2690c5f1eddcfe81141f72a`.
The model pins, benchmark source, cases, settings, assertions and hash checks
are unchanged. This repair requires its own successful hosted run.

Run `49532149085` failed its strict supplemental scanner receipt. The hosted
wrapper discarded the nested report. An isolated reproduction on exact source
`d28a76115657f75fff59216f902a1329c5766cb4`, the same pinned OpenGrep 2.1.0 and
central action source reproduced exit 2: one rule/file timeout on unchanged
`modules/aegisarchive/tests/js/archive_console.test.js`. This identifies a
reproduced cause, not the unavailable original hosted nested diagnostic.

The pinned scanner documents `OPENGREP_TIMEOUT` and a five-second default.
One complete comparison run with only `OPENGREP_TIMEOUT=30` passed the unchanged
central receipt validator: all 114 rules loaded, all 62 JS/TS targets scanned,
zero analysis errors and the same 22 advisory findings. The consumer workflow
now sets that finite per-rule/file budget. Strictness, rule/source coverage,
timeout-count threshold, one scanner worker and the 600-second profile process
bound remain unchanged. No finding is suppressed and no rule is edited.
Hosted execution must still verify this consumer configuration. Scheduling and
cache variation are uncontrolled; the successful follow-up measured that rule
at 2.205 seconds, so it does not prove the larger budget alone caused success.

The first retained turbo/dispatch candidate operation, run `49532471033`,
failed before its browser check at `launcher_transcription` with exit 2.
Its native build, two identical archives, CPU device probe and declared-import
observations for all thirteen native images passed. No candidate was retained
and no CPU comparison or Workbench dispatch ran. The original launcher wrapper
does not preserve the nested cause; this failure is distinct from the ordinary
browser harness failure and remains under investigation.

## Dispatch startup repair

Two independent source reviews traced the pinned CLI's normal batch path to
model loading without the dynamic-backend initialization required by its own
public API. The device-list command initializes backends in a separate process;
its success does not initialize a later transcription process. The dynamic
build disables static CPU registration, explaining the incompatibility.
Windows default discovery resolves the containing native DLL's directory, so
changing the private audio working directory or inheriting backend search
paths is neither needed nor justified. The old receipt's discarded native
error remains unknown; the source defect is independently established.

The repair applies only when preparing `windows-dispatch`: one checked call to
the maintained `transcribe_init_backends_default()` after normal logging setup
and before model/device use. The original upstream archive and model locks stay
unchanged. Exact source identity is:

| Item | SHA-256 |
| --- | --- |
| Original `examples/cli/main.cpp` | `10ff49ba19f8f42abbb0f71d3fd32ba6198d3e1c2dce7d2870c35e01552549eb` |
| Prepared CLI source | `61435000a07dd87be5cb3421abb37478fccedd7c9e2eb313241b91daecbfcfe3` |
| Canonical unified diff | `c0b30281ed03269a1e1236c631720b65f06828027af9bc8fa07884b8bd75f7b6` |

The provider records `transcribe-cli-dynamic-backend-init-v1` in
`provenance.source_patches`; conservative preparation records no patch.
Preparation refuses unexpected input or patch output, and packaging/comparison
require the exact profile declaration. Receipts and the candidate README expose
the patch alongside the base upstream revision. The comparison protocol now
describes both prepared recipes explicitly before the first timed pair, which
has not yet run. No inference or compatibility pass follows from source review
alone; the corrected native operation remains required.

Independent review of the final patch found no material issue. Exact-archive
offline checks matched all three hashes, refused repeated application and kept
conservative bytes unchanged. Eleven provider tests and 48 root focused
contracts passed (13 package, 23 standalone qualification, nine Workbench
qualification and three comparison tests). YAML structure and whitespace checks
passed. The previous benchmark and scanner repairs also passed their hosted
checks at `61f49e3b795c830fdec12d270e109dfd77335169`; these are separate from
the still-pending corrected dispatch operation.

## Replacement export review — 15 December 2026

The earlier pending statements describe their recorded stages. The corrected
[operation 49536576316](https://github.com/edithatogo/aegisworkbench/actions/runs/49536576316)
subsequently passed at `d7cf9ceeff5ed164d4ba7916fc7f0f3d17253cea`: standalone
native execution, all 11 browser checks, declared imports in 13 native images,
repeated assembly, actual Workbench transcription with shared speech assets,
inventory checks and cleanup. Its conservative-then-dispatch pair measured
265.740 and 18.800 seconds for the 11-second public fixture. These results remain
bound to that source and their stated scope; G2 remains open.

A later independent code and inventory review found a material delivery issue
addressed by the separately owned [PR153](https://github.com/edithatogo/aegisworkbench/pull/153)
at `c4d743eb9e0ba2422040773284bf893abae3154e`. The verified d7 Workbench manifest
includes 43 files covered by that change's historical-evidence export exclusions.
Their hashes match the retained Git blobs or exact Windows CRLF representation;
19 contain the local-path pattern targeted by the export repair. The strict
standalone Dictate allowlist contains none of those records. Both packages do
contain Archive's licence with CRLF line endings rather than its canonical LF
Git bytes. The runtime licence is a separate, unchanged input. The large
candidate ZIP was not downloaded for this review; the content proof binds the
independently verified diagnostic manifests to the retained source.

The reviewed dependency is adopted locally with both histories preserved;
this records neither PR153 receiving nor its check outcomes. The paired
delivery must be replaced from the committed combined source. Existing d7
passes and earlier failures remain historical evidence, and replacement checks
and receiving remain pending. T3 and T4 are still in progress.

The [prospective replacement note](replacement-candidate-protocol.md) retains
the frozen comparison protocol and every existing workflow gate. One fresh
mandatory pair will be recorded for the replacement source, separately from
the original result, including any failure or slower measurement. There is no
pooling, best-result selection, new threshold or archived clinical-diagnostic
rerun. Original G2 requirements, packet and workbook remain unchanged.

## Replacement failure and missing diagnostics

The replacement operation `49546006465`, job `152547338865`, at
`1e92f09f34ffffe4f4d452d9c4ca5cb18240ee90` passed native preparation, repeated
standalone assembly and relocated native/browser qualification. Its comparison
then failed at `conservative_transcription` with a child exit of 2. The outer
600-second process timeout did not fire. The dispatch comparison, paired
Workbench qualification and success-only candidate upload were not executed.

The independently downloaded diagnostic artifact `16883602568` is 25,365 bytes,
SHA-256 `2ecbe3b084b95152a5696ae470aa68650f3a7a3178dc9dd2da731eae44ea9a89`.
Its nine members bind the source, model, startup patch, native/browser checks
and the single failed conservative attempt. Standalone native CLI elapsed time
was 30.547 seconds. Both standalone licence entries now match canonical Git LF
bytes. Workbench export omission remains unverified because its step did not
run. The content-free failure index is SHA-256
`6b8d8205344f86bd7b660b821378422160ad9ca999a80f1d42d71486ccbff5bd`.

The shared wrapper discards captured child error output, and the comparison
retains elapsed time only on success. Those missing observations prevent a
supported diagnosis of the inner failure; no inner timeout or content error
is being asserted. The [prospective diagnostic repair](diagnostic-repair-protocol.md)
keeps all settings, limits, assertions and frozen protocols unchanged. Only
after the bounded diagnostic repair is reviewed and published may one further
operation obtain the missing evidence. Another failure ends candidate attempts
for this lane; failed attempts and incomplete package acceptance stay visible.

The repaired helper accepts only the existing CLI's exact one-line safe error
category when exit code is 2, stdout is empty and stderr is bounded to 256
characters. All other child output is classified without copying it. A
`RuntimeError` subclass retains exit code, measured failed CLI elapsed time
and safe category; the comparison records these fields and re-raises before
any second attempt. Successful parsing, all assertions and both limits are
unchanged. Independent review found and fixed an initial category-regex omission
for digit-bearing safe codes, with a direct regression.

Supplemental local Python 3.12.16 checks passed 26 qualification tests and four
comparison tests. The existing Workbench suite also ran on that interpreter;
eight of its nine cases were blocked by its unchanged Python 3.15.3 runtime
guard. These local results are not qualified-runtime evidence. The existing
hosted Python 3.15.3 gates remain required. Peer review is bound by receipt
SHA-256 `b70403212037ad0a25cb79b389e83a22f7716c376bba805b84630ed3f0b674cb`.

PR153 was independently received as
`4b70cf8671d2cbc76fd4b073c3b0c6d78218b15d`. Merging that receiving ancestry
with `1e92f09f34ffffe4f4d452d9c4ca5cb18240ee90` produces the unchanged
`35be1912b6627e7c55abf633677e1ffaf3bf4e02` tree before this diagnostic repair.
The forward publication preserves that ancestry and all export corrections.

## Windows synthetic-host isolation

Operation `49553079013`, job `152572288848`, at `23ffbde` stopped before native
preparation or real ASR. The new comparison regression observed two subprocess
mock calls rather than its asserted one. On hosted Python 3.15.3 the preceding
qualification suite completed 26 tests with two platform skips, and all nine
Workbench contracts passed. The comparison suite ran four tests with this one
failure. No native package or corrected candidate was produced. The verified
failure index is SHA-256
`ab0f386ed1c67af11442efe891ba8cc47e2a8184200841d5798fa1d374790e53`.

Pinned CPython source shows that an unmocked `platform.machine()` may reach a
Windows version subprocess fallback, while this test patches subprocess calls
globally. The actual mock arguments were not logged. The test now explicitly
supplies the synthetic `AMD64` machine beside its synthetic Windows system;
every existing assertion, including exactly one transcription and one import
observation, remains unchanged. Four focused comparison tests pass on the
supplemental Python 3.12.16 interpreter; actual Windows receiving is still
required. Product, qualification-helper and workflow bytes are unchanged.

The prospective protocol records this narrow test-only continuation explicitly.
The failed pre-native workflow is retained rather than retried invisibly, and
no native result is reclassified. The outstanding native diagnostic operation
will run once from the reviewed corrected source with the original limits and
gates. G2, the original packet and the owner's workbook remain unchanged.

## Paired Windows receipt on 18 December 2026

[Run 49555040966](https://github.com/edithatogo/aegisworkbench/actions/runs/49555040966)
used trigger `1b835292e12893d037b263f2f042b78b57652e92` and the reusable
workflow at application commit `27e659f531cdcd6c10fcc40f055e3e2c796ac31b`.
Attempt 1 succeeded. It ran after the distinct failures in 49546006465
and 49553079013. The subsequent three-platform synthetic check used
another workflow route. Searching only manual dispatches missed this result.

The ordered hosted comparison recorded 181.173 seconds for conservative
and 13.928 seconds for Windows dispatch, including full CLI startup, model
loading and checks. The raw text hashes matched and both inventories were
unchanged. There was one observation per recipe, with uncontrolled cache
effects. No new measurement was made during receipt verification. Keep
these results separate from run 49536576316.

GitHub artifacts 16886464091 and 16886394113 matched their recorded SHA-256
digests. The two copies of `candidate.json` matched. The offline check
verified 101 Dictate and 1,052 Workbench inventory files. All 984 exported
source files matched Git directly or after Windows line-ending conversion.
The two generated application files were the release manifest and metadata.
Both Archive licence copies matched the LF Git blob and all 43 excluded
files were absent. The hosted Workbench receipt reported successful
unreviewed transcription using the shared speech assets.

The [offline receiving command](../../../docs/DICTATION_DISTRIBUTION.md#prepare-a-paired-windows-evaluation-candidate)
accepts the retained pair. This is historical software evidence. It does
not qualify later Workbench changes. Managed-device policy, physical
recording, authorised data, agreed thresholds, independent references
and specialist review remain open. No owner workbook was changed.

Two independent read-only reviews checked the retained evidence and the
local verifier at `d233859`. The follow-up corrects the root registry and
checks mandatory Windows results, import confirmations, the ordered CPU
records, source and run identifiers, the shared runtime licence and the
agreement between the reported text comparison and both text hashes.
The reviewed verifier accepted the original workflow ZIP and all 17
focused bundle tests passed. This readback used no packaged executable.
At that point integration and hosted checks were still pending.

## Offline source comparison

On 18 December [the synthetic workflow](https://github.com/edithatogo/aegisworkbench/actions/runs/50271124322)
passed eleven browser checks per platform at `d858f23`. All five local
dictation UI tests passed. These results support T1. The bounded ordered
comparison above completes T2 for its historical builds only.

Two reviewers identified Git reads that could use local replacement objects
while the export used the original revision. A disposable Git repository
reproduced the mismatch. The verifier now disables replacement objects and
lazy fetches for both the archive and all revision reads. At `0e4004f`,
56 dictation tests and six release tests passed. With networking disabled,
`verify-candidate --check-source` matched all 984 Workbench and 12 Dictate
application files from the retained pair to the Windows export of `27e659f`.
No packaged program ran. The ordered comparison was not repeated.

For T4 use the [session record](../dictation_deployment_acceptance_20261215/preparation.json)
and the [receiving procedure](../../../docs/DICTATION_DISTRIBUTION.md#prepare-a-paired-windows-evaluation-candidate).
Freeze the intended package and configuration with the approved criteria
before collecting authorised evidence. Keep the original workbook blank.
The separate
[G2 requirements](../dictation_deployment_acceptance_20261215/plan.md) still apply.

## Receiving review for PR #160

The [merged verifier](https://github.com/edithatogo/aegisworkbench/pull/160)
passed the [receiving checks](../../verification.md#dictation-verifier-received-on-18-december-2026)
at `9b45531`. Two read-only reviews covered the code and its policy binding.
The private session addendum identifies the earlier verifier. The new offline
run reproduced its result with the merged code. It matched all 984 Workbench
and 12 Dictate files to `27e659f` without running the packaged programs.
The original ordered comparison and owner workbook are unchanged.

[Hosted qualification](https://github.com/edithatogo/aegisworkbench/actions/runs/50286504845)
verified reproducibility and eleven fictional browser checks each on Linux,
macOS and Windows. This completes preparation through T4. Keep G2 open for
agreed criteria, managed devices, physical microphones, authorised recordings,
independent references and specialist adjudication. If a mismatch appears,
stop relying on the affected receipt and repeat verification from the retained
inputs. Revert code through a reviewed change and preserve all earlier records.
