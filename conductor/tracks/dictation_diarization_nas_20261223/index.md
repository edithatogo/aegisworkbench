# Unified Diarization & Personal NAS Offload

Track ID: `dictation_diarization_nas_20261223`  
Status: In progress (`PR #173` open)

This track records the unified `transcribe.cpp` v0.6.0 diarization pipeline
(Parakeet TDT 0.6B v2/v3 + Streaming Sortformer v2.1 + optional Apple Silicon
Metal) and the minimal two-tier personal deployment model (M1 Max + headless
Docker container on an always-on Linux NAS).

## Documents

- [Specification and design](./spec.md) — requirements, architecture, dependency
  reuse ledger, capability boundary, and cross-repo alignment (`align`, `searchright`).
- [Plan and reconciliation](./plan.md) — completed engineering work (`PR #173`),
  verification evidence, and remaining open items.
- [Metadata](./metadata.json) — machine-readable track state.

## Boundary

This track does **not** close `G2` in
[Dictation deployment acceptance](../dictation_deployment_acceptance_20261215/index.md).
LLM summarisation and regex redaction remain strictly outside `Aegis Dictate`.
