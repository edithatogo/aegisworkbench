# Plan & Reconciliation: Unified Diarization & Personal NAS Offload

## Completed (PR #173 — `feat/parakeet-sortformer-diarization`)

- [x] Pinned `parakeet-tdt-0.6b-v3` (`Q8_0`), `parakeet-tdt-0.6b-v2` (`Q8_0`),
  and `diarizers.sortformer-v2.1` (`F16`) in `modules/aegisarchive/portable/transcribe-lock.json`
  with unique flat-cache notice filenames (`PARAKEET-*`, `PARAKEET-V2-*`, `SORTFORMER-*`).
- [x] Added optional `--diarizer` and `--metal` (`macos-arm64` only) to
  `modules/aegisarchive/portable/provision_transcribe.py`.
- [x] Allowed optional `diarization_model` asset role in `scripts/dictation_bundle.py`.
- [x] Added Sortformer parsing, turn slicing + single-batch Parakeet ASR,
  `smooth_boundary_flips`, `parse_speaker_map`, `apply_glossary`,
  `turns_to_markdown`, and `turns_to_srt` in `modules/aegisarchive/portable/transcription.py`.
- [x] Exposed `--diarize`/`--no-diarize`, `--speakers`, `--glossary`,
  `--from-json`, and `--format {json,txt,md,srt}` in `modules/aegisarchive/portable/dictation_server.py`.
- [x] Restored `modules/aegisarchive/portable/local_assets.py` verbatim to its
  pinned SHA-256; isolated `TRANSCRIBE_BACKENDS=metal` inside `portable/transcription.py`.
- [x] Removed unused token/word alignment helpers from `transcription.py`.
- [x] Updated `docs/DICTATION.md` and `docs/DICTATION_DISTRIBUTION.md`.
- [x] Verified `58/58` dictation/provisioner/bundle/UI tests pass on Python 3.15.3.
- [x] Verified real Apple M1 Max Metal bundle (`parakeet-tdt-0.6b-v2` + `sortformer-v2.1` F16)
  and full 81-min appointment run (single-pass Sortformer, zero `UNKNOWN` turns).
- [x] Deployed minimal read-only `aegisworkbench` Docker container on the headless
  Linux NAS (`python:3.15-slim` + `git`, non-root, loopback-only); `workbench.py verify` passed.

## Open / Optional Follow-ups

- [ ] Wait for remaining CI jobs and review/merge [PR #173](https://github.com/edithatogo/aegisworkbench/pull/173)
  (investigate unrelated `motion-bridge` failure if still failing).
- [ ] Optional: configure one Syncthing `inbox/`/`outbox/` share pointing at the
  NAS container for phone/laptop offload and test importing one collection into `Knowledge`.
- [ ] Optional future evaluations (separate tracks):
  - `Nemotron-3-Diarization` (up to 8 speakers) for MDT/case-conference audio.
  - `handy-computer/medasr-gguf` for clinical WER comparison.
  - `align` `process-bridge` adapter reusing existing NAS `llama-embed` / `llama-rerank`.
- [ ] `G2` managed-device, physical-microphone, and specialist adjudication gates
  remain open in [Dictation deployment acceptance](../dictation_deployment_acceptance_20261215/index.md).
