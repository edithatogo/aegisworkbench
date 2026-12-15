# Local documentation dictation

Aegis Dictate transcribes selected recordings or attended microphone dictation
with a local `transcribe.cpp` model. It preserves the original ASR text and lets
the user edit and export a document. It does not interpret, summarise or complete
the content. There is no diagnosis, coding, medication extraction, generated
SOAP note, translation, chart lookup, autonomous tool call or EHR write-back.

The same Archive implementation has two entry points: `dictate.py` directly and
`workbench.py dictate`. A separately assembled portable Dictate profile includes
only the fixed transcription interface, its local runtime and one selected model.
It does not contain Workbench's agent, retrieval, automation or generation code.
This is a capability boundary in the distribution, not a prompt or UI toggle.
It is not an operating-system sandbox.

## Use a prepared speech bundle

Source checkouts need the documented Python interpreter and a separately
prepared speech bundle. A complete portable profile supplies both and needs no
end-user `pip`, Python installation, compiler or model download. See
[Dictation distribution](DICTATION_DISTRIBUTION.md) for assembly and the distinction
between a buildable target and an actually qualified device.

Use the manifest digest recorded when reviewing the prepared assets:

```bash
python3.15 -I -B dictate.py \
  --manifest /prepared/speech/transcribe-assets.json \
  --expect-manifest REVIEWED_ASSET_MANIFEST_SHA256 \
  serve
```

For the Workbench entry point, replace `dictate.py` with `workbench.py dictate`.
No collection or Workbench data root is used; transcripts are not automatically
indexed. Open the full private loopback link printed in the terminal. The URL's
session token is removed from browser history after loading. Stop the foreground
server with Ctrl-C.

1. **Choose audio.** Open an existing recording, or press Start recording and grant
   microphone access. Stop recording explicitly; hiding or leaving the page also
   stops capture. There is no ambient or background recorder.
2. **Transcribe.** The browser decodes supported audio formats locally and prepares
   16 kHz mono PCM16 WAV. The engine runs only after Transcribe locally is pressed.
3. **Review.** Keep the original ASR text visible while editing the document draft.
   Select timestamped segments to play the associated audio. Available timestamps
   are model output, not ground truth.
4. **Export.** Confirm that the draft has been checked, then export text or JSON.
   Editing clears that confirmation. JSON retains the original transcript,
   timestamped segments, asset and audio hashes, formatting edits and the edited
   document. Review confirmation is an operator statement, not an authenticated
   clinical signature.

The initial bounds are 30 minutes and 64 MiB per recording. Browser format
support varies; convert unsupported recordings with a separately approved local
tool. The CLI accepts an already prepared 16 kHz mono PCM16 WAV:

```bash
python3.15 -I -B dictate.py \
  --manifest /prepared/speech/transcribe-assets.json \
  --expect-manifest REVIEWED_ASSET_MANIFEST_SHA256 \
  transcribe /recordings/dictation.wav \
  --output /documents/transcript.json
```

CLI output is explicitly unreviewed. `--format txt` saves plain transcription;
the default JSON retains its source details. Existing output files are refused.
The optional global `--threads` and `--timeout` are bounded to 1–16 and 1–3600
seconds respectively. The default inference timeout is 300 seconds. Long audio
or larger models can need a longer explicit timeout.

## Formatting without interpretation

The optional spoken-command setting performs fixed replacements for `full stop`,
`comma`, `question mark`, `exclamation mark`, `colon`, `semicolon`, `new line` and
`new paragraph`, including adjacent formatting whitespace. It preserves the raw
transcript and an exact list of source spans and replacements. Ordinary speech
can contain these phrases, so preview and review are required. The CLI enables
the same transformation only with `--format-commands`.

There is no automatic conversion of numbers or units, medical spelling repair,
negation rewriting, inferred headings or assignment of facts to note sections.
The document editor remains free text. Users can type their own headings or
paste a blank template; the application does not populate or interpret it.

## Engine, model and confidence

