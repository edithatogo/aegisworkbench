# Implementation plan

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
