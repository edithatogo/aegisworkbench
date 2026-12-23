# Transcription-only portable distribution

The Dictate profile is a separate package assembled from the same Archive
transcription implementation used by Workbench. It contains the local ASR
runtime, one selected speech model, a pinned Python interpreter and a small
browser interface. End users do not run `pip`, install Python, compile a native
tool or download a model during dictation.

This is a fixed workflow: select or record audio, transcribe, review and export.
The application allowlist excludes Workbench's other modules, MCP, agent tools,
retrieval, text generation and automation entry points. The standalone package
does not gain these capabilities when a setting changes. Its native engine is
used only for speech transcription; no instruction, translation or chat task is
exposed by the adapter.

## Reuse and ownership

`scripts/dictation_bundle.py` calls the existing portable Workbench builder in a
temporary staging directory. This preserves the current clean-commit source
gate, pinned Python downloads, runtime extraction rules, licence checks and
inventory verification. It then selects the explicit dictation application
allowlist, keeps the verified interpreter and adds an externally hash-bound
`transcribe-assets.json`. The full Workbench application stays in temporary
staging and is not part of the finished profile.

The provider manifest comes from Archive's `portable/provision_transcribe.py`.
It must describe the selected target, `transcribe.cpp` revision, model identity,
complete file hashes and required third-party notices. This initial distribution
accepts only the `transcribe`, `transcription_model` and optional
`diarization_model` asset roles, the exact
native files selected by the provider's CPU (or macOS `--metal`) recipe, and its notice directory.
The optional Windows dispatch recipe includes hash-bound CPU backend DLLs in
that file inventory; it does not add another model or asset role. Arbitrary extra executables,
scripts and model files are refused. A future codec extension requires its own
reviewed preparation recipe. Browser-supported media decoding is currently used
to prepare WAV without an additional native codec dependency.

## Prepare on a build machine

Use the existing pinned Python and licence acquisition instructions in
[Distribution](DISTRIBUTION.md). Prepare the ASR assets separately and record
their manifest digest through the reviewing workflow. Preparation may need a
network connection and a compiler; the target runtime does not.

After committing the source, assemble a candidate with Python 3.15.3 or a
qualified later 3.15 patch. Every output directory must be new and outside the
checkout. The following placeholders refer to previously reviewed local inputs:

```bash
python3.15 -I -B scripts/dictation_bundle.py build \
  --target linux-x86_64 \
  --python-archive /prepared/python-runtime.tar.gz \
  --licences /prepared/python-licences \
  --assets /prepared/speech/transcribe-assets.json \
  --expect-assets REVIEWED_ASSET_MANIFEST_SHA256 \
  --destination /packages/dictate-linux \
  --archive /packages/dictate-linux.tar.gz
```

The builder reuses the existing target identifiers: `linux-x86_64`,
`linux-arm64`, `macos-arm64`, `macos-x86_64` and `windows-amd64`. The speech
manifest must match the target. The list is an assembly interface, not a claim
that each native ASR runtime has been built, tested or accepted. Use `.zip` for a
Windows output archive; other targets use `.tar.gz`.

The resulting directory has three components:

| Location | Purpose |
| --- | --- |
| `application/` | Dictation entry point, shared transcription code and browser assets only |
| `runtime/python/` | Existing pinned interpreter and its notices |
| `runtime/speech/` | Complete verified ASR assets and their original manifest, stored as `manifest.json` |

A target-specific `START_LINUX.sh`, `START_MAC.command` or `START_WINDOWS.cmd`
launches the bundled interpreter with isolated imports and bytecode writes
disabled. With no arguments it starts the local dictation interface. The server
prints a loopback link with a fresh session token. Open that link in a local
browser; microphone capture starts only after the user's recording action and
browser permission. Closing the foreground process stops the server.

An existing WAV recording can also be transcribed directly:

```bash
./START_LINUX.sh transcribe /recordings/dictation.wav \
  --output /documents/transcript.json --format json
```

CLI results are unreviewed transcription. The browser provides the review step.
Saved exports belong outside the immutable package. Temporary audio belongs in
the selected external temporary location and is removed by the transcription
workflow when the request finishes; operating-system swap, crash recovery,
backups and secure erasure are separate deployment properties.

