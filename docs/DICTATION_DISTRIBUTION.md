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
accepts only the `transcribe` and `transcription_model` asset roles, their exact
payload files and the provider's notice directory. Arbitrary extra executables,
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

The same workflow has two manual options. Normal pull-request runs keep the
three-platform native and browser matrix; neither extra option runs automatically.
In GitHub Actions, choose **Dictation native and browser qualification**, select
the reviewed branch or tag, and supply its full commit SHA. The checked-out
revision, dispatch event revision and `expected_revision` must all agree before
preparation starts. A moved branch or mismatched SHA fails this check.

| Manual input | Default | Scope |
| --- | --- | --- |
| `expected_revision` | Required | Full lowercase 40-character commit SHA of the selected ref |
| `windows_standard_user` | `false` | Extend the existing Windows matrix job with a disposable standard-user account, actual ACL observations and native declared-import inspection |
| `diagnostic_evaluation` | `false` | Add a bounded Linux job for the two pinned models and frozen public fictional recordings |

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

Both jobs retain artifacts on success or failure for 30 days, named with the exact
source SHA. The matrix artifact contains the ordinary receipts and build log;
the Windows artifact additionally contains `aegis-dictation-windows-standard-user.json`,
`aegis-dictation-windows-qualification.json` and, when applicable, a content-free
failure receipt. The diagnostic artifact contains the frozen plan, selected public
input cache and notices, raw public-only results, scores, stage/status receipt and
model preparation/build evidence. Native binaries, Python bundles and model
weights are not uploaded as release artifacts. Retain reviewed receipt hashes
outside the workflow before the artifact retention period ends.

These jobs establish only what they observe on disposable hosted runners.
Physical microphones, clinic-device policy, independent audio/reference review,
representative documentation accuracy and deployment acceptance remain separate.
The sandbox stays enabled, and egress auditing is not a network-denial test.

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
