# Forge reviewed automation verification

## Implementation and local tests — 9 December 2026

Source revision `d16f666e5061d80f7044c188a223f3734148a5de` adds a
reviewed, single-local-file effect profile to the existing execution ledger.
It simulates a declared transition without executing it; records the selected
file's observed postcondition; and binds separately reviewed recovery or
compensation to the prior plan, receipt, assessment and caller attestations.
The destination hold covers this profile in the same ledger only. Generic
command plans and other data roots do not participate, and the command itself
is not confined by the effect profile. Renamed targets, unobserved effects,
process descendants and the truth of caller attestations require independent
reconciliation. No automatic retry or rollback was added.

On macOS 27.2.1 arm64 with repo-local CPython 3.15.2, all 31 Forge tests
passed, compared with the 15-test baseline. They use fictional temporary
files and include stale bindings, symlinks, failed and interrupted attempts,
timeout, destination holds, separately reviewed compensation and recovery,
CLI routes, and relocation of the portable bundle. The selected existing
Knowledge–Motion–Forge synthetic journey passed, as did a new end-to-end
file-effect receipt exchange through Motion and Knowledge and the existing
read-only Forge review-queue test. Workbench integrity on the clean source
revision returned `ok: true`, with Forge Git tree
`dd460bb5ee35962e794341fc8d57fb2fe6d0ee0e`. The normal commit hooks passed,
including the staged secret scan. These are local results, not hosted or
target-device acceptance.

The portable bundle now includes the new helper and its notices. Forge's
project-owned licence is Apache-2.0, while the original MIT licence and
copyright notice are retained in `LICENSE-MIT`; the third-party model
template's Apache attribution is retained in `NOTICE`.

## Bounded macOS sandbox observations

Both probes used fictional files, a separate reviewed effect plan and a
private data root. They read the tested source revision and separately checked
the transitive Python executable's hash. The successful marker had SHA-256
`fda0c6dbbd27bb4682f2931877d6c3e6b408e65b07feb9b4c1e9cc29b1a2cda2`.

- `/usr/bin/sandbox-exec` ran one explicit `allow default` profile denying
  file writes beneath one selected directory. Its reviewed plan
  `89b885e0bf97402ac1dd83b99481d34dc15131c6691e2f17c86acfb9f98a6e8e`
  succeeded: the allowed marker was created and the denied marker was absent.
  Private evidence is under
  `~/.aegis-workbench/evaluations/forge-reviewed-automation-20261209/macos-sandbox-ehf9x7dr/`.
  Its `plan.json` and `readback.json` hashes are respectively
  `4b5040c00d0e3d57a8d1270e93906062da36788ef3fde3049779f80de7486d5b` and
  `5314277e6cadfe2eaa09c47605992fbdc674da38964502c2f2554e9f99d6f5ad`.
- Codex CLI 0.173.0 first returned exit 2 with neither fictional marker
  created. A separate read-only diagnostic with the same options reported a
  missing `--permission-profile`; the original output was discarded by the
  receipt policy, so this is a diagnostic reproduction, not retained stderr
  from the original attempt. The recorded destination matched its prior
  absent state and no matching probe process was visible. After explicit
  review and reconciliation, the bound recovery plan
  `8d5c5366545ee7aea59828fa5f2c93cb67af8493d6a3064e2541fc1041183aa2`
  selected the built-in `:workspace` profile and succeeded: the workspace
  marker was created and the selected outside marker was absent. The failed
  receipt remains in the ledger. Private plan, assessment and readbacks are
  under `~/.aegis-workbench/evaluations/forge-reviewed-automation-20261209/codex-workspace-sandbox-_yyzn1z5/`;
  `recovery-plan.json` has SHA-256
  `a4e8b8c22204e6ef4722b1f00476c82026481135b4cdc1b2417d04a43a6cdbd6` and
  `recovery-readback.json` has SHA-256
  `a340aeaf5d25fb2e8d249a29db7fb297fa68ee89eb64f920e60eb4f8887670f7`.

