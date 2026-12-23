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
   **Save prepared recording (WAV)** explicitly downloads the exact 16 kHz mono
   PCM16 WAV held for transcription. It is available before transcription, so
   you can retain and hash that audio for independent reference work first.
2. **Transcribe.** The browser decodes supported audio formats locally and prepares
   16 kHz mono PCM16 WAV. The engine runs only after Transcribe locally is pressed.
3. **Review.** Keep the original ASR text visible while editing the document draft.
   Select timestamped segments to play the associated audio. Available timestamps
   are model output, not ground truth.
   **Export raw result JSON** saves the unreviewed ASR result and source details,
   including an empty result, without requiring document review. It preserves the
   original text and excludes draft edits and spoken-formatting replacements.
4. **Export.** Confirm that the draft has been checked, then export text or JSON.
   Editing clears that confirmation. JSON retains the original transcript,
   timestamped segments, asset and audio hashes, formatting edits and the edited
   document. Review confirmation is an operator statement, not an authenticated
   clinical signature.

The saved WAV is the prepared model input, not the original media encoding.
Its SHA-256 matches `browser_audio.normalized_sha256` and, after transcription,
`transcription.source.sha256` in either JSON export. Keep any imported master
recording separately: `browser_audio.original_sha256` identifies that imported
file or the browser's original microphone capture. Reimporting a saved WAV
creates a new preparation step with its own recorded hash chain. Recording and
raw-result filenames use a short audio hash rather than the original filename
or transcript. Raw-result JSON always has `document.reviewed: false`; exporting
it does not change the document's review confirmation.

Downloads occur only after an explicit action. Confirm the files were saved
before selecting **Clear session**. Clear discards the in-memory recording and
transcript; it does not delete files already downloaded to your chosen location.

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
the default JSON retains its source details. `--format md` and `--format srt`
export speaker-attributed Markdown and subtitles when a diarization model is
bundled. Optional `--speakers "SPEAKER_00=Patient,SPEAKER_01=Clinician"`,
`--glossary <file>` (`wrong => right` lines), and `--from-json <existing.json>`
let operators rename speakers, apply explicit glossary fixes, or re-export
without re-running ASR/diarization. Raw text is always preserved separately.
Existing output files are refused.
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
| `whisper-turbo-q8` | Larger Whisper large-v3-turbo Q8 candidate, about 886 MB | Actual Linux inference and a small synthetic diagnostic completed; clinical accuracy remains unqualified |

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

## Model qualification evidence