The provider recipe pins `handy-computer/transcribe.cpp` version 0.6.0 at
[`fcdf11ce393741db1bf7a84c9d3b6d74c6684866`](https://github.com/handy-computer/transcribe.cpp/tree/fcdf11ce393741db1bf7a84c9d3b6d74c6684866).
It builds a conservative CPU executable and records its digest and provenance.
Preparation can use the network; dictation does not download anything or fall
back to a cloud endpoint or another model.

| Preparation preset | Intended use | Acceptance |
| --- | --- | --- |
| `reference-tiny-en` | Small English Q8 software smoke fixture | Actual Linux inference exercised; not approved for clinical accuracy |
| `whisper-turbo-q8` | Larger Whisper large-v3-turbo Q8 candidate, about 886 MB | Immutable weights, card and licence pinned; quality and device acceptance still required |

Use `portable/provision_transcribe.py --model PRESET` on the preparation machine
to choose the recipe. The default is the small software reference. It is not a
claim that the smallest model is suitable for clinic documentation. A model
change produces a new manifest digest and requires deliberate selection.

For example, from a source checkout on a build machine with CMake and a native
C/C++ toolchain:

```bash
python3.15 -I -B modules/aegisarchive/portable/provision_transcribe.py \
  --destination /prepared/speech --model whisper-turbo-q8
```

This explicit preparation downloads the pinned inputs. It prints the manifest
path and digest to record for subsequent runtime selection. The destination must
be new and outside the application. Preparation is not a step for each dictation.

The fixed provider call requests task `transcribe`. It supplies no instruction,
chat, translation, prompt or completion option. The CLI's structured batch output
is used even for one recording. Per-file errors are rejected even if the process
returns exit code zero. Partial results are not silently accepted.

The current CLI returns segment timestamps where supported but does not expose
word confidence scores. The contract represents confidence as `null` and word
scores as unavailable; it never converts token probabilities into a clinical
confidence estimate. Missing timestamps remain missing. Speaker identifiers,
when supplied by a selected provider, are opaque labels, not inferred roles.
The provided Whisper presets do not supply speaker diarisation.

An exact all-zero PCM recording is refused before inference after the reference
model produced text on a silence smoke test. This check does not remove low-volume
speech, identify real-world silence or establish hallucination-free recognition.
A repeated 33-second public fixture also exposed repetition at a chunk boundary.
The application preserves the recognised text for review rather than correcting
it with another model.

## Reuse decisions

| Existing component | Decision |
| --- | --- |
| Archive asset manifests and process boundary | Extracted into a generation-free shared utility, reused by existing local tools and Dictate |
| `transcribe.cpp` | Native upstream inference, decoding and model support; pinned instead of forked |
| Workbench portable Python and source builder | Reused for staging, integrity, licences and reproducible archives; final Dictate application is allowlisted |
| Workbench loopback console controls | Shared host/origin/token/header guard; no second authentication design |
| Browser media and Web Audio APIs | Reused for attended capture, decoding, resampling and playback; no new recorder framework or FFmpeg dependency |
| Handy, Buzz and medical scribes | No whole application imported; no duplicate model manager, Qt/Electron runtime, database or LLM note generator |
| Upstream transcription evaluation | Reuse the pinned upstream WER tooling for aggregate experiments; no copied benchmark framework |

The small amount of owned code binds these components to the fixed transcription
contract and the existing Aegis integrity and review boundaries. The historical
Whisper adapter remains available only for explicitly selected older manifests
and their qualification fixtures. New Dictate manifests use `transcribe.cpp`;
failed new-provider calls never fall back to that legacy path.

## Privacy and retention

The browser retains the current recording and draft in memory, without local
storage, IndexedDB, autosave, telemetry or remote APIs. The local server receives
the selected WAV, processes private temporary copies and removes them on normal
success or failure. Native stdout is bounded, stderr is discarded, and HTTP
requests and transcript bodies are not logged. The original selected recording
is not modified. Exports occur only on an explicit user action.

This is ephemeral application processing, not a promise of zero retention:
operating-system swap, crash remnants, browser downloads, backups and the user's
original recording have separate lifecycles. Choose an appropriate temporary
location and host policy for the deployment. Neither a checksum nor the absence
of a cloud API proves operating-system network isolation.

## Verification and remaining qualification

The [track evidence](../modules/aegisarchive/conductor/tracks/dictation_transcribe_20261215/evidence.jsonl)
records exact source, model, executable, fixture and tested-host identities.
Software checks exercise malformed and partial output, hash mismatch, extra
assets, exact silence, timeouts, temporary cleanup, source binding, reversible
formatting, HTTP controls, review/export state and non-agentic package contents.
Only public and synthetic audio was used for this implementation.

The [software receipt](../modules/aegisarchive/conductor/tracks/dictation_transcribe_20261215/qualification.json)
records the tested source tree and its identical published tree, runtime and
asset hashes, 103 root tests, 405 Archive Python tests, 19 station tests and 128
JavaScript tests. It also records actual relocated Linux inference, identical
repeated package builds and unchanged post-run inventory. Skips and unavailable
browser/device evidence remain explicit; current hosted checks are on
[PR 147](https://github.com/edithatogo/aegisworkbench/pull/147).

The prepared real-browser runner is `scripts/dictation_browser_acceptance.cjs`;
its `--help` lists explicit fixture, manifest, interpreter and browser inputs. It
reuses the existing Playwright development dependency, keeps the browser sandbox
enabled, blocks non-loopback navigation and records hashes/counts without audio
or transcript content. The current environment lacked a usable Chromium binary
and its browser download was refused, so no rendered-browser or actual microphone
pass is claimed here. Local authenticated HTTP and native CLI checks are separate.

Before routine clinic use, evaluate authorised, independently transcribed
recordings on the actual target devices. Freeze the recordings, reference labels,
model and settings before comparison. Reuse upstream
[`scripts/wer/score.py`](https://github.com/handy-computer/transcribe.cpp/blob/fcdf11ce393741db1bf7a84c9d3b6d74c6684866/scripts/wer/score.py)
for aggregate word error rates, while retaining raw text for separate review of
drug names, doses, decimal points, units, negations, names and genetic notation.
Generic normalisation can hide exactly those errors. Record accent, noise and
microphone conditions, omissions/hallucinations, correction time and clinician
acceptability. Thresholds and acceptance require the deployment owner's decision;
the public smoke test establishes software operation only.

Actual managed Windows/macOS execution, microphone policy, external egress denial,
representative documentation accuracy and release acceptance remain separate
gates. The Linux reference binary built here needs GLIBC 2.36; it is not a
universal Linux binary. No release or patient-data processing is implied by a
passing synthetic test.