## Verify and qualify

From a trusted source checkout, check the complete package against the recorded
manifest digest returned by the builder:

```bash
python3.15 -I -B scripts/dictation_bundle.py verify \
  --package /packages/dictate-linux \
  --expect-manifest REVIEWED_PACKAGE_MANIFEST_SHA256
```

The check includes the full file inventory, application allowlist, fixed
launcher, Python pin metadata, ASR manifest digest and provider payload. The
dictation entry point also checks the package inventory at startup. A manifest
hash detects changes relative to an independently reviewed record; it is not a
publisher signature or an operating-system sandbox.

The synthetic distribution tests check profile separation, tamper refusal,
required notices, preservation of existing destinations and stable inventory
after relocation. They use fictional executables and models and do not qualify
native inference. Keep actual engine smoke tests, microphone/browser behavior,
managed-device permissions, accent and domain accuracy, model licensing review,
and release acceptance as separately recorded evidence. The builder never
marks a candidate as released or clinically accepted.

## Recorded Linux software qualification

The [15 December receipt](../modules/aegisarchive/conductor/tracks/dictation_transcribe_20261215/qualification.json)
records two identical 222,209,731-byte archives from the tested implementation
tree, with SHA-256 `1dda5334f0a6a26f06bba41bce4c117d173bf7e492761e8f5b8c237036e7a5a7`.
The actual archive was extracted to a path containing spaces. Its bundled
Python 3.15.2 and launcher transcribed the public upstream reference recording,
served authenticated status and page responses, and left all 1,853 inventory
files unchanged. This test used the tiny English reference model. The native
executable requires GLIBC 2.36. These results qualify this Linux software path;
they do not qualify clinical accuracy, rendered browser behavior or other hosts.

## Hosted native and browser qualification

The dedicated `dictation-qualification.yml` workflow reuses the same preparer and
builder on Linux, macOS and Windows. It checks two identical archives, extracts
the real package into a path containing spaces, invokes its bundled interpreter
and launcher, and exercises the browser against that package. The only recording
accepted by `scripts/qualify_dictation.py` is the exact pinned upstream public
fixture. Browser capture uses a synthetic input device. No application installer,
model download or system Python is needed by the extracted candidate.

The [hosted receipt index](../modules/aegisarchive/conductor/tracks/dictation_transcribe_20261215/hosted-qualification.json)
binds the source revision, run, target, model and artifact hashes. Source
`64956e9` passed on Windows AMD64, macOS arm64 and Linux x86-64, including native
transcription, all eight browser checks and unchanged package inventories.
The first Linux browser failure remains in the history. Its repaired run retained
a separate long-path launch probe that observed Chrome's socket-path limit;
the full sandboxed workflow passed using a private short temporary directory,
which was then removed. Reproducibility here means identical repeated archive
assembly from the same prepared inputs, not repeated native compilation.
A package remains a software candidate, with physical-device policy, domain
accuracy and release acceptance still separate.

### Run the additional hosted checks

The same workflow has optional manual checks and Windows candidate retention.
Normal pull-request runs keep the three-platform native and browser matrix,
using `reference-tiny-en` and the conservative CPU recipe. None of the additional
options runs automatically.
In GitHub Actions, choose **Dictation native and browser qualification**, select
the reviewed branch or tag, and supply its full commit SHA. The checked-out
revision, dispatch event revision and `expected_revision` must all agree before
preparation starts. A moved branch or mismatched SHA fails this check.

| Manual input | Default | Scope |
| --- | --- | --- |
| `expected_revision` | Required | Full lowercase 40-character commit SHA of the selected ref |
| `windows_standard_user` | `false` | Extend the existing Windows matrix job with a disposable standard-user account, actual ACL observations and native declared-import inspection |
| `diagnostic_evaluation` | `false` | Add a bounded Linux job for the two pinned models and frozen public fictional recordings |
| `retain_windows_candidate` | `false` | Run the qualification job on Windows and retain a paired standalone and full Workbench core candidate only after its required checks pass |
| `candidate_model` | `reference-tiny-en` | Select only the locked `reference-tiny-en` or `whisper-turbo-q8` recipe; a non-default choice requires candidate retention |
| `candidate_cpu_profile` | `conservative` | Select `conservative` or the Windows-only `windows-dispatch` recipe; dispatch requires candidate retention and a fresh comparison on the same runner |

