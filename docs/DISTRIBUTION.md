# Source and portable distribution

The builders create local candidate artifacts from a clean committed tree.
They do not publish a release or establish target-device acceptance. Keep
private evidence, captured content, credentials, checkpoints and model files
outside the application and outside any source export intended for others.
Review the actual selection and rights before sharing an artifact.

## Source export

Use the repository's qualified Python 3.15.2 environment and choose new paths
outside the checkout:

```sh
.venv/bin/python -I -B scripts/build_bundle.py \
  --destination /private/new-workbench-source --archive /private/workbench-source.tar.gz
.venv/bin/python -I -B /private/new-workbench-source/workbench.py verify
```

The source archive contains no Python runtime. Its release metadata records the
exact commit, module trees and builder Python/zlib versions; it does not claim
a version, publication, signature or platform qualification. Two builds from
the same committed source and Python/zlib environment produce identical bytes.
An inventory detects changes relative to its manifest; it is not a signature.

## Portable core package

The portable package includes the source export and a pinned CPython 3.15.2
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

Use the target printed by the input step. Supported pins are `macos-arm64`,
`macos-x86_64`, `linux-arm64`, `linux-x86_64` and `windows-amd64`. Windows
uses the official embedded ZIP and its output archive should have a `.zip`
name. Other targets use a `.tar.gz` archive. All builds require the pinned
licence directory. The Linux package omits the
optional `share/terminfo` database because its case-distinct aliases cannot be
safely assembled on every host; `PRUNED.txt` records that selection. Runtime
file links are materialized as files. The package retains the runtime's own
Python licence, the separately pinned third-party licence texts and the
project/module notices. Windows embedded-runtime component and redistributable
rights still require qualification before publication.

After extracting to a new location, verify against the manifest SHA-256
obtained from a trusted separate channel, then invoke the CLI. On Linux or
macOS use `./aegis.sh`; on Windows use `aegis.cmd` with the same arguments.

```sh
./aegis.sh --verify-package --expect-manifest REVIEWED_MANIFEST_SHA256
./aegis.sh --data-root /private/aegis-data doctor
```

The launcher selects only the package's interpreter and keeps writable data
outside the application. The manifest covers application and runtime file
bytes; file mode is checked by native execution, not by the cross-platform
inventory. Keep the manifest digest separately: an attacker who replaces both
the files and the manifest can otherwise produce a consistent inventory.
Package verification is not publisher authentication or a sandbox.

The core package does not include Node, browser binaries, models, the optional
ICS provider or native mining/automation providers. Those require their own
review, licences and platform tests. Linux and macOS still use operating-system
libraries; the package is not a complete operating system image. A successful
core smoke test does not establish model quality, internet isolation, managed
policy, real-site access, accessibility conformance or user acceptance.

## Qualification and release metadata

`scripts/qualify_portable.py` checks the exact archive and manifest hashes,
extracts and relocates the package to a path with spaces, then exercises the
actual bundled interpreter, SQLite FTS5, launcher, Archive help, a fictional
Knowledge import, a fictional Motion analysis and an explicitly reviewed
Forge effect. It verifies the package inventory again afterward. Its JSON
receipt records the fictional Forge plan and receipt event, the tested platform
and the source revision; it does not assert network isolation or provider
qualification. If qualification fails, its scratch directory is retained and
its path is reported so any partially executed effect can be reconciled.

The three-platform GitHub workflow is prepared to build twice and run that
smoke test on each hosted OS. Read the actual run results for the exact commit;
workflow configuration alone is not a passed test or managed-device evidence.
The release workflow's `UNSIGNED-provenance.json` is a self-reported in-toto
statement, not a signed attestation. Release publication, existing security
gates, rights review and accessibility acceptance remain separate decisions.
