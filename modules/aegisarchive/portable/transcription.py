"""Fixed local transcription with transcribe.cpp; no interpretation or tools."""
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import wave

from portable.local_assets import AssetBundle, _file, digest, immutable_root, run_tool

MAX_AUDIO_BYTES = 64 * 1024 * 1024
MAX_AUDIO_SECONDS = 1800
MAX_TEXT = 4 * 1024 * 1024
APPLICATION_ROOT = Path(__file__).resolve().parents[3]
BACKCHANNELS = frozenset({
    "yes", "yeah", "yep", "no", "nope", "ok", "okay", "sure", "right",
    "mm", "hmm", "uh-huh", "oh", "thanks",
})


class TranscriptionError(ValueError):
    """Content-free failure suitable for the review UI; no partial success."""


def wav_info(path):
    """Validate the exact PCM format accepted by the pinned provider."""
    try:
        with wave.open(str(path), "rb") as audio:
            if (audio.getnchannels(), audio.getsampwidth(), audio.getframerate(),
                    audio.getcomptype()) != (1, 2, 16000, "NONE"):
                raise TranscriptionError("audio_requires_16khz_mono_pcm16_wav")
            frames = audio.getnframes()
            if not 1 <= frames <= MAX_AUDIO_SECONDS * 16000:
                raise TranscriptionError("audio_duration_limit")
            remaining = frames * 2
            nonzero = False
            while remaining:
                block = audio.readframes(min(65536, remaining // 2))
                if not block or len(block) > remaining:
                    raise TranscriptionError("truncated_audio")
                nonzero = nonzero or any(block)
                remaining -= len(block)
            # This proves only digital silence; no threshold discards quiet speech.
            if not nonzero:
                raise TranscriptionError("audio_is_digital_silence")
            return {"duration_seconds": frames / 16000, "sample_rate": 16000,
                    "channels": 1, "sample_width": 2}
    except (wave.Error, EOFError):
        raise TranscriptionError("audio_requires_16khz_mono_pcm16_wav") from None


def _text(value):
    if not isinstance(value, str) or len(value.encode("utf-8")) > MAX_TEXT or "\x00" in value:
        raise TranscriptionError("invalid_provider_text")
    return value


def parse_result(output, audio_path, duration):
    """The CLI's batch JSONL is the structured interface, even for one file."""
    try:
        rows = [json.loads(line, parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
                for line in output.splitlines() if line.strip()]
    except (ValueError, TypeError):
        raise TranscriptionError("invalid_provider_json") from None
    if (len(rows) != 2 or not all(isinstance(row, dict) for row in rows)
            or rows[0].get("type") != "batch_header"
            or rows[1].get("file") != str(audio_path)):
        raise TranscriptionError("unexpected_provider_result")
    row = rows[1]
    # Upstream may return exit 0 while an individual result reports truncation.
    if row.get("error") not in (None, ""):
        raise TranscriptionError("provider_reported_incomplete_transcript")
    text = _text(row.get("text"))
    segments = row.get("segments", [])
    if not isinstance(segments, list) or len(segments) > 100000:
        raise TranscriptionError("invalid_provider_segments")
    result, previous = [], -1
    warnings = ["confidence_not_available_from_provider_cli"]
    for segment in segments:
        if not isinstance(segment, dict):
            raise TranscriptionError("invalid_provider_segment")
        start, end = segment.get("t0_ms"), segment.get("t1_ms")
        if start is None and end is None or start == end == -1:
            start = end = None
        elif (type(start) is not int or type(end) is not int
                or not 0 <= start <= end <= math.ceil(duration * 1000) + 500
                or start < previous):
            raise TranscriptionError("invalid_provider_timestamps")
        else:
            previous = start
            start, end = start / 1000, end / 1000
            if end > duration:
                warnings.append("provider_timestamp_extends_beyond_audio")
        speaker = segment.get("speaker_id")
        if speaker == -1:
            speaker = None
        if speaker is not None and (type(speaker) not in (str, int)
                                    or len(str(speaker)) > 128):
            raise TranscriptionError("invalid_provider_speaker")
        result.append({"start": start, "end": end, "text": _text(segment.get("text")),
                       "speaker": str(speaker) if speaker is not None else None})
    if not result or any(segment["start"] is None for segment in result):
        warnings.append("timestamps_not_available_for_all_text")
    if not text.strip():
        warnings.append("no_text_recognised")
    value = {"raw_text": text, "text": text, "segments": result, "words": [],
             "confidence": None, "review_required": True,
             "warnings": list(dict.fromkeys(warnings))}
    if "raw_text" in row:
        value["provider_raw_text"] = _text(row["raw_text"])
    return value


def _run_transcribe_tool(executable, arguments, *, cwd=None, timeout=300, max_output=8 * 1024 * 1024, backends="cpu"):
    """Use untouched local_assets.run_tool for CPU; isolate TRANSCRIBE_BACKENDS=metal in this module."""
    if backends == "cpu":
        return run_tool(executable, arguments, cwd=cwd, timeout=timeout, max_output=max_output)
    if backends != "metal":
        raise ValueError("unsupported_backend_mask")
    exe = _file(executable)
    command = [str(exe), *map(str, arguments)]
    env = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR", "LANG", "LC_ALL") if key in os.environ}
    env["TRANSCRIBE_BACKENDS"] = "metal"
    if cwd is not None:
        env.update({key: str(cwd) for key in ("TMP", "TEMP", "TMPDIR")})
    with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, cwd=cwd, env=env) as process:
        chunks, failures = [], []

        def read_output():
            count = 0
            try:
                while block := process.stdout.read1(min(65536, max_output + 1)):
                    count += len(block)
                    if count > max_output:
                        failures.append("provider_output_limit")
                        process.kill()
                        break
                    chunks.append(block)
            except OSError:
                failures.append("provider_output_read_failed")

        reader = threading.Thread(target=read_output, daemon=True)
        reader.start()
        try:
            process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
            raise
        finally:
            reader.join(timeout=5)
        if reader.is_alive():
            raise ValueError("provider_output_did_not_close")
        if failures:
            raise ValueError(failures[0])
        if process.returncode:
            raise subprocess.CalledProcessError(process.returncode, command)
        return b"".join(chunks).decode("utf-8", errors="strict").replace("\r\n", "\n").replace("\r", "\n")


def _parse_diarization(output):
    """Parse transcribe-cli Sortformer output lines: '  [  10.56 ->   15.04] S1'."""
    pattern = re.compile(r"^\s*\[\s*(\d+(?:\.\d+)?)\s*->\s*(\d+(?:\.\d+)?)\s*\]\s*S(\d+)\s*$")
    segments = []
    for line in output.splitlines():
        match = pattern.match(line)
        if not match:
            continue
        start, end, spk_num = float(match.group(1)), float(match.group(2)), int(match.group(3))
        if end >= start and spk_num >= 1:
            segments.append((start, end, f"SPEAKER_{spk_num - 1:02d}"))
    return segments


def _merge_diar_turns(diar_segments, max_gap=0.8, min_duration=0.25):
    """Merge only chronologically adjacent same-speaker spans within max_gap."""
    ordered = sorted(diar_segments, key=lambda item: (item[0], item[1], item[2]))
    if not ordered:
        return []
    merged = []
    cur_s, cur_e, cur_spk = ordered[0]
    for s, e, spk in ordered[1:]:
        if spk == cur_spk and s - cur_e <= max_gap:
            cur_e = max(cur_e, e)
        else:
            if cur_e - cur_s >= min_duration:
                merged.append((cur_s, cur_e, cur_spk))
            cur_s, cur_e, cur_spk = s, e, spk
    if cur_e - cur_s >= min_duration:
        merged.append((cur_s, cur_e, cur_spk))
    return merged


def _slice_turn_wavs(wav_path, turn_spans, out_dir, pad=0.1):
    """Write per-turn 16 kHz mono PCM16 WAV slices using stdlib wave."""
    with wave.open(str(wav_path), "rb") as audio:
        sr = audio.getframerate()
        nframes = audio.getnframes()
        raw = audio.readframes(nframes)
    turn_files = []
    for idx, (s, e, spk) in enumerate(turn_spans):
        i0 = max(0, int((s - pad) * sr))
        i1 = min(nframes, int((e + pad) * sr))
        if i1 <= i0:
            continue
        out_w = out_dir / f"turn_{idx:04d}.wav"
        with wave.open(str(out_w), "wb") as out:
            out.setparams((1, 2, sr, 0, "NONE", "not compressed"))
            out.writeframes(raw[i0 * 2 : i1 * 2])
        out_w.chmod(0o600)
        turn_files.append((out_w, s, e, spk))
    return turn_files


def _parse_batch_rows(output):
    try:
        rows = [json.loads(line, parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
                for line in output.splitlines() if line.strip()]
    except (ValueError, TypeError):
        raise TranscriptionError("invalid_provider_json") from None
    if not rows or rows[0].get("type") != "batch_header":
        raise TranscriptionError("unexpected_provider_result")
    by_file = {}
    for row in rows[1:]:
        if not isinstance(row, dict) or row.get("error") not in (None, ""):
            raise TranscriptionError("provider_reported_incomplete_transcript")
        key = row.get("file")
        if key in by_file:
            raise TranscriptionError("provider_reported_incomplete_transcript")
        by_file[key] = _text(row.get("text", "")).strip()
    return by_file


class Transcriber(AssetBundle):
    """One explicit audio input, one fixed ASR call; no fallback or downloads."""
    def __init__(self, manifest, *, expected_sha256):
        if expected_sha256 is None:
            raise ValueError("expected_manifest_digest_required")
        super().__init__(manifest, expected_sha256=expected_sha256)
        if (self.config.get("profile") != "transcribe-only"
                or not isinstance(self.config["assets"], dict)
                or set(self.config["assets"]) not in (
                    {"transcribe", "transcription_model"},
                    {"transcribe", "transcription_model", "diarization_model"},
                )
                or self.config.get("engine", {}).get("name") != "transcribe.cpp"):
            raise ValueError("transcribe_only_manifest_required")
        if self.root.is_relative_to(APPLICATION_ROOT):
            raise ValueError("assets_must_be_outside_application")
        self.verify_all()

    def transcribe(self, audio, *, language="en", timestamps="auto", threads=2,
                   timeout=300, temp_root=None, diarize=None):
        if (not isinstance(language, str)
                or not re.fullmatch(r"[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})?", language)):
            raise ValueError("invalid_transcription_language")
        if timestamps not in ("auto", "none", "segment", "word", "token"):
            raise ValueError("invalid_timestamp_request")
        if type(threads) is not int or not 1 <= threads <= 16:
            raise ValueError("threads_must_be_1_to_16")
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or not 1 <= timeout <= 3600:
            raise ValueError("timeout_must_be_1_to_3600_seconds")
        source = _file(audio)
        before = source.stat()
        if not 44 <= before.st_size <= MAX_AUDIO_BYTES:
            raise TranscriptionError("audio_size_limit")
        if temp_root is not None:
            temp_root = Path(temp_root).resolve(strict=True)
            if not temp_root.is_dir():
                raise ValueError("temporary_root_must_be_directory")
        scratch = Path(temp_root or tempfile.gettempdir()).resolve()
        if scratch.is_relative_to(immutable_root(APPLICATION_ROOT)) or scratch.is_relative_to(self.root):
            raise ValueError("temporary_audio_must_be_outside_application")
        self.verify_all()
        executable = self.asset("transcribe")
        model = self.asset("transcription_model")
        with model.open("rb") as stream:
            if stream.read(4) != b"GGUF":
                raise ValueError("gguf_transcription_model_required")
        has_diarizer = "diarization_model" in self.config["assets"]
        run_diarize = has_diarizer if diarize is None else bool(diarize)
        if run_diarize and not has_diarizer:
            raise ValueError("diarization_model_not_bundled")
        diar_model = self.asset("diarization_model") if run_diarize else None
        if diar_model is not None:
            with diar_model.open("rb") as stream:
                if stream.read(4) != b"GGUF":
                    raise ValueError("gguf_diarization_model_required")
        backend_mask = "metal" if self.config.get("provenance", {}).get("metal") is True else "cpu"
        with tempfile.TemporaryDirectory(prefix="aegis-dictation-", dir=temp_root) as directory:
            directory = Path(directory).resolve()
            if any(character in str(directory) for character in "\r\n"):
                raise ValueError("temporary_path_contains_line_break")
            # Fixed private name avoids newline/option interpretation by batch-list parsing.
            selected = directory / "recording.wav"
            with source.open("rb") as incoming, selected.open("xb") as outgoing:
                copied = 0
                while block := incoming.read(1024 * 1024):
                    copied += len(block)
                    if copied > MAX_AUDIO_BYTES:
                        raise TranscriptionError("audio_size_limit")
                    outgoing.write(block)
            selected.chmod(0o600)
            after = source.stat()
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise TranscriptionError("audio_changed_during_read")
            if selected.stat().st_size != before.st_size:
                raise TranscriptionError("audio_changed_during_read")
            info = wav_info(selected)
            info.update(sha256=digest(selected), bytes=selected.stat().st_size)
            batch = directory / "inputs.txt"
            batch.write_text(str(selected) + "\n", encoding="utf-8")
            arguments = ["-m", model, "--batch", batch, "--batch-jsonl", "--quiet",
                         "--task", "transcribe", "-l", language,
                         "--timestamps", timestamps, "--threads", threads]
            try:
                output = _run_transcribe_tool(executable, arguments, cwd=directory,
                                              timeout=timeout, max_output=8 * 1024 * 1024, backends=backend_mask)
                result = parse_result(output, selected, info["duration_seconds"])
                if diar_model is not None:
                    diar_args = ["-m", diar_model, selected, "--quiet", "--threads", threads]
                    diar_out = _run_transcribe_tool(executable, diar_args, cwd=directory,
                                                    timeout=timeout, max_output=8 * 1024 * 1024, backends=backend_mask)
                    diar_segments = _parse_diarization(diar_out)
                    result["diarization_segments"] = [
                        {"start": ds, "end": de, "speaker": spk}
                        for ds, de, spk in diar_segments
                    ]
                    turn_spans = _merge_diar_turns(diar_segments)
                    if turn_spans:
                        turn_files = _slice_turn_wavs(selected, turn_spans, directory)
                        turn_batch = directory / "turn_inputs.txt"
                        turn_batch.write_text("\n".join(str(tf[0]) for tf in turn_files) + "\n", encoding="utf-8")
                        turn_args = ["-m", model, "--batch", turn_batch, "--batch-jsonl", "--quiet",
                                     "--task", "transcribe", "-l", language, "--timestamps", "none",
                                     "--threads", threads]
                        turn_out = _run_transcribe_tool(executable, turn_args, cwd=directory,
                                                        timeout=timeout, max_output=8 * 1024 * 1024, backends=backend_mask)
                        by_file = _parse_batch_rows(turn_out)
                        expected_files = {str(tf) for tf, _, _, _ in turn_files}
                        if set(by_file) != expected_files:
                            raise TranscriptionError("provider_reported_incomplete_transcript")
                        raw_turns = [
                            {"start": s, "end": e, "speaker": spk, "text": by_file[str(tf)]}
                            for tf, s, e, spk in turn_files
                            if by_file[str(tf)]
                        ]
                        result["turns"] = smooth_boundary_flips(merge_turns(raw_turns))
                    else:
                        if result.get("text", "").strip():
                            result.setdefault("warnings", []).append("diarization_returned_no_turns")
                        else:
                            result["turns"] = []
            except subprocess.TimeoutExpired:
                raise TranscriptionError("transcription_timed_out") from None
            except subprocess.CalledProcessError:
                raise TranscriptionError("transcription_process_failed") from None
            except UnicodeError:
                raise TranscriptionError("invalid_provider_encoding") from None
            self.verify_all()
        engine_info = {
            "name": "transcribe.cpp", "revision": self.config["engine"].get("revision"),
            "manifest_sha256": self.manifest_sha256,
            "model_sha256": self.config["assets"]["transcription_model"]["sha256"],
            "executable_sha256": self.config["assets"]["transcribe"]["sha256"],
            "model": self.config.get("model", {}),
        }
        if diar_model is not None:
            engine_info["diarization_model_sha256"] = self.config["assets"]["diarization_model"]["sha256"]
        options = {"language": language, "timestamps": timestamps, "threads": threads}
        if run_diarize:
            options["diarize"] = True
        return {"schema_version": 1, "purpose": "documentation-transcription",
                "agentic": False, "engine": engine_info,
                "source": info, "options": options, **result}


_COMMANDS = {
    "new paragraph": "\n\n", "new line": "\n", "full stop": ".", "comma": ",",
    "question mark": "?", "exclamation mark": "!", "colon": ":", "semicolon": ";",
}
_COMMAND = re.compile(r"(?<!\w)(" + "|".join(map(re.escape, _COMMANDS)) + r")(?!\w)", re.I)


def format_dictation(text):
    """Explicit opt-in spoken punctuation only; offsets always refer to raw text.

    Ordinary phrases may also match, so callers show the preview and preserve raw
    text. Numbers, units, spellings, negations and note content are never inferred.
    """
    text = _text(text)
    parts, edits, position = [], [], 0
    for match in _COMMAND.finditer(text):
        replacement = _COMMANDS[match.group().lower()]
        start, end = match.start(), match.end()
        while start > position and text[start - 1] in " \t":
            start -= 1
        if replacement.startswith("\n"):
            while end < len(text) and text[end] in " \t":
                end += 1
        parts.extend((text[position:start], replacement))
        edits.append({"start": start, "end": end, "spoken": text[start:end],
                      "command": match.group(), "replacement": replacement})
        position = end
    parts.append(text[position:])
    return {"text": "".join(parts), "edits": edits}


def merge_turns(items, max_gap=0.8):
    turns = []
    for item in items:
        text = item["text"].strip()
        if not text:
            continue
        prev = turns[-1] if turns else None
        same_speaker = prev is not None and prev["speaker"] == item["speaker"]
        prev_end = prev.get("end") if prev is not None else None
        cur_start = item.get("start")
        within_gap = (prev_end is None or cur_start is None or cur_start - prev_end <= max_gap)
        if same_speaker and within_gap:
            if item.get("end") is not None:
                prev["end"] = max(prev["end"] or 0.0, item["end"])
            prev["text"] += " " + text
        else:
            turns.append({"start": cur_start, "end": item.get("end"),
                          "speaker": item["speaker"], "text": text})
    return turns


def smooth_boundary_flips(turns):
    """Absorb isolated 1-word non-backchannel flips between identical speakers."""
    if len(turns) < 3:
        return turns
    smoothed = []
    for i, turn in enumerate(turns):
        words = turn["text"].split()
        bare = re.sub(r"[^\w\-]", "", words[0].lower()) if len(words) == 1 else ""
        if (0 < i < len(turns) - 1 and len(words) == 1 and bare not in BACKCHANNELS
                and turns[i - 1]["speaker"] == turns[i + 1]["speaker"]):
            smoothed.append({**turn, "speaker": turns[i - 1]["speaker"]})
        else:
            smoothed.append(turn)
    return merge_turns(smoothed)


def parse_speaker_map(spec):
    mapping = {}
    if not spec:
        return mapping
    for pair in spec.split(","):
        pair = pair.strip()
        if not pair:
            continue
        if "=" not in pair:
            raise ValueError("invalid_speaker_map")
        k, v = pair.split("=", 1)
        mapping[k.strip()] = v.strip()
    return mapping


def apply_glossary(text, glossary_path):
    """Explicit opt-in 'wrong => right' word-boundary replacements; raw text stays separate."""
    if not glossary_path:
        return text
    path = Path(glossary_path)
    if not path.is_file():
        raise ValueError("glossary_not_found")
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=>" not in line:
            continue
        wrong, right = (p.strip() for p in line.split("=>", 1))
        if wrong:
            text = re.sub(rf"\b{re.escape(wrong)}\b", lambda _, repl=right: repl, text, flags=re.IGNORECASE)
    return text


def fmt_ts(seconds):
    total = max(0, int(seconds or 0))
    return f"{total // 3600:02d}:{(total % 3600) // 60:02d}:{total % 60:02d}"


def fmt_srt_ts(seconds):
    ms = max(0, int(round((seconds or 0) * 1000)))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def turns_to_markdown(turns):
    return "\n\n".join(f"[{fmt_ts(t.get('start'))}] **{t['speaker']}**: {t['text']}" for t in turns)


def turns_to_srt(turns):
    blocks = [f"{i}\n{fmt_srt_ts(t.get('start'))} --> {fmt_srt_ts(t.get('end'))}\n{t['speaker']}: {t['text']}"
              for i, t in enumerate(turns, 1)]
    return "\n\n".join(blocks)
