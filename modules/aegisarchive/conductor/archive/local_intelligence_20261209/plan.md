# Implementation plan

## Status: COMPLETED (15 December 2026 — local review fixes and SciFact verification)

Owner: local-intelligence-20261209 worktree. Rollback point: `76c99e76a1b9101c293f12a4d4e61d790b35a9a4`. User directed this work and selected a suitable public benchmark; no publication or persistent model deployment is implied.

- [x] T1 Implement the bounded local intelligence composition. *(AC1, AC2, AC3, AC4)*
  - **Files**: `portable/gguf_embeddings.py`, `portable/intelligence.py`, `portable/test_gguf_reranker.py`, `portable/test_intelligence.py`, parent `workbench.py`, `extensions.py`, `tests/test_local_intelligence.py`, `scripts/benchmark_scifact.py`.
  - **Change**: Extend the existing local GGUF provider with bounded reranking and explicit CPU threads; retain the existing ranking formula while precomputing term frequencies. Compose reranking, extract citations, reviewed identity groups and budget planning through current source owners. Add a reproducible, source-pinned public benchmark runner.
  - **Verify**: Run focused local-intelligence and Archive model contracts, Python 3.15 compile checks and the 19 station-hardening tests. After the source commit, run cross-module synthetic acceptance and actual model evaluation.
  - **Done when**: Focused contracts pass and no private corpus, model weight or runtime data is added to Git.
  - **Do not**: Auto-download, deploy, merge identities, promote models or treat the benchmark as target-device qualification.

- [x] T2 Record the independent benchmark and remaining qualifications. *(AC5)*
  - **Files**: `portable/gguf_embeddings.py`, `portable/test_gguf_reranker.py`, parent `workbench.py`, `extensions.py`, `scripts/benchmark_scifact.py`, `tests/test_local_intelligence.py`, `tests/test_scifact_benchmark.py`, `docs/R7_SHARED.md`, `conductor/plan.md`, `conductor/verification.md` and the track's own evidence files.
  - **Change**: Repair the observed reranking request timeout using bounded batches, support explicitly selected Metal devices for embedding and reranking with distinct index fingerprints, persist per-case checkpoints, and record reproducible selection, model/runtime identities, held-out scores and limitations after evaluation.
  - **Verify**: Check report identities, denominators and per-case metrics against the saved external receipt; rerun only affected tests if source changes.
  - **Done when**: Results and incomplete platform or domain acceptance are honestly distinguished.
  - **Do not**: Claim general workplace representativeness or automatic model promotion from a sampled scientific benchmark.

Local evaluation is complete at `94755251d72730feff7fba7bf6c52dfb837e1ff9`. Its quality, source-domain, native package and target-device limits remain open in the parent plan; completion does not promote a model.

## Phase: Review Fixes

- [x] T3 Apply review suggestions. *(AC1, AC2, AC3, AC4, AC5)* — commit 5eb5caa
  - **Files**: `portable/intelligence.py`, `portable/test_intelligence.py`, parent `workbench.py`, `extensions.py`, `scripts/benchmark_scifact.py`, `tests/test_local_intelligence.py`, `tests/test_scifact_benchmark.py`, `.github/workflows/workbench-remaining-qualification.yml`, `docs/R7_SHARED.md`, `conductor/plan.md` and `conductor/verification.md`. Include this pack, its review, Archive's registry, backlog, index, lessons and review ledger.
  - **Change**: Bind the model providers and inventory to the approved manifest. Validate requests and reviewed endpoints before use. Separate source links from reviewed links, handle the full link limit and check the saved evaluation against the public labels. Roll back to `9b0534b` by reverting T3.
  - **Verify**: From the repository root with the local Python 3.15 interpreter in `Q` and Archive directory in `M`, run the focused checks below, the Archive baseline, then the root suite on committed source.

    ```sh
    "$Q" -B -m unittest discover -s tests -p 'test_local_intelligence.py' -v
    "$Q" -B -m unittest discover -s tests -p 'test_scifact_benchmark.py' -v
    (cd "$M" && "$Q" -B -m unittest portable.test_intelligence portable.test_gguf_reranker -v)
    (cd "$M" && "$Q" -B scripts/gate.py test)
    "$Q" -I -B workbench.py verify
    "$Q" -B -m unittest discover -s tests -v
    ```

  - **Done when**: Both reviewers' reproductions pass, the checkpoint and aggregate reconcile with the pinned scientific cohort, and local results and limits are recorded.
  - **Do not**: Deploy or promote a model, publish private data, weaken provider pins or transfer the earlier native measurements to changed source.
