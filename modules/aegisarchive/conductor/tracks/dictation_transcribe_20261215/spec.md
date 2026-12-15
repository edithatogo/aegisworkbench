# Specification

## Requirements

R1. Use the selected upstream transcribe.cpp engine through an exact pinned local executable and GGUF model. Reuse Archive asset verification and portable assembly, with no runtime installation or automatic downloads.
R2. Transcribe dictated documentation or a selected existing recording only. Preserve raw ASR output, explicit formatting edits and source timestamps. No summaries, clinical inference, code extraction, note completion, translation, external tool commands or EHR writes.
R3. Provide a separately packaged non-agentic application whose file allowlist excludes generation, agent/MCP, Knowledge, Motion and Forge code. The full Workbench calls the same Archive implementation.
R4. Support attended microphone capture and file import, audio-linked review, manual editing and explicit export. Commands for punctuation/paragraphs are opt-in fixed string transforms, not semantic normalization. No passive capture or transcript logging/autosave.
R5. Preserve uncertainty: do not invent timing, speaker roles or calibrated confidence. Per-result provider errors are failures even if its exit code is zero. Review remains necessary.
R6. Keep models, audio, transcripts and temporary files outside Git. Use only public or synthetic fixtures for verification. Distinguish software qualification from actual managed-device and documentation accuracy acceptance.

## Acceptance criteria

AC1. Exact model/executable/manifest checks, strict structured provider output, bounded file/time limits, unsupported input refusal, no fallback/downloads, cleanup after success/failure.
AC2. Pin a reproducible upstream build and an openly licensed reference model with notices. Exercise a real Linux CPU transcription; make no quality claim from a smoke fixture.
AC3. Standalone UI and CLI use the same adapter; explicit recording/import/review/export; restrictive authenticated loopback and no interpretation routes. Fixed formatting preserves original text.
AC4. Portable profile reuses runtime pins, enforces an ASR-only allowlist, detects alterations, and relocates without Python/pip installation for its tested host.
AC5. Changed module and cross-module acceptance pass; independent review is resolved; exact evidence and remaining gates recorded. Publish a reviewable branch/PR under the user's proceed instruction, without a release claim.

## Gates

G1. The user explicitly selected transcribe.cpp and instructed: "Proceed with your recommendations." This authorizes implementation and a reviewable branch/PR for the previously proposed tracks, not release publication, patient-data handling or external clinical effects.
G2. Actual Windows/macOS managed-device/microphone acceptance, representative licensed documentation audio and specialist error adjudication remain device/data gates. No synthetic result satisfies them.
G3. A native binary or model is selected only with pinned provenance/rights; no environment policy bypass and no cloud fallback.