For example, after reviewing and publishing the intended source, dispatch that
branch explicitly with the GitHub CLI:

```bash
gh workflow run dictation-qualification.yml \
  --repo edithatogo/aegisworkbench \
  --ref REVIEWED_BRANCH \
  -f expected_revision=REVIEWED_40_CHARACTER_COMMIT_SHA \
  -F windows_standard_user=true \
  -F diagnostic_evaluation=true
```

The Windows step reuses the already assembled archive and package. The existing
standard-user harness creates its temporary account only for manually dispatched
GitHub-hosted Windows runs. It gives the child read/execute access to the prepared
controller source, bootstrap package and inputs, plus a separate writable scratch
location, then runs the same native
and sandboxed-browser qualification with the bundled interpreter. The result
includes account/token identity, access-control lists on the tested scratch roots
and CLI export, and native imports reported by the runner's existing Visual Studio
tooling. Transient audio-file and browser-download ACLs, and a complete effective
access matrix, are not observed.
Missing required capabilities or failed cleanup keep the result failed. Declared
imports are evidence about that executable on that runner, not proof of complete
transitive dependency closure or another workstation's allowlist.

The diagnostic job uses the
[frozen plan](../modules/aegisarchive/conductor/tracks/dictation_transcribe_20261215/ci-evaluation-plan.json)
and `scripts/evaluate_dictation.py`. It acquires only that plan's hash-bound public
synthetic inputs, prepares `reference-tiny-en` and `whisper-turbo-q8` with the
existing provider recipe, and invokes the existing transcription adapter. The
plan fixes the cases, English language, two CPU threads, segment timestamps and
per-case timeout. There is no patient-audio input, alternate model fallback or
retry to improve the measurements. The unchanged publisher scorer reports term
matches; completion is not a clinical accuracy claim.

Both jobs retain diagnostics on success or failure for 30 days, named with the exact
source SHA. Matrix diagnostic names also include the run ID and attempt. The matrix artifact contains the ordinary receipts and build log;
the Windows artifact additionally contains `aegis-dictation-windows-standard-user.json`,
`aegis-dictation-windows-qualification.json` and, when applicable, a content-free
failure receipt. The diagnostic artifact contains the frozen plan, selected public
input cache and notices, raw public-only results, scores, stage/status receipt and
model preparation/build evidence. The optional candidate artifact described
below is separate from these diagnostics and is not a release. Retain reviewed receipt hashes
outside the workflow before the artifact retention period ends.

These jobs establish only what they observe on disposable hosted runners.
Physical microphones, clinic-device policy, independent audio/reference review,
representative documentation accuracy and deployment acceptance remain separate.
The sandbox stays enabled, and egress auditing is not a network-denial test.

### Prepare a paired Windows evaluation candidate

