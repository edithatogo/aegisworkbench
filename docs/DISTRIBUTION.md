# Source and portable distribution

The builders create local candidate artifacts from a clean committed tree.
They do not publish a release or establish target-device acceptance. Keep
private evidence, captured content, credentials, checkpoints and model files
outside the application and outside any source export intended for others.
Review the actual selection and rights before sharing an artifact.

Both source exports honour Archive’s Git export exclusions. They omit historical
machine-local receipts. The portable builds inherit this selection. The original
records remain in Git. Review new evidence for identifying paths and device
names before adding it to an export.

## Source export

Use the repository’s qualified Python 3.15.3 environment. Choose new paths
outside the checkout. The builder reserves the destination, exports one
commit and refuses to label it if the checked revision moves during export.

```sh
.venv/bin/python -I -B scripts/build_bundle.py \
  --destination /private/new-workbench-source --archive /private/workbench-source.tar.gz
.venv/bin/python -I -B /private/new-workbench-source/workbench.py verify
```

The source archive contains no Python runtime. Its release metadata records the
exact commit, module trees and builder Python and zlib versions. Rebuild
with the same source and environment, then compare the two archives byte
for byte. For a release preview, the hosted builder extracts the finished
archive, compares it to staging and checks its revision against the run.
The inventory detects changes relative to the manifest. It cannot identify
the publisher.

## Portable core package

The portable package includes the source export and a pinned CPython 3.15.3
runtime for one selected platform. The existing Archive pin records are the
source of runtime URLs and SHA-256 values. An explicit online input step can
download the pinned archive and the separately pinned
licence texts. It creates a new input directory and stops on a failed or
mismatched download. Preserve and inspect any partial result before a new
attempt.

```sh
.venv/bin/python -I -B scripts/fetch_portable_inputs.py \
  --target native --destination /private/new-portable-inputs
.venv/bin/python -I -B scripts/portable_bundle.py build \
  --target macos-arm64 --python-archive /private/new-portable-inputs/python.tar.gz \
  --licences /private/new-portable-inputs/licenses \
  --destination /private/new-portable-package --archive /private/workbench-portable.tar.gz
```

Use the target printed by the input step. The available pins are `macos-arm64`,
`macos-x86_64`, `linux-arm64`, `linux-x86_64` and `windows-amd64`. Windows
uses the official embedded ZIP and its output archive should have a `.zip`
name. Other targets use a `.tar.gz` archive. All builds require the pinned
licence directory. The Linux package omits the
optional `share/terminfo` database because its case-distinct aliases cannot be
safely assembled on every host. See `PRUNED.txt` for that selection. Runtime
file links are materialized as files. The package retains the runtime's own
Python licence, 25 separately pinned licence files from the standalone
runtime project and project and module notices. The Windows embedded runtime
uses a separate Python.org archive. Its component and redistribution rights
still need review before publication.

Obtain both digests from a trusted separate channel. Check the archive
SHA-256 before extracting to a new location. Use the trusted checkout to
verify the extracted package before starting its launcher. The verifier
reads the candidate as data and checks its runtime, licence files, launchers
and recorded revisions.

```sh
.venv/bin/python -I -B scripts/portable_bundle.py verify \
  --package /private/new-portable-package --expect-manifest REVIEWED_MANIFEST_SHA256
```

From inside the verified package, use `./aegis.sh` on Linux or macOS. On
Windows use `aegis.cmd` with the same arguments and a Windows data path.

```sh
./aegis.sh --verify-package --expect-manifest REVIEWED_MANIFEST_SHA256
./aegis.sh --data-root /private/aegis-data doctor
```

The launcher selects the package’s interpreter. Set `--data-root` or
`AEGIS_DATA_ROOT` outside the entire package, including its runtime.
The inventory compares file bytes. Native execution checks whether the
launcher can start. A matching inventory alone cannot establish trust in
a replacement manifest or provide a sandbox.

The core package does not include Node, browser binaries, models, the optional
ICS provider or native mining/automation providers. Those require their own
review, licences and platform tests. Linux and macOS still use operating-system
libraries. A successful
core smoke test does not establish model quality, internet isolation, managed
policy, real-site access, accessibility conformance or user acceptance.

## Qualification and release metadata

`scripts/qualify_portable.py` checks the exact archive and manifest hashes,
extracts and relocates the package to a path with spaces, then exercises the
actual bundled interpreter, SQLite FTS5, launcher, Archive help, a fictional
Knowledge import, a fictional Motion analysis and an explicitly reviewed
Forge effect. It verifies the package inventory again afterward. Its JSON
receipt records the fictional Forge plan and receipt event, the tested platform
and the source revision. Inspect the receipt before claiming support for a
specific platform. If a relocated check fails, inspect the reported scratch
directory and reconcile any Forge attempt before starting another test.

```sh
.venv/bin/python -I -B scripts/qualify_portable.py --archive /private/workbench-portable.tar.gz \
  --expect-archive REVIEWED_ARCHIVE_SHA256 --expect-manifest REVIEWED_MANIFEST_SHA256 \
  --output /private/new-runtime-receipt.json
```

The three-platform GitHub workflow builds twice on each hosted OS and
checks the relocated receipt against that run’s commit and file hashes.
Use the receipt’s revision when comparing runs. A pull request can test a
temporary merge commit. A hosted run cannot establish managed-device policy.
The release workflow produces a self-reported in-toto statement in
`UNSIGNED-provenance.json`. It has no publisher signature. Security, privacy,
redistribution rights, accessibility and publication permission remain
separate release decisions.