The [model evaluation receipt](../modules/aegisarchive/conductor/tracks/dictation_transcribe_20261215/model-evaluation.json)
records actual inference with both pinned models. A small diagnostic used the
[Modulate synthetic medical dictation dataset](https://huggingface.co/datasets/modulate/synthetic-medical-dictation/tree/0afca5e072c2e9d22d1a2f0e7993f3040d0ee7b4),
attributed to Modulate and Angel Carrillo-Bermejo. The publisher declares fictional
scripts and synthesized voices; data is CC-BY-4.0 and scoring code is Apache-2.0.
No patient recording was used.

The selection rule, input hashes, model hashes and settings were frozen before
inference. Two complete fast-speech procedure recordings totalled 78.65 seconds
and contained 42 publisher labels. They were selected in note order subject to
an 80-second processing budget. Both models used two CPU threads, English,
segment timestamps, no prompt, no formatting and no retry. The publisher's
term scorer ran unchanged.

| Model | Publisher term matches | Adapter time for 78.65 seconds of audio |
| --- | --- | --- |
| Reference tiny English | 24 / 42 | 11.21 seconds |
| Whisper turbo Q8 | 30 / 42 | 333.56 seconds |

These are descriptive term-recall counts from two deliberately short synthetic
recordings, not word-accuracy percentages or a representative clinical benchmark.
The larger model also took 79.05 seconds for the separate 11-second public smoke
recording on this two-thread CPU configuration. These timings do not establish
real-time operation or predict another workstation's speed.

The saved-text audit found that both models differed from all four reference
drug-name spellings. Both retained the two literal negation markers; misspelt
finding names explain several complete negated-phrase misses, so those misses
are not automatically polarity reversals. Several numeric-label misses reflected
digit grouping, separators or number/unit spacing. Neither the raw outputs nor
the accepted forms were changed to improve scores. A term hit can also occur in
the wrong location, and recall does not assess every added statement or wrong
association. The source audio was not independently adjudicated, so this text
comparison cannot uniquely attribute a discrepancy to ASR versus synthesized
pronunciation.

Keep tiny as a software reference and turbo as an unqualified accuracy candidate.
The final acceptance corpus should contain authorised fictional dictation by
intended users on their actual microphones, including accents, corrections,
spelled identifiers, medication names and specialty notation. Freeze scripts,
recordings, reference adjudication, settings and acceptance criteria before the
test. Measure raw critical errors and correction time alongside normalised WER.
Reuse upstream scoring tools; do not treat variants of the same script as
independent observations. No WER or confidence interval was calculated here.

### Repeatable hosted diagnostic

The existing GitHub Actions qualification workflow also offers an explicitly
selected, bounded two-model diagnostic. Its
[frozen evaluation plan](../modules/aegisarchive/conductor/tracks/dictation_transcribe_20261215/ci-evaluation-plan.json)
pins a separate subset of the same public fictional dataset, the original scorer,
model identities, input hashes and settings. The two previously untested script
families are both dental notes with synthesized American voices: 90.425 seconds
and 40 publisher term labels in total. Each case runs once per model, with no
alternate transcription attempt or edited accepted forms. This extends the
software evidence; it does not replace the earlier diagnostic or qualify a model
for clinic use.

The evaluation artifact retains the public input provenance and notices, raw
provider outputs, unchanged publisher scores and a summary of completed stages,
hashes and timing. Incomplete or failed inference remains a failed run. A completed
measurement has no clinical pass threshold: the term counts do not measure every
wrong dose, added statement, lost negation or association. There is no input for
patient recordings. See
[running the hosted checks](DICTATION_DISTRIBUTION.md#run-the-additional-hosted-checks)
for the manual options and exact-source binding.

## Privacy and retention

The application keeps the current recording and draft in the browser session,
without localStorage, IndexedDB, autosave, telemetry or remote APIs. The local server receives
the selected WAV, processes private temporary copies and removes them on normal
success or failure. Native stdout is bounded, stderr is discarded, and HTTP
requests and transcript bodies are not logged. The original selected recording
is not modified. Exports occur only on an explicit user action.

This is ephemeral application processing, not a promise of zero retention:
browser-managed temporary storage, operating-system swap, crash remnants,
downloads, backups and the user's original recording have separate lifecycles.
For example, [Chromium can store Blob data on disk](https://chromium.googlesource.com/chromium/src/+/main/storage/browser/blob/README.md)
under memory pressure; these Web APIs cannot guarantee memory-only audio handling.
Choose an appropriate temporary
location and host policy for the deployment. Neither a checksum nor the absence
of a cloud API proves operating-system network isolation.

The browser acceptance receipt's storage check uses Playwright's default
`storageState()` snapshot of cookies and localStorage. Source review separately
checks the absence of application persistence APIs. Neither check inspects
browser-managed temporary files or proves secure erasure.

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
browser/device evidence remain explicit. The later root suite passes 114 tests
with one expected skip. That implementation was received in
[PR 147](https://github.com/edithatogo/aegisworkbench/pull/147). The Actions
follow-up was received in
[PR 148](https://github.com/edithatogo/aegisworkbench/pull/148) at
`00671bf7304776d4ab9ae3ce0cff5b5f1def580b`, whose tree matches the qualified
`14ed7a47` source. Its separately prepared archive receives its own checks in
the follow-up linked from that PR.

The real-browser runner is `scripts/dictation_browser_acceptance.cjs`;
its `--help` lists explicit fixture, manifest, interpreter and browser inputs. It
reuses the existing Playwright development dependency, keeps the browser sandbox
enabled, blocks non-loopback navigation and records hashes/counts without audio
or transcript content. A separate hosted matrix now builds the actual native
engine and standalone profile and invokes this runner against the relocated
package. The subsequent run at source `64956e9` passed Linux x86-64, Windows
AMD64 and macOS arm64, including all eight browser checks and unchanged package
inventory. A separately scoped Linux launch probe confirmed that the original
nested temporary path was too long for Chrome's socket. The full workflow passed
with a private short temporary directory and verified cleanup, with the browser
sandbox enabled. Both the initial failed run and this diagnostic probe remain
recorded alongside the successful workflow. Exact results are in
[the hosted receipts](../modules/aegisarchive/conductor/tracks/dictation_transcribe_20261215/hosted-qualification.json)
and PR checks. Synthetic microphone capture does not establish physical-microphone
or managed-workstation acceptance. The original local browser binary/download
blocker remains a historical observation, not a claim about the hosted results.

An optional, manually dispatched Windows check exercises that same prepared
package under a temporary standard-user account on a disposable GitHub-hosted
runner. It records the actual account/token, temporary and export access controls,
and native declared imports, and verifies cleanup before reporting success. The
access-control observations cover the tested scratch roots and CLI export; they
do not inspect transient audio files or browser downloads. This
is a hosted Windows observation; it does not establish the intended clinic
workstation's policies or complete transitive native dependency closure. The
public diagnostic and standard-user options are disabled by default and retain
their own failures and scope alongside the ordinary three-platform receipts.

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

The frozen Actions diagnostic at source `68eeb629` used two previously untested
clean public TTS scripts (90.425 seconds in total), with one attempt per script
and model. The unchanged publisher scorer matched 28 of 40 labelled terms for
tiny and 37 of 40 for turbo. Total inference time on that hosted Linux runner
was 2.936 seconds and 71.527 seconds respectively. This is a small term-matching
diagnostic, not word error rate or clinical accuracy. A term match can hide an
incorrect occurrence when the same term is transcribed correctly later. The
raw outputs and spelling/date differences remain available for review; no
clinical interpretation or correction was applied. See the
[Actions review](../modules/aegisarchive/conductor/tracks/dictation_transcribe_20261215/actions-review.md)
for source, run and acceptance boundaries.

The [Actions follow-up receipt](../modules/aegisarchive/conductor/tracks/dictation_transcribe_20261215/actions-qualification-followup.json)
retains the later Python 3.15.3 ordinary native/browser passes on Windows,
Linux and macOS, the historical 3.15.2 standard-user pass, and the integrated
Windows staging failure. The reviewed correction reuses Workbench's exact
disposable-account read/execute grant on its staged controller copy. It leaves
the exporter's private defaults unchanged. Corrected standard-user execution
was still pending in that historical snapshot. The
[final engineering receipt](../modules/aegisarchive/conductor/tracks/dictation_transcribe_20261215/actions-qualification-final.json)
records the subsequent `14ed7a47` Windows standard-user pass on Python 3.15.3,
including the actual medium-integrity non-administrator token, all nine qualifier
checks, eight browser checks, write refusals and account/profile/staging cleanup.
All three ordinary platform jobs and the source-bound security checks passed.
[PR 148](https://github.com/edithatogo/aegisworkbench/pull/148) records that
received engineering source and links the subsequent archival-documentation
follow-up, which requires its own receiving checks.

Actual managed-workstation execution, physical microphone policy, external egress denial,
representative documentation accuracy and release acceptance remain separate
gates. The Linux reference binary built here needs GLIBC 2.36; it is not a
universal Linux binary. No release or patient-data processing is implied by a
passing synthetic test.

## Engineering record and deployment acceptance

The owner has authorised archiving the completed engineering work and carrying
G2 unchanged into the
[Workbench deployment-acceptance track](../conductor/tracks/dictation_deployment_acceptance_20261215/index.md).
The completed engineering record is archived in place with the verified hosted
standard-user and source-bound receiving evidence. Its frozen evaluation files
keep their existing paths and bytes.

The linked track is blocked pending actual Windows/macOS managed-device and
physical-microphone evidence, representative licensed documentation audio and
specialist adjudication. Archiving software work does not mark those requirements
passed, authorise a release or change the transcription-only application.
