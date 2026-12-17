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

## Signed release inventory

Use the tested bytes from a single commit. The manual **Release artefacts**
workflow with empty inputs still creates a two-source preview and its build
provenance. The preview checksum file belongs only to that run. A release
requires a new inventory covering the following seven archives.

| Role | Name with the approved version in place of VERSION |
| --- | --- |
| Archive source | `aegisarchive-VERSION.tar.gz` |
| Workbench source | `aegisworkbench-VERSION.tar.gz` |
| Linux ARM64 and x86-64 | `aegisworkbench-VERSION-linux-{arm64,x86_64}.tar.gz` |
| macOS ARM64 and x86-64 | `aegisworkbench-VERSION-macos-{arm64,x86_64}.tar.gz` |
| Windows AMD64 | `aegisworkbench-VERSION-windows-amd64.zip` |

Use a private directory outside Git. Keep the original hosted preview
provenance and the five runtime receipts separately. The portable workflow
retains receipts. Retain the actual tested archives locally or reproduce
their exact digests from pinned inputs. A rebuild with different bytes
requires a new matching runtime receipt. Changing the Archive directory
prefix also changes its digest. Workbench stores the revision inside each
package. The version belongs to the release names and inventory.

### Private preparation

Set `VERSION` to the approved version string and `REVISION` to the full
commit ID. Preparing a private inventory does not create a tag. Use the
qualified repo-local Python in a clean checkout containing that commit.
Set `RECEIPTS` to the directory of five private reports named by target,
such as `linux-arm64.json`. Use a separate directory for `PACKAGES`.

- **Six archives** — Start with the Workbench source and five tested portable
  cores. Build the missing Archive source with the optional step below.
- **Seven archives** — If you already have the versioned Archive source,
  skip the build step and inventory the seven files as they are.
- **Already signed** — Keep the signed directory intact. Define
  `release_check` and go straight to the signature verification below.

Define the local helper in your shell.

```sh
release_check() {
  .venv/bin/python -I -B scripts/release_assets.py --version "$VERSION" --revision "$REVISION" "$@"
}
```

Only for the six-archive starting point, create the seventh archive with
overwrite protection. If the command fails, stop and inspect the directory.

```sh
(
  set -euC
  stamp=$(git show -s --format=%cI "$REVISION")
  git archive --format=tar.gz --mtime="$stamp" --prefix="aegisarchive-$VERSION/" \
    "$REVISION:modules/aegisarchive" > "$PACKAGES/aegisarchive-$VERSION.tar.gz"
)
```

With exactly seven unsigned archives, generate a fresh inventory. Use a
new output path if a previous inventory exists. Preserve it with its evidence.

```sh
(
  set -euC
  release_check inventory "$PACKAGES" --receipts "$RECEIPTS" > "$RECEIPTS/SHA256SUMS"
  cat "$RECEIPTS/SHA256SUMS" > "$PACKAGES/SHA256SUMS"
)
```

Review the list, then use the approved offline signer
to make an ASCII-armoured detached signature `SHA256SUMS.asc`. Add only
the approved public export `aegis-workbench-release.asc` alongside the list
and signature. Never store private keys or passphrases in Git or Actions.
For this key, verify primary fingerprint
`829B0BE6096097670981235E4AC4EC173BADC6D6` independently. Key rotation
requires reviewing the pinned export digest and both fingerprints.

Run `release_check verify "$PACKAGES"` with GnuPG and gpgv installed. Record
the returned inventory SHA-256. This local path needs no network or write
permissions on GitHub. Any changed byte or filename invalidates the approval
for that selection. Keep privacy, rights, accessibility, platform and
publication decisions separate from signature verification.

### Draft staging and readback

Staging uploads files to GitHub. It requires separate approval for that
destination and a reviewed Forge plan bound to the exact script, inputs,
revision, release ID and inventory digest. Use a pre-existing empty draft
targeting the full commit. The approved CLI invocation is `release_check
stage "$PACKAGES" --receipts "$RECEIPTS" --release-id "$ID"
--expect-inventory "$DIGEST"`. This command has no release creation,
overwrite, deletion or publication option. It adds a deterministic
`UNSIGNED-provenance.json` selection statement naming all seven signed
subjects. It makes no new hosted build claims.

On a timeout or partial upload, stop. Inspect the numeric draft ID, names,
states and digests and preserve the Forge receipt. Do not retry or replace
existing assets automatically. For a complete draft, use `release_check
remote --draft --release-id "$ID"` with a CLI identity that can read it.
The manual workflow also accepts the draft ID and expected version when the
runner can read that draft. Select the exact commit on dispatch. Missing
access is a failed check. The manual source preview cannot upload to a release.

Before any separate publication decision, verify the exact draft assets again.
On a published release event the read-only workflow downloads and verifies the
11 assets against the event commit and tag. This is a post-publication audit.
It cannot prevent a human publishing early. No workflow job publishes, repairs
or substitutes assets.
