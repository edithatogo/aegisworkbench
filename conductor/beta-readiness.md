# First qualified beta — scope and acceptance ledger

Owner authorization: incorporate the beta-delivery recommendations and implement the next available bounded work. This is a post-R11 companion to [the delivery plan](plan.md), not a replacement for historical verification or the R12 roadmap proposed in PR #124. Snapshot of the observed receiving main: `83e67f96c9c5c735455e21ba7a1645060f5411ec`. Update observed states only against actual evidence. No release or Pages activation is authorized by this ledger alone.

Use the [current qualification record](#qualification-and-release-gates) for
decisions. The initial requirement table and lane assignments below retain
their historical snapshot. The [received implementation](./tracks/functional_followup_20261218/verification.md)
extends B04 to B06, B09 and B12. The signed rehearsal at `f76f42a` includes these changes, the paired verifier, passage comparisons and optional abstention control. Motion adds paired label evaluation, typed object histories, explicit directed relationships, Petri-net coverage, the Kairos FIFO handoff and checks for OCEL JSON field loss.
The [15 December integration record](./archive/workbench_integration_20261215/index.md)
preserves the earlier receiving history.

## Definition of the beta

The product is one repository containing Archive, Knowledge, Motion and Forge, with a local evidence workspace and reviewed automation. Prefer an independently qualified small release to expanding the architecture. Keep the original Archive name and histories.

| ID | MoSCoW | Requirement and boundary | Originally evidenced stage | Responsible lane / next evidence |
| --- | --- | --- | --- | --- |
| B01 | Must | Four-module immutable checkout, separate explicit data root, integrity verification | Integrated | Integration: history-preserving #114, exact receiving checks; final distribution still separate |
| B02 | Must | Scoped four-module console; action-level CLI/GUI parity for supported actions | Integrated baseline; expanded interface implemented on branch | Interface #124 then #127; preserve #129 attended portal and #126 calendar behavior; actual three-platform rendered browser and parity evidence |
| B03 | Must | Documented first run, synthetic demonstration, accessible navigation | Implemented; qualification held | Product #121/#123; actual first-run and render on current receiving tree; accessibility local baseline/profile/leak/hooks and keyboard/assistive-technology evidence |
| B04 | Must | Explicitly selected local files, EML and exported calendar pages, cited retrieval, reviewed graph links and withdrawal | Integrated baseline | Knowledge #126 and parent acceptance; exercise real import/search/withdrawal paths, keep provenance and original bytes; no account acquisition |
| B05 | Must | Revisioned manual observations, descriptive reports, XES/OCEL evidence exchange | Integrated baseline | Motion: prove current receiver against synthetic cases; continuous/native capture and advanced mining are separate |
| B06 | Must | Reviewed Forge plan, bounded terminal execution and durable receipts; console review only | Integrated baseline | Forge: actual synthetic plan, exact intent, effect and replay/ambiguity tests; no new GUI execution/approval endpoint or unattended external write |
| B07 | Must | Relocatable standard-user Windows, offline operation and manifest integrity | Integrated portable browser/model foundation #129; full final package held | Distribution: actual full relocated native receipts on Linux, macOS and Windows; managed device policy is a separate, explicit gate |
| B08 | Must | Security, privacy and accessibility baseline; truthful capability statements | Integrated controls; qualification held | Security #117/#119/#122/#130/#131; all required contexts plus applicable gates, current alert dispositions, rights/privacy review, no unqualified provider promotion |
| B09 | Should | Qualified local embedding, reranking and inference | Integrated adapters and portable model foundation; quality qualification held | Archive: immutable assets, actual hardware measurements, independent held-out labels, abstention and scope/withdrawal checks |
| B10 | Should | Offline ICS recurrence, exceptions, timezones and revision-bound coverage | Integrated observed-instance baseline; #126 implemented on branch | Knowledge: receive #126; qualify maintained recurrence packages and cases; unknown is not free |
| B11 | Should | Portable macOS/Linux user distributions and native process discovery/conformance | Implemented source export and provider smoke boundaries | Distribution/Motion: actual target runtimes and exact native provider fixtures, not inferred from Linux or source-only success |
| B12 | Could | Advanced entity resolution, causal analysis, costing/simulation, hardware-aware selection and continuous improvement | Implemented foundations only | Archive/Motion/Forge/parent: existing contracts, independent evaluation and separately qualified optional providers |
| B13 | Won't yet | Unrestricted autonomy, live direct mail/calendar acquisition, unattended external writes or unqualified model/provider defaults | Deferred | Separate approval and provider qualification required; keep current fail-closed behavior |

Stages are cumulative and scoped, not percentages: **Designed** = requirements and test criteria; **Implemented** = exact branch/source exists; **Integrated** = accepted ancestor of main; **Qualified** = actual applicable test receipts on the identified target, exact revision and environment; **Release-ready** = qualifying build and distribution, current-head review, security/rights/privacy/documentation/accessibility gates and approval. Unknown evidence stays unknown. A stage for a baseline does not advance a broader requirement.

## Existing owners and sequencing

One integration coordinator retains shared files, protected merges and receiving-main acceptance. The following lanes are logical ownership boundaries, not requests to create competing agents or branches.

| Lane | Existing work | Next independently owned increment |
| --- | --- | --- |
| Integration | #114 received; #125 metadata; #124 owns plan.md | Reconcile current base, preserve #129, receive only independently qualified PRs serially |
| Interface | #124 action catalogue, #127 stacked console | #124 and #126 before reconciling #127; preserve portal scope, diagnose actual browser readiness, then action-by-action acceptance |
| Knowledge | #126 | Offline recurrence and cross-module withdrawal only after current contracts and dependency/owner qualification |
| Local AI | Archive model and evaluator owners | Independent retrieval/reranking/abstention evaluation with frozen labels; no new model default |
| Process intelligence | Motion owner, existing native receiver | Exact provider fixtures; measured descriptive analysis before causal claims |
| Automation | Forge owner | Reuse existing plan/receipt contracts; synthetic idempotency and recovery before compensation |
| Security | #117, #119, #122, #130, #131 | Diagnose exact failing evidence; no gate changes, telemetry changes, suppression or provider promotion |
| Product/distribution | #121, #123 and existing native/release owners | Real first-run, accessibility, portable packaging, source rights and truthful docs |

This increment owns only this companion ledger and [the beta journey test](../tests/test_beta_journeys.py). It does not own plan.md, README, ACCESSIBILITY.md, suite.json, the shared dispatcher, module source, existing tests or workflows. Reconcile the companion into the accepted R12 plan after #124 with its owner; avoid duplicated status claims.

## Synthetic user journeys

Reuse existing owner tests and their actual commands. Do not introduce a second acceptance framework. Run the focused test through the current interpreter and existing root unittest discovery on all three platforms. The local distribution branch selects CPython 3.15.3 for Workbench acceptance. Preserve the version and network restrictions.

| Journey | Existing / added evidence path | Exit condition |
| --- | --- | --- |
| J01 Local document, EML and calendar intake; inspect citations; withdraw a reviewed revision | tests/test_beta_journeys.py (new); tests/test_workbench.py; Knowledge acceptance | Actual parent CLI imports, source and revision identities, calendar conflict proposal, reviewed graph evidence, stale withdrawal refusal, current search/graph invalidation and unchanged originals |
| J02 First run and private loopback console | #123; existing tests/test_r8.py; #124/#127 | Real documented bootstrap; exact action parity and rendered browser checks on three platforms; no unselected records or token exposure |
| J03 Observe and describe a process | tests/test_workbench.py; Motion tests | Real selected synthetic report, revision and XES/OCEL identities; descriptive evidence, not causal proof |
| J04 Review and execute one harmless local plan; reconcile repeat | tests/test_workbench.py; Forge tests | Exact plan/input binding, actual local receipt, no repeat execution and unchanged unrelated files |
| J05 Selected cross-module evidence and withdrawal | tests/test_shared.py, tests/test_r8.py, tests/test_workbench.py; J01 adds real intake lifecycle | Reject stale reviewed links; independently extend to Motion/Forge derivative withdrawal without deleting authoritative receipts |
| J06 Recover derived index and preserve authoritative records | tests/test_workbench.py | Read-only diagnosis, explicit derived repair and unchanged authoritative rows; refuse corrupt source recovery |
| J07 Relocate verified bundle and start offline without administrator rights | scripts/build_bundle.py, portable and native workflows | Exact final application/runtime/model inventory, denied external egress, actual target-account execution on each supported platform; deterministic source archives alone insufficient |
| J08 Accessibility and evidence-based product presentation | #121, #123, #127, root ACCESSIBILITY.md | Real screenshots/demo only after acceptance; keyboard/focus/labels and actual assistive-technology review; no unsupported conformance claim |

Focused: python -B -m unittest discover -s tests -p test_beta_journeys.py -v

Root acceptance: python -B -m unittest discover -s tests -v

The new test exercises real CLI paths using fictional inputs and temporary user-owned storage. It does not claim browser rendering, actual offline network isolation, native qualification, model quality, all-module lifecycle invalidation, or accessibility compliance. Existing CI discovers it without workflow edits.

## Qualification and release gates

### Functional checks on 20 December 2026

The [reviewed implementation](./tracks/functional_followup_20261218/verification.md#functional-closeout-on-20-december-2026)
adds the Motion numeric repairs, typed conversions and provider qualification.
A changed main needs new hosted results and a fresh signed inventory.
The following evidence applies only to the listed revisions. Publication
remains on hold.

### Received position on 19 December 2026

The [received revision](./verification.md#motion-ocel-json-fields-received-on-19-december-2026) supersedes earlier integration and hosted readiness notes below. The private `v0.1.0-beta.1` inventory was rebuilt and signed at `f76f42a`. The OCEL numeric check remains outside this selection. Publication, tags, drafts and Pages remain on hold.

- [x] Verify hosted builds across five targets, signed seven-file inventory and offline guest runtime at `82e9a69`.
- [x] Verify both source packages, all five hosted targets and the signed inventory at `d858f23`.
- [x] Receive the paired verifier, all five hosted targets and the signed seven-package inventory at `9b45531`.
- [x] Receive the passage comparison checks and verify the two sources and five portable packages at `284fbba`.
- [x] Verify the private seven-package selection and repeat both abstention comparisons at `8db8801`. Keep the threshold off.
- [x] Verify the private seven-package inventory at `42cc797` and repeat the two-actor label test and hosted checks.
- [x] Verify the seven signed packages at `156ef9c` and repeat the paired comparison and hosted qualification.
- [x] Verify all seven signed packages at `c55afeb`, repeat the object-history bridge checks and confirm hosted qualification.
- [x] Verify the seven signed packages at `2b1dc50`, including directed relationship roundtrips and hosted qualification.
- [x] Verify the seven signed packages at `231351b`, including Petri-net coverage and hosted qualification.
- [x] Verify the seven signed packages at `322665f`, including the Kairos FIFO handoff and hosted qualification.
- [x] Verify the seven signed packages at `f76f42a`, including the OCEL JSON field check and hosted qualification.
- [ ] Verify the new Windows package in the offline guest. Preserve the earlier result separately.
- [x] Resolve Scorecard #32. Preserve visible #1 and #13 under the owner's beta-only solo-maintainer decision.
- [ ] Continue [OpenSSF project 18261](https://www.bestpractices.dev/en/projects/18261) with verified criteria only. [Git transaction #24](https://github.com/edithatogo/repository-standards/issues/24) remains open. Keep that writer and its compensation disabled.
- [ ] Complete G2, G3, J08 and final owner privacy and redistribution decisions. Verify Intel macOS offline before advertising it. Keep signing recovery dependent on the approved login Keychain.
- [ ] Repeat source review, hosted checks, package verification and signing for a changed candidate. Obtain separate authority before any publication.

### Accessibility statement update, 15 December 2026

The [statement review](./archive/accessibility_statement_20261129/review.md)
records GitHub discoverability and the original verification exception.
The reporting changes reached main. Full assistive-technology checks remain outstanding. B03, B08
and J08 remain open for the product. Check complete workflows with keyboard
and assistive technology on supported environments. Record barriers,
alternatives, revisions and results before making a conformance claim.

### Distribution update, 15 December 2026

For B01, B07, B08, B11 and J07, the [distribution review](./archive/distribution_20261209/review.md)
and [build record](./verification.md#distribution-and-release-review--15-december-2026)
identify the tested packages. At `29fc1c1`, all five portable archives
reproduced. Linux and macOS ARM64 ran the synthetic core. The earlier
Windows guest and hosted results used different source and Python versions.

- [x] Verify the three hosted operating systems and Windows guest on the received revision above.
- [ ] Qualify the intended managed standard-user device separately. Record
  actual offline and local policy behaviour on each advertised target.
- [ ] Complete component and redistribution review, including the embedded
  Windows runtime, and the privacy and inherited security reviews. Confirm
  policy adoption, required checks, alert dispositions and independent
  review on the final revision.
- [ ] Complete J08, including genuine synthetic screenshots, rendered
  documentation, keyboard and assistive-technology checks. Confirm the
  final release inventory, version, notices and provenance, then obtain
  explicit permission for publication and any Pages activation.

### Earlier beta snapshot

- Current main has 14 protected check identities under ruleset 22326769. Preserve them and the stricter owner-required independent exact-head review, resolved threads and project-specific acceptance. Review current base and receiving main after each merge.
- At the observed main, [module acceptance](https://github.com/edithatogo/aegisworkbench/actions/runs/46352376775), [browser acceptance](https://github.com/edithatogo/aegisworkbench/actions/runs/46352376911), [native receiving](https://github.com/edithatogo/aegisworkbench/actions/runs/46352376818) and [Windows portable no-admin acceptance](https://github.com/edithatogo/aegisworkbench/actions/runs/46352376962) completed successfully. [Offline AI security](https://github.com/edithatogo/aegisworkbench/actions/runs/46352377282) was queued. These are scoped receipts for that head only.
- At this earlier snapshot, failures on #122 native acquisition, #123 module acceptance, #127 browser readiness and #130 parser qualification remain owned; #130 depends on a qualified shared provider. #131 requires telemetry/privacy, maintenance and independent review disposition. Do not merge solely because protected contexts pass.
- The individual code-scanning alert inventory is not accessible through the current connector. Obtain authoritative dispositions; do not dismiss alerts, infer absence from workflow results or weaken controls. Preserve root accessibility statement and privacy/rights review.
- Native three-platform final relocated acceptance, actual rendered homepage, accessibility checks, current release manifest and distribution contents require fresh receipts. No generated screenshot placeholder, fictional release version or guessed documentation URL.
- Final beta decision: every Must must be qualified at its stated scope and all distribution, security, privacy, rights, independent review and publication permissions satisfied. Record remaining Should/Could items and unavailable capabilities explicitly rather than silently enabling them. No release, archive, visibility, ruleset or Pages change through this task.

Receipts should record requirement/journey ID, source head, receiving head, platform/architecture, interpreter/runtime and asset identities, exact test command and run/job/artifact link, outcome, limitations, reviewer and rollback point. Store only synthetic or appropriately cleared evidence; never commit real account data, checkpoint links, credentials or model output containing private source material.

## This change's evidence

Base: `83e67f96c9c5c735455e21ba7a1645060f5411ec`. The ten observed open PR changed-path inventories do not include either new path. Local environment is CPython 3.13.5 and cannot resolve github.com; no full checkout or qualified CPython 3.15.2 execution is available locally. The new journey is authored against the actual committed CLI, tests and fixture contracts. Hosted execution, independent review and receiving-main qualification are pending; do not mark J01 passed based on source inspection. Roll back only this bounded PR if necessary.