These results test only the two selected file writes on this Mac. They do not
qualify network restrictions, other filesystem paths, descendants, UI access,
Windows sandboxing or managed policy. The first profile expressly allows
everything except the selected denial. The Codex CLI's built-in workspace
profile is defined in its [versioned source](https://github.com/openai/codex/blob/rust-v0.173.0/codex-rs/core/src/config/permissions.rs).

## Open capability and integration limits

The repo-local Python environment did not contain the optional Playwright,
Robot Framework, RPA.Windows or pywinauto distributions. No external browser
was launched: the user's internal-browser-only direction does not qualify a
Forge-driven external Playwright browser. Desktop automation and the selected
managed Windows device remain unqualified; the saved `pleiades-win` SSH route
timed out during this work. The older hosted Windows browser receipt in the
plan covers its recorded prior revision and fictional loopback case, not this
implementation or the managed device. The local branch inherits an unresolved
Rust4PM dependency-security blocker from Motion and is not promoted to main.

Rollback the source increment by reverting its implementation commit and the
associated Conductor documentation together. Preserve the private plans and
ledger receipts; a source rollback must not erase evidence of attempted effects.

## Reviewed Automation, 15 December 2026

[Local review](../../../conductor/archive/reviewed_automation_20261215/review.md)
started at `d3a6a3e` with Forge tree `985b808347512871f99d63b271a64b435ab702a4`.
The implementation and test corrections are in `6d0ff76`. Workbench
`f7a52e36e1b0a614b074453657a2bfd766d5b7fa` verified Forge tree
`019b48f8ef0f79cf54187b57890607707295766d`.

### Tests and review

On macOS ARM64, repository Python 3.15.3 passed all 32 baseline Forge
tests. The new cases reproduced destination changes during planning, stale
receipt reuse, incomplete recovery history and lost workflow results.
After repair, `python -B -m unittest -v` in Forge passed all 40 tests,
including temporary Git and offline uv work, CLI recovery, the browser
bundle fixture and its relocated file and licence checks.

Two focused Workbench queue tests passed. The first intervention check
refused a dirty checkout. On the clean revision above it passed with the
rest of the root suite. Of 74 tests, 73 passed and one required the
Windows command interpreter. The file receipt travelled through Motion and
Knowledge. Both read-only reviewers approved local closure, including the
case where a pending step depended on an earlier recovery with a missing
ancestor. Compiler and Git whitespace checks passed.

### One selected file restriction on this Mac

Fresh private fixtures live under
`~/.aegis-workbench/evaluations/reviewed-automation-review-20261215/mac-file-probe/`.
The simulation left both markers and the ledger absent. The reviewed plan
`f010cd7159f8b49cbc44e3f67fbf0df5d8c2c7b88159a9e458f715c79466e5d1`
ran once with `/usr/bin/sandbox-exec`. The profile allowed other operations
and denied writes under one fictional directory. The probe caught a
permission refusal there and wrote the expected marker elsewhere.
`inspect-effect` matched the receipt and `health` counted one success.

| Evidence | SHA-256 |
| --- | --- |
| Sandbox executable | `10cf4a46a575e4747d2419cf343800db0d11ae6e6e9b8415998d3d8f336b2a92` |
| Selected interpreter | `635ed205310195dfe5d70eea5dce52c138e315fab289c90b1f61f7e79072308e` |
| Allowed marker | `fda0c6dbbd27bb4682f2931877d6c3e6b408e65b07feb9b4c1e9cc29b1a2cda2` |
| Saved receipt | `22d578665f35c691f050c9a5c0ba666fc38c8cdd6254d0b8f26c17e2a949bb90` |
| Saved assessment | `68f4c1fabacdeaf1caf23b602e4f960004022795db073a9f9e710bcad1b296e3` |
| Readback | `d8ecb4b646cccfb34a401c12f904901a609412a14d7c2bab4924a2ba72b5ac3e` |

Both executables matched their selected hashes before and after the run.
The earlier macOS plan and readback and the Codex recovery plan and
readback matched all four 9 December hashes. No prior attempt was replayed.
These observations cover only the selected local writes.

### Hosted and device limits

The 9 December implementation and the later Windows identity fix reached
main in PR #146. At `c6a4a56`, [Forge module checks](https://github.com/edithatogo/aegisworkbench/actions/runs/49436823533)
passed on Ubuntu, macOS and Windows. The [Windows portable run](https://github.com/edithatogo/aegisworkbench/actions/runs/49436823632)
skipped its optional Forge browser job. Neither run tested the new local
revision. The bridge repair in Motion supersedes the earlier integration
blocker. Its remaining dependency limits are tracked in Motion.

The configured PleiadesWIN SSH route timed out. Forge's local environment
reported no Python Playwright, Robot Framework, RPA.Windows or pywinauto
distribution. Browser and desktop interaction, managed policy, wider
sandbox controls, process descendants and other destination providers remain
unqualified. No real account or workflow ran. Roll back the code and tests
together as described in the review and retain every original receipt.
