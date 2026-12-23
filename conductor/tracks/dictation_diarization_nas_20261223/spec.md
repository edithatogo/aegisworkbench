# Specification: Unified Diarization & Personal NAS Offload

## Goals & Requirements

1. **Single pipeline across local Mac and `aegisworkbench`:** Eliminate dual
   runtimes (`mlx-audio` vs `transcribe.cpp`) by reusing the already-pinned
   `handy-computer/transcribe.cpp` v0.6.0 binary for both ASR and diarization.
2. **Multi-speaker diarization (up to 4 speakers):** Pair pinned Parakeet TDT
   GGUF models with `diar_streaming_sortformer_4spk-v2.1-F16.gguf` (14.23% DER),
   using single-pass chronological turn merging (`<= 0.8s` gap, `>= 0.25s`
   minimum duration), stdlib `wave` slicing (`0.1s` pad), and single-batch ASR.
3. **Preserve `Aegis Dictate` boundaries:**
   - No LLMs, SOAP-note generation, diagnosis, translation, or autonomous tools
     inside `Aegis Dictate`.
   - `portable/local_assets.py` remains byte-identical to its pinned SHA-256
     (`534c10a2a0e2d12270afb82450abdfb1ea6fd551a2690c5f1eddcfe81141f72a`).
   - Existing `dictate.py` `O_EXCL` no-overwrite output rule, 30-min/64-MiB
     bounds, and `review_required: true` provenance are unchanged.
4. **Deterministic post-processing & exports:** Pure-Python
   `smooth_boundary_flips` (preserves 1-word backchannels), `--speakers` rename
   map, opt-in `--glossary` (`wrong => right`), `--from-json` fast re-export,
   and `--format {json,txt,md,srt}`.
5. **Minimal hardware-matched deployment:**
   - **Apple Silicon workstation:** optional `--metal` build (`macos-arm64` only).
   - **Always-on Linux NAS (`x86_64`, CPU-only):** single read-only Docker
     container (`python:3.15-slim` + `git`, non-root `1000:1000`, `cap_drop: [ALL]`,
     loopback-only `127.0.0.1:8444`, data volume on pool storage outside root).
   - **Private remote access:** SSH tunnel or tailnet-only `tailscale serve`
     (never Tailscale Funnel or public port exposure).

## Dependency Reuse Ledger

| Component | Decision | Rationale |
| --- | --- | --- |
| `handy-computer/transcribe.cpp` v0.6.0 | **Reuse (already pinned)** | Single binary covers Parakeet v2/v3, Sortformer v2.1, Metal (macOS), and CPU (Windows/Linux). Zero new Python ML deps. |
| `parakeet-tdt-0.6b-v2-Q8_0.gguf` | **Add (English default)** | Eliminates multilingual mis-detections on English-only clinical audio. |
| `parakeet-tdt-0.6b-v3-Q8_0.gguf` | **Add (multilingual option)** | Covers 25 European languages when needed. |
| `diar_streaming_sortformer_4spk-v2.1-F16.gguf` | **Add (optional role)** | End-to-end 4-speaker diarization; F16 outperforms F32 on AMI IHM (14.23% DER). |
| `mlx-audio` / `whisperx` / `pyannote.audio` / `sherpa-onnx` | **Rejected / retired** | Platform-locked, heavy PyTorch/gated deps, or duplicate native runtime. |
| Existing NAS services (`llama-server`, `llama-embed`, `llama-rerank`, `paperless-ngx`, `syncthing`, `tailscale`) | **Reuse as external peers** | Avoids duplicate containers; keeps `Aegis Dictate` isolated from LLM services. |

## Architecture

- **Thin local Mac wrapper:** Handles `.zip` extraction (zip-slip safe),
  `ffmpeg` 16 kHz mono PCM16 WAV conversion, optional >25 min single-pass
  Sortformer (prevents speaker-ID permutation across chunk boundaries), optional
  local-only regex PHI masking, and optional local-only `mlx-lm` draft summary.
- **Shared `aegisworkbench` core:** `dictate.py` + `portable/transcription.py`
  enforce manifest SHA-256 verification, bounded subprocess execution, and
  canonical JSON/MD/SRT/TXT output.
- **Cross-repo spine (`aegisworkbench` ↔ `searchright` ↔ `align`):**
  - `Archive` preserves raw WARC/WACZ snapshots and provider responses.
  - `searchright` maintains canonical CSL-JSON corpora and sidecars.
  - `Knowledge` + existing NAS `llama-embed` / `llama-rerank` / `paperless-ngx`
    act strictly as **proposal/extraction layers**.
  - `align` consumes UTF-8 spans and candidate proposals via its bounded
    `process-bridge`, keeping human review and edition lineage separate.
  - `Motion` measures actual task cycle times (XES/OCEL); `Forge` executes
    reviewed automation plans with receipts.
