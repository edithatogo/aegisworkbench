# Dictation acceptance preparation review

## Review state

This records local review of the uncommitted preparation changes based on
received source `069f2e6c047d255719e4b4112df511a608f8da1d`. The integrator must add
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

The comparison binds both provider manifests, identical engine source and model,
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
Broader Archive/root checks, final source binding,
hosted native/browser results and receiving review remain pending.
The deployment track retains its attended device, physical-microphone and
representative-documentation acceptance requirements.