The [corrected Windows pair](https://github.com/edithatogo/aegisworkbench/actions/runs/49555040966)
was built from `27e659f531cdcd6c10fcc40f055e3e2c796ac31b`. It supersedes
[the earlier delivery](https://github.com/edithatogo/aegisworkbench/actions/runs/49536576316).
The Workbench archive omits all 43 historical files identified in the
[replacement protocol](../conductor/tracks/dictation_acceptance_preparation_20261215/replacement-candidate-protocol.md).
Both packages preserve the exact Archive licence bytes. Keep the original
workbook, earlier measurements and failed attempts separate.

To check the retained artifact offline, use its independently recorded GitHub
archive digest and the application revision. Set `PAIR_ZIP` to the downloaded
artifact, before unpacking it. Use a temporary directory outside the checkout
with room for both archives and their expanded contents.

```bash
.venv/bin/python -I -B scripts/dictation_bundle.py verify-candidate \
  --archive "$PAIR_ZIP" \
  --expect-archive 6015ea62df6f143bbef919d1854fca92ed4c910580d9032ff2024f6455147c3d \
  --expect-revision 27e659f531cdcd6c10fcc40f055e3e2c796ac31b
```

The verifier checks both package inventories, the shared speech manifest,
the recorded qualification statuses, selected checks and the source binding.
It runs no packaged program.

Add `--check-source` in a checkout with the complete application revision
available locally. This also compares both application inventories with a
Windows-format Git export, including the module revisions. Git must support
`--no-lazy-fetch` and `--no-replace-objects` for all reads. A missing object
fails the check without fetching it. The two generated
Workbench manifest and metadata files are checked by the package verifier.
The receipt lists the number of verified Git files for each application.
Without this option the check needs no Git history and reports inventory
verification only. Neither mode establishes a publisher signature or
deployment approval.
G2 remains open. The one-off replacement operation is complete. The
following dispatch instructions are for a separately authorised future
evaluation.

Enable `retain_windows_candidate` to retain software for an attended recording
and review session. This selects only the Windows job. For example:

```bash
gh workflow run dictation-qualification.yml \
  --repo edithatogo/aegisworkbench \
  --ref REVIEWED_BRANCH \
  -f expected_revision=REVIEWED_40_CHARACTER_COMMIT_SHA \
  -F retain_windows_candidate=true \
  -f candidate_model=whisper-turbo-q8 \
  -f candidate_cpu_profile=windows-dispatch
```

The same workflow can be called by a reviewed, isolated push workflow when direct
dispatch is unavailable. Its `workflow_call` interface accepts the required
`expected_revision` and the three candidate inputs above. Pin the reusable
workflow's `uses` reference to the same full commit as `expected_revision`; review
that caller before running it. The checkout must equal the expected application
source. Direct manual invocations additionally require the event SHA to match.
A reusable invocation records the caller's event SHA separately, because GitHub
supplies the caller's event context to the called workflow. The receipt also
records the checked-out workflow file hash. The reusable interface cannot request
the standard-user account lifecycle or the archived clinical diagnostic job.
It adds no token permission beyond `contents: read`.

Candidate preparation reuses the existing runtime and native provider locks. The
standalone package is assembled twice from the same prepared inputs. The full
Workbench core is assembled with the same source and Python archive, without
copying the speech model into it. `scripts/qualify_dictation_workbench.py` runs the
existing fictional core qualification and then invokes the actual Workbench
`dictate` command against the standalone package's exact external speech manifest.
Its one recording is the same pinned public fixture used by the standalone
qualification. The result must preserve the expected source, model, executable,
settings and unreviewed state, and both package inventories must remain unchanged.
This check does not add Workbench capabilities to the standalone allowlist.

For `windows-dispatch`, the provider prepares the upstream CPU backend variants
and retains the baseline x64 variant. All native files have exact inventory
entries. This recipe also applies one exact-source startup patch to the pinned
CLI, calling the maintained backend initialization API before model use and
checking its result. The upstream CLI's separate device-list command already
initializes backends, but its ordinary transcription path omits the call needed
by dynamic builds. The provider verifies original and patched file hashes and
records the canonical patch hash in `provenance.source_patches`; packaging
requires that exact declaration. The conservative recipe remains unpatched.
The model and upstream source lock are unchanged. The candidate README and
receipts distinguish the upstream base revision from this local build patch.

Existing MSVC tooling inspects the executable and each bundled DLL's
declared imports. The runner must account for those import names before the
candidate can be retained; this is not proof of transitive dependency closure on
another Windows installation. The backend probe reports one CPU device, without
claiming which instruction-set variant was selected.

The workflow also prepares a fresh conservative build with the identical model
and runs `scripts/compare_dictation_cpu.py` on the same runner and packaged Python.
It makes one conservative call followed by one dispatch call using the same
public recording, English language, automatic timestamps, two threads and a
300-second timeout. The receipt discloses each recipe's source patches; this is
a comparison of the two preparation recipes, not an isolated instruction-set
effect. Timing includes the full packaged CLI, inventory checks and
model loading. The receipt records failures, output hashes and the observed time
difference; it sets no performance or clinical threshold. The selected candidate
has already run during native/browser qualification, which can warm caches.
This single ordered pair has no dedicated warmup or cache control and cannot
establish cold-start latency or a general speedup.
The conservative baseline's browser flow is not repeated.

The success-only candidate artifact lasts seven days and contains:

| File | Purpose |
| --- | --- |
| `dictate-windows.zip` | Standalone transcription-only application, Python and the selected speech payload |
| `workbench-windows.zip` | Matching full Workbench core and Python, with no second speech payload |
| `dictate-manifest.json`, `workbench-manifest.json`, `speech-manifest.json` | Exact inventories and speech provenance |
| `candidate.json` | Inner file hashes, source/run identity, licence preservation and explicit open acceptance gates |
| Qualification, repeated-assembly and optional CPU-comparison receipts | Actual hosted observations, separate from real-device evidence |
| `READ-ME-FIRST.txt` | Extraction and shared-speech launch instructions |

The workflow verifies that both packages retain the exact `LICENSE.txt` from the
pinned official Windows Python archive at `runtime/python/LICENSE.txt`, including
the Microsoft Distributable Code conditions. The application and ASR components
retain their open-source notices; the complete Windows runtime bundle is not
described as wholly FOSS. Candidate retention makes no publisher-signature,
release, physical-microphone or clinical-accuracy claim.

After extracting the archives into sibling `dictate` and `workbench` directories,
run the standalone `START_WINDOWS.cmd`, or open PowerShell in `workbench` and use:

```powershell
.\aegis.cmd dictate --manifest "..\dictate\runtime\speech\manifest.json" `
  --expect-manifest REVIEWED_SPEECH_MANIFEST_SHA256 serve
```

The generated handover file supplies the actual speech manifest hash. Keep both
package inventories unchanged and place recordings and exported documentation
outside them. Workbench contains the wider suite; this command uses its explicit
transcription path. Physical-device and representative recording review still
follow the unchanged G2 deployment protocol.

The [follow-up evidence](../modules/aegisarchive/conductor/tracks/dictation_transcribe_20261215/actions-qualification-followup.json)
separates the historical Python 3.15.2 standard-user pass from the integrated
Python 3.15.3 ordinary platform passes and its failed standard-user startup.
The reused staging fix grants only the disposable test account read/execute
access to the private controller copy; the product export stays private.
Additional startup fields record parent ACL observations, entrypoint identity
and the child exit code without claiming an effective-access analysis. The
child still has to execute the complete qualification and pass write-refusal
and cleanup checks. Detailed hosted Windows receipts contain ephemeral runner
and trustee SIDs; the compact tracked receipt omits them. Native DLL listings
and these permission observations retain their stated coverage limits.

### Run the package check on a prepared machine

On a prepared development machine, the same check is available explicitly:

```bash
python3.15 -I -B scripts/qualify_dictation.py \
  --archive /packages/dictate-linux.tar.gz \
  --expect-archive REVIEWED_ARCHIVE_SHA256 \
  --expect-manifest REVIEWED_PACKAGE_MANIFEST_SHA256 \
  --browser-channel chrome \
  --output /receipts/dictation-qualification.json
```

This verification command needs the existing Playwright development dependency
and a sandbox-capable browser. Those are test-machine requirements, not new
dependencies in the standalone application. It reuses the package extractor,
Windows launcher quoting and browser acceptance runner. Failure receipts preserve
their completed stages and remain failed if browser or scratch cleanup fails.

## Engineering archive and open deployment gate

The owner authorised an engineering archive with G2 carried unchanged into the
[Workbench deployment-acceptance track](../conductor/tracks/dictation_deployment_acceptance_20261215/index.md).
The completed engineering record is archived in place. The
[final receipt](../modules/aegisarchive/conductor/tracks/dictation_transcribe_20261215/actions-qualification-final.json)
records the actual `14ed7a47` Windows standard-user pass on Python 3.15.3, all
three ordinary platform passes and source-bound receiving checks. PR 148 received
that engineering source; its linked archival follow-up records the separate
checks for the subsequent documentation. The frozen input paths
and historical receipts remain authoritative.

G2 stays open for actual Windows/macOS managed devices and physical microphones,
representative licensed documentation audio and specialist error adjudication.
Hosted qualification does not satisfy those conditions or publish a binary/model
release. The same reviewed package and transcription adapter remain in use.
