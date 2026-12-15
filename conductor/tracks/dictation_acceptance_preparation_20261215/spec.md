# Dictation acceptance preparation specification

## Observed problem

The existing attended browser holds its prepared WAV in memory but cannot save
it explicitly. Its reviewed-document exports also cannot retain an unreviewed
or empty ASR result. These are practical gaps in an independent recording and
review session. A Windows standalone candidate was built successfully from
`069f2e6c047d255719e4b4112df511a608f8da1d` in Actions run `49523504188`, but the
matching core Workbench package has not been supplied with the shared speech
assets. The full native CLI invocation took 266.729 seconds for the 11-second
public fixture; the cause and a compatible acceleration option need evaluation.

## Scope and reuse

Archive owns the existing prepared audio, document and browser download code.
Workbench owns package composition, public-fixture acceptance and receipts.
Reuse those implementations and the existing native qualification workflow.
Keep the source/model locks and prior results unchanged. This is evaluation
candidate preparation, not a software release or clinical deployment approval.

## Acceptance criteria

- AC1: An explicit browser action can download the exact prepared WAV and an
  unreviewed raw ASR JSON result, including an empty result. Export remains
  attended; Clear removes the corresponding in-memory state. Reviewed-document
  export still requires review, and edits do not mutate raw ASR evidence.
- AC2: Record a bounded diagnosis of the observed Windows latency. Any build
  comparison retains exact source/model/fixture/settings and failed attempts,
  reports the measured scope, and makes no clinical or target-device claim.
  Do not enable an unsupported instruction set on an unknown workstation.
  An optional Windows profile may use the pinned upstream's existing CPU
  variant selection, with baseline compatibility, a closed native dependency
  inventory and a clean CPU-only child environment. The conservative default
  remains unchanged. The observed pinned CLI initialization omission may be
  repaired by a dispatch-only preparation patch using the maintained backend
  API, bound to exact original/patched/diff hashes and declared in provenance.
  Actual imports and execution must qualify the new payload.
- AC3: The existing builders can supply matching standalone and core Workbench
  evaluation packages with one shared speech payload. Actual hosted checks bind
  source, archives, manifests and the Workbench transcription dispatch. Candidate
  uploads require success; failure diagnostics remain available. No release is
  published and ordinary PR checks retain their smoke scope.
- AC4: Independent review, meaningful regression checks and receiving evidence
  are recorded. The G2 track links the prepared session and software candidates
  as partial preparation, retaining every original device/data requirement.

## Exclusions

No second recorder, speech engine, agent, interpretation, semantic correction,
automatic recording persistence, EHR integration or clinical accuracy claim.
No private audio, transcripts or device identifiers in GitHub. No bypass of
device policy, review controls or source/integrity checks. A hosted result does
not satisfy G2; owner criteria, actual devices, authorised representative audio,
independent references and specialist adjudication remain outstanding.
