# ClusterFuzzLite Python builder candidate

Issue #117, alerts #95 and #96. Base `d3f42fcc4bed264e72b340294e0cb6bbd3986726`.
The owner authorized continued security repair, Actions qualification and reviewed PR
integration on 1 December 2026 (Australia/Brisbane), including this bounded candidate's
publication (G1). This record does not claim completed fuzz qualification or alert closure.

## Independent registry evidence

The official registry served the candidate's
[immutable manifest](https://gcr.io/v2/oss-fuzz-base/base-builder-python/manifests/sha256:555fd42d9373f7ca4b3dcc1f2f7c7e38b77c614ebe34a127967e08d83d7f6fae).
The 8,496-byte manifest body, hashed locally without an added trailing newline,
produced SHA-256 `555fd42d9373f7ca4b3dcc1f2f7c7e38b77c614ebe34a127967e08d83d7f6fae`.
This independently confirms the registry object suggested by the main Scorecard report.

- Schema version: 2; media type: `application/vnd.docker.distribution.manifest.v2+json`.
- Config: `sha256:b489f0aae2b515a436c80fe4e5e74729165edf40259ba306b8c97f31e4510151`, 27657 bytes.
- Layers: 39; total compressed bytes: 758767717.
- Source: official `gcr.io/oss-fuzz-base/base-builder-python`; no substituted mirror.
- Platform and execution remain hosted acceptance conditions, not assumptions from the name.

Both Dockerfiles now use that exact digest. The existing manually dispatched/scheduled
workflow checks both references, hashes the official immutable manifest's exact bytes,
verifies its configuration descriptor, pulls the immutable image for Linux amd64,
verifies the resolved OS/architecture, prints its RepoDigests and executes
the builder's actual Python under network denial before existing build/fuzz steps.
The build and run action pins, address sanitizer, 300-second code-change run,
bad-build policy, SARIF output and permissions are retained.

## Root and nested source binding

The root Dockerfile copies `modules/aegisarchive` to `$SRC/aegisarchive`;
the nested standalone Dockerfile copies that same module directory as its build context.
Both use that directory as WORKDIR and copy the identical build script to `$SRC/`.
There are no tracked `.dockerignore` files in either context at this revision.

- Both `build.sh` Git blobs: `9ad40f4307b7c027d5a1fe6655f8109ac00226ba`.
- Both `project.yaml` Git blobs: `d1ad0ae50f56cd39cfc88a8040bf3dc2681132ba`.
- The workflow compares the two scripts and project descriptors before building.
- The three unchanged harnesses are `fuzz_cdx_search.py`, `fuzz_mcp_rpc.py`
  and `fuzz_warc_parse.py`; all are compiled by the same build script from the same
  Archive tree. Actual all-three execution and coverage must be verified in retained logs.

## Acceptance

Dispatch the existing `.github/workflows/cflite_pr.yml` on this exact candidate branch;
there are no manual inputs. Require the immutable pull/config/platform checks and actual
successful build and fuzz execution for all three harnesses. A wrapper status or zero
selected targets is insufficient. Keep draft until that evidence, applicable exact-head
checks and independent review pass, then verify receiving main and the actual alert IDs.
No local Docker runtime was available; the registry proof alone does not qualify the image.

The first two hosted attempts ([46441046249](https://github.com/edithatogo/aegisworkbench/actions/runs/46441046249)
and [46441946943](https://github.com/edithatogo/aegisworkbench/actions/runs/46441946943))
pulled the exact immutable image but stopped before the build. The diagnostic attempt
confirmed `linux/amd64` and showed that this runner reports the manifest digest as
Docker's image ID. The original check incorrectly treated that ID as the configuration
digest. Verification now hashes the official registry manifest body and checks its exact
configuration descriptor, without depending on Docker's image ID representation.
Actual build and all-three harness execution remain outstanding.

Rollback is a reviewed revert. No mutable fallback, image trust exception, skipped harness
or weakened fuzz check is permitted.

## Workbench integration on 15 December 2026

The #141 registry response matched SHA-256
`63ec2069b22b836288c00fca89029c41e14d08590f022fe3386d091c25d79c98`.
The 26,952-byte Linux amd64 configuration matched
`a20c29f8491b130620f8ceada35ea0564779b07a96d0230e506b42ca257fe5a2`.
The vendor image carries Python 3.11.13. Both Dockerfiles now select the
verified Linux x86-64 Python 3.15.3 archive from the portable inventory,
the Atheris source from Fuzz smoke and a hash-locked PyInstaller toolchain.
The workflow imports the tools with networking denied before building the
three harnesses. The build also checks the actual interpreter and packager.

[The first hosted trial](https://github.com/edithatogo/aegisworkbench/actions/runs/49507498226)
passed the builder check. The address sanitizer, existing code-change run,
300-second budget and failure policy remain in force. Confirm both the build
and run jobs before recording runtime qualification.

The same integration aligns the #143 Linux workflow lint lock with the
development dependency at 1.33.1. Both downloaded wheels matched their
published hashes. The macOS controls detected template injection and
accepted the negative fixture. The Workbench Dictation job now observes
the Playwright manifest and lock in #142 as well as its own workflow.
