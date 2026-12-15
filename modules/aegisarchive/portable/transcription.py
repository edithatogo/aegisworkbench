"""Fixed local transcription with transcribe.cpp; no interpretation or tools."""
import json
import math
from pathlib import Path
import re
import subprocess
import tempfile
import wave

from portable.local_assets import AssetBundle, _file, digest, immutable_root, run_tool

MAX_AUDIO_BYTES = 64 * 1024 * 1024
MAX_AUDIO_SECONDS = 1800
MAX_TEXT = 4 * 1024 * 1024
APPLICATION_ROOT = Path(__file__).resolve().parents[3]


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


class Transcriber(AssetBundle):
    """One explicit audio input, one fixed ASR call; no fallback or downloads."""
    def __init__(self, manifest, *, expected_sha256):
        if expected_sha256 is None:
            raise ValueError("expected_manifest_digest_required")
        super().__init__(manifest, expected_sha256=expected_sha256)
        if (self.config.get("profile") != "transcribe-only"
                or not isinstance(self.config["assets"], dict)
                or set(self.config["assets"]) != {"transcribe", "transcription_model"}
                or self.config.get("engine", {}).get("name") != "transcribe.cpp"):
            raise ValueError("transcribe_only_manifest_required")
        if self.root.is_relative_to(APPLICATION_ROOT):
            raise ValueError("assets_must_be_outside_application")
        self.verify_all()

    def transcribe(self, audio, *, language="en", timestamps="auto", threads=2,
                   timeout=300, temp_root=None):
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
                output = run_tool(executable, arguments, cwd=directory,
                                  timeout=timeout, max_output=8 * 1024 * 1024)
                result = parse_result(output, selected, info["duration_seconds"])
            except subprocess.TimeoutExpired:
                raise TranscriptionError("transcription_timed_out") from None
            except subprocess.CalledProcessError:
                raise TranscriptionError("transcription_process_failed") from None
            except UnicodeError:
                raise TranscriptionError("invalid_provider_encoding") from None
            self.verify_all()
        return {"schema_version": 1, "purpose": "documentation-transcription",
                "agentic": False, "engine": {
                    "name": "transcribe.cpp", "revision": self.config["engine"].get("revision"),
                    "manifest_sha256": self.manifest_sha256,
                    "model_sha256": self.config["assets"]["transcription_model"]["sha256"],
                    "executable_sha256": self.config["assets"]["transcribe"]["sha256"],
                    "model": self.config.get("model", {})},
                "source": info, "options": {"language": language, "timestamps": timestamps,
                                               "threads": threads}, **result}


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
