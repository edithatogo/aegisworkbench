"""Attended dictation: selected audio, fixed local ASR, explicit review and export."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from .local_http import LocalHandler, new_server
from .local_assets import immutable_root
from .transcription import (MAX_AUDIO_BYTES, MAX_AUDIO_SECONDS, Transcriber,
                            TranscriptionError, apply_glossary, format_dictation,
                            parse_speaker_map, smooth_boundary_flips,
                            turns_to_markdown, turns_to_srt, wav_info)

APP_ROOT = Path(__file__).resolve().parents[3]
WEB_ROOT = Path(__file__).with_name("dictation_web")
MAX_TEXT_BYTES = 512 * 1024
SAFE_ERRORS = frozenset((
    "audio_requires_16khz_mono_pcm16_wav", "audio_duration_limit", "truncated_audio",
    "audio_size_limit", "audio_is_digital_silence", "audio_changed_during_read", "transcription_timed_out",
    "transcription_process_failed", "provider_reported_incomplete_transcript",
    "invalid_provider_json", "unexpected_provider_result", "invalid_provider_text",
    "invalid_provider_segments", "invalid_provider_segment", "invalid_provider_timestamps",
    "invalid_provider_speaker", "invalid_provider_encoding",
))


def error_code(error):
    return str(error) if isinstance(error, TranscriptionError) and str(error) in SAFE_ERRORS else "transcription_refused"


def private_temp_root(value=None):
    path = Path(value if value is not None else tempfile.gettempdir()).resolve(strict=True)
    if not path.is_dir() or path.is_relative_to(immutable_root(APP_ROOT)):
        raise ValueError("temporary_directory_must_be_outside_application")
    return path


def _options(threads, timeout):
    if type(threads) is not int or not 1 <= threads <= 16:
        raise ValueError("invalid_threads")
    if type(timeout) is not int or not 1 <= timeout <= 3600:
        raise ValueError("invalid_timeout")


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_json_key")
        result[key] = value
    return result


def make_server(transcriber, *, temp_root=None, threads=2, timeout=300, port=0):
    """Expose only fixed dictation routes. The caller selects the model at startup."""
    _options(threads, timeout)
    scratch = private_temp_root(temp_root)
    if hasattr(transcriber, "root") and scratch.is_relative_to(transcriber.root):
        raise ValueError("temporary_directory_must_be_outside_assets")

    class Handler(LocalHandler):
        content_security_policy = LocalHandler.content_security_policy + "; media-src blob:"
        permissions_policy = "microphone=(self), camera=(), geolocation=()"

        def do_GET(self):
            if not self.host_ok():
                return self.json_response(403, {"error": "invalid_host"})
            routes = {"/": ("index.html", "text/html; charset=utf-8"),
                      "/app.js": ("app.js", "text/javascript; charset=utf-8")}
            if self.path not in routes:
                return self.json_response(404, {"error": "not_found"})
            name, kind = routes[self.path]
            self.send_data(200, (WEB_ROOT / name).read_bytes(), kind)

        def do_OPTIONS(self):
            self.json_response(405, {"error": "method_refused"})

        def do_POST(self):
            if not self.authorized():
                return self.json_response(403, {"error": "scope_or_token_refused"})
            if self.path not in ("/status", "/transcribe", "/format"):
                return self.json_response(404, {"error": "not_found"})
            audio = self.path == "/transcribe"
            expected_type = "audio/wav" if audio else "application/json"
            if (self.headers.get_all("Content-Type") != [expected_type]
                    or self.headers.get_all("Transfer-Encoding")):
                return self.json_response(400, {"error": "invalid_request"})
            lengths = self.headers.get_all("Content-Length", [])
            if (len(lengths) != 1 or len(lengths[0]) > 10 or not lengths[0].isascii()
                    or not lengths[0].isdigit()):
                return self.json_response(411, {"error": "content_length_required"})
            length = int(lengths[0])
            if not 1 <= length <= (MAX_AUDIO_BYTES if audio else MAX_TEXT_BYTES):
                return self.json_response(413, {"error": "request_size"})
            try:
                body = self.rfile.read(length)
                if len(body) != length:
                    raise ValueError("incomplete_request")
                if audio:
                    with tempfile.TemporaryDirectory(prefix="aegis-dictation-", dir=scratch) as directory:
                        path = Path(directory) / "recording.wav"
                        with path.open("xb") as output:
                            output.write(body)
                        path.chmod(0o600)
                        wav_info(path)
                        result = transcriber.transcribe(path, language="en", timestamps="auto", threads=threads,
                                                       timeout=timeout, temp_root=scratch)
                    return self.json_response(200, result)
                value = json.loads(body, object_pairs_hook=_unique_object)
                if self.path == "/status" and value == {}:
                    return self.json_response(200, {"mode": "non_agentic_dictation", "agentic": False,
                        "max_audio_bytes": MAX_AUDIO_BYTES, "max_audio_seconds": MAX_AUDIO_SECONDS,
                        "language": "en", "review_required": True})
                if (self.path == "/format" and isinstance(value, dict) and set(value) == {"text"}
                        and isinstance(value["text"], str)):
                    return self.json_response(200, format_dictation(value["text"]))
                raise ValueError("invalid_request")
            except TranscriptionError as error:
                code = error_code(error)
                self.json_response(504 if code == "transcription_timed_out" else 422, {"error": code})
            except subprocess.TimeoutExpired:
                self.json_response(504, {"error": "transcription_timed_out"})
            except (ValueError, TypeError, KeyError, OSError, RuntimeError, subprocess.SubprocessError):
                self.json_response(422, {"error": "transcription_refused" if audio else "invalid_request"})

    return new_server(Handler, port)


def _output_path(value):
    path = Path(value).absolute()
    if (path.exists() or path.is_symlink() or path.resolve().is_relative_to(immutable_root(APP_ROOT))
            or any(part.is_symlink() for part in path.parents) or not path.parent.is_dir()):
        raise ValueError("choose_new_output_outside_application")
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--manifest", required=True, type=Path, help="Reviewed local speech asset manifest")
    parser.add_argument("--expect-manifest", required=True, help="SHA-256 of the reviewed manifest")
    parser.add_argument("--temp-root", type=Path, help="Existing private temporary directory outside the application")
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--timeout", type=int, default=300, help="Native transcription timeout in seconds")
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="Open the attended local dictation interface", allow_abbrev=False)
    serve.add_argument("--port", type=int, default=0)
    transcribe = commands.add_parser("transcribe", help="Transcribe a selected recording for review", allow_abbrev=False)
    transcribe.add_argument("audio", nargs="?", type=Path)
    transcribe.add_argument("--from-json", type=Path, help="Re-export an existing transcript JSON without re-running ASR")
    transcribe.add_argument("--output", required=True, type=Path)
    transcribe.add_argument("--format", choices=("json", "txt", "md", "srt"), default="json")
    transcribe.add_argument("--diarize", dest="diarize", action="store_true", default=None,
                            help="Run bundled speaker diarizer (default: on when bundled)")
    transcribe.add_argument("--no-diarize", dest="diarize", action="store_false",
                            help="Skip speaker diarization even when bundled")
    transcribe.add_argument("--speakers", help='Rename speakers, e.g. "SPEAKER_00=Speaker A,SPEAKER_01=Speaker B"')
    transcribe.add_argument("--glossary", type=Path, help="Optional 'wrong => right' glossary file")
    transcribe.add_argument("--format-commands", action="store_true", help="Apply only explicit spoken punctuation commands")
    args = parser.parse_args(argv)
    _options(args.threads, args.timeout)
    if args.command == "serve":
        scratch = private_temp_root(args.temp_root)
        adapter = Transcriber(args.manifest, expected_sha256=args.expect_manifest)
        with make_server(adapter, temp_root=scratch, threads=args.threads, timeout=args.timeout, port=args.port) as server:
            print("http://" + server.host + "/#" + server.token, flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
        return 0
    target = _output_path(args.output)
    if target.resolve().is_relative_to(args.manifest.resolve().parent):
        raise ValueError("output_must_be_outside_assets")
    speaker_map = parse_speaker_map(args.speakers)
    if args.from_json is not None:
        loaded = json.loads(args.from_json.read_text(encoding="utf-8"))
        result = loaded.get("transcription", loaded)
        browser_audio = loaded.get("browser_audio") if isinstance(loaded, dict) else None
        saved_doc = loaded.get("document") if isinstance(loaded, dict) else None
        if isinstance(saved_doc, dict) and isinstance(saved_doc.get("text"), str):
            base_text = saved_doc["text"]
            edits = saved_doc.get("formatting_edits", [])
        else:
            base_text = result.get("text", "")
            edits = []
        formatting = (format_dictation(base_text) if args.format_commands
                      else {"text": base_text, "edits": edits})
    else:
        browser_audio = None
        if args.audio is None:
            raise ValueError("audio_path_required")
        scratch = private_temp_root(args.temp_root)
        adapter = Transcriber(args.manifest, expected_sha256=args.expect_manifest)
        if target.resolve().is_relative_to(adapter.root):
            raise ValueError("output_must_be_outside_assets")
        try:
            result = adapter.transcribe(args.audio, language="en", timestamps="auto", threads=args.threads,
                                        timeout=args.timeout, temp_root=scratch, diarize=args.diarize)
        except TranscriptionError as error:
            print("Transcription failed: " + error_code(error), file=sys.stderr)
            return 2
        formatting = format_dictation(result["text"]) if args.format_commands else {"text": result["text"], "edits": []}
    raw_turns = result.get("turns")
    if raw_turns is not None:
        turns = [
            {**t, "speaker": speaker_map.get(t["speaker"], t["speaker"]),
             "text": apply_glossary(t["text"], args.glossary) if args.glossary else t["text"]}
            for t in raw_turns
        ]
        result = {**result, "turns": turns}
        exported_turns = (
            [{**t, "text": format_dictation(t["text"])["text"]} for t in turns]
            if args.format_commands else turns
        )
    else:
        turns = None
        exported_turns = None
    doc_text = apply_glossary(formatting["text"], args.glossary) if args.glossary else formatting["text"]
    document = {"schema_version": 1, "transcription": result,
                "document": {"text": doc_text, "reviewed": False, "formatting_edits": formatting["edits"]}}
    if browser_audio is not None:
        document["browser_audio"] = browser_audio
    if args.format == "json":
        content = json.dumps(document, ensure_ascii=False, allow_nan=False, indent=2)
    elif args.format == "md" and exported_turns is not None:
        content = turns_to_markdown(exported_turns)
    elif args.format == "srt":
        if exported_turns is not None:
            content = turns_to_srt(exported_turns)
        else:
            segments = result.get("segments") or []
            if not segments or any(seg.get("start") is None or seg.get("end") is None for seg in segments):
                raise ValueError("srt_requires_timestamps")
            seg_turns = [
                {"start": seg["start"], "end": seg["end"],
                 "speaker": speaker_map.get(seg.get("speaker") or "", seg.get("speaker") or "Speaker"),
                 "text": (format_dictation(apply_glossary(seg.get("text", ""), args.glossary) if args.glossary else seg.get("text", ""))["text"]
                          if args.format_commands
                          else (apply_glossary(seg.get("text", ""), args.glossary) if args.glossary else seg.get("text", "")))}
                for seg in segments
            ]
            content = turns_to_srt(seg_turns)
    else:
        content = doc_text
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    identity = os.fstat(descriptor)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as output:
            descriptor = None
            output.write(content + "\n")
    except BaseException:
        if descriptor is not None:
            os.close(descriptor)
        try:
            current = target.stat()
            if (current.st_dev, current.st_ino) == (identity.st_dev, identity.st_ino) and not target.is_symlink():
                target.unlink()
        except OSError:
            pass
        raise
    print(json.dumps({"output": str(target), "format": args.format, "review_required": True}))
    return 0
