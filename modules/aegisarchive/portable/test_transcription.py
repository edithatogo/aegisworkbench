"""Synthetic provider boundary tests; no claim about recognition accuracy."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave

from portable.local_assets import digest, run_tool, verify_inventory
from portable.transcription import (
    Transcriber, TranscriptionError, apply_glossary, format_dictation,
    merge_turns, parse_result, parse_speaker_map, smooth_boundary_flips,
    turns_to_markdown, turns_to_srt,
)


class TranscriptionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.bundle = self.root / "bundle"
        self.bundle.mkdir()
        (self.bundle / "transcribe").write_bytes(b"synthetic executable")
        (self.bundle / "model.gguf").write_bytes(b"GGUFsynthetic model")
        self.manifest = self.bundle / "manifest.json"
        self.config = {"profile": "transcribe-only", "engine": {"name": "transcribe.cpp"},
                       "assets": {}, "files": {}}
        for role, name in (("transcribe", "transcribe"), ("transcription_model", "model.gguf")):
            self.config["assets"][role] = {"path": name, "sha256": digest(self.bundle / name)}
            self.config["files"][name] = {"sha256": digest(self.bundle / name),
                                           "bytes": (self.bundle / name).stat().st_size}
        self.save_manifest()
        self.audio = self.root / "selected.wav"
        with wave.open(str(self.audio), "wb") as output:
            output.setparams((1, 2, 16000, 16000, "NONE", "not compressed"))
            output.writeframes(b"\1\0" * 16000)

    def save_manifest(self):
        self.manifest.write_text(json.dumps(self.config))
        self.sha = digest(self.manifest)

    def provider(self, executable, arguments, **options):
        self.assertEqual(executable, self.bundle / "transcribe")
        self.assertEqual(arguments[arguments.index("--task") + 1], "transcribe")
        self.assertNotIn("--prompt", arguments)
        self.assertNotIn("--prefix", arguments)
        self.assertEqual(options["max_output"], 8 * 1024 * 1024)
        path = Path(arguments[arguments.index("--batch") + 1].read_text().strip())
        self.private_path = path
        self.assertNotEqual(path, self.audio)
        self.assertEqual(path.read_bytes(), self.audio.read_bytes())
        self.assertEqual(arguments[arguments.index("--threads") + 1], 2)
        return json.dumps({"type": "batch_header", "load_ms": 1}) + "\n" + json.dumps({
            "file": str(path), "text": "Keep the original words.",
            "segments": [{"t0_ms": 0, "t1_ms": 900, "text": "Keep the original words."}]})

    def test_fixed_call_preserves_provenance_and_removes_private_copy(self):
        before = self.audio.read_bytes()
        with patch("portable.transcription.run_tool", side_effect=self.provider) as run:
            result = Transcriber(self.manifest, expected_sha256=self.sha).transcribe(self.audio)
        self.assertEqual(run.call_count, 1)
        self.assertEqual(result["raw_text"], result["text"])
        self.assertEqual(result["source"]["sha256"], hashlib.sha256(before).hexdigest())
        self.assertEqual(result["source"]["duration_seconds"], 1)
        self.assertEqual(result["segments"][0]["end"], .9)
        self.assertIsNone(result["segments"][0]["speaker"])
        self.assertIsNone(result["confidence"])
        self.assertEqual(result["words"], [])
        self.assertTrue(result["review_required"])
        self.assertFalse(result["agentic"])
        self.assertFalse(self.private_path.exists())
        self.assertEqual(self.audio.read_bytes(), before)

    def test_error_field_is_failure_even_with_valid_json_and_zero_exit(self):
        def provider(*a, **k):
            rows = self.provider(*a, **k).splitlines()
            row = json.loads(rows[1]); row["error"] = "private partial text"
            return rows[0] + "\n" + json.dumps(row)
        with patch("portable.transcription.run_tool", side_effect=provider):
            with self.assertRaisesRegex(TranscriptionError, "provider_reported_incomplete") as error:
                Transcriber(self.manifest, expected_sha256=self.sha).transcribe(self.audio)
        self.assertNotIn("private", str(error.exception))
        self.assertFalse(self.private_path.exists())

    def test_timeout_is_content_free_and_cleanup_still_runs(self):
        def provider(*a, **k):
            self.provider(*a, **k)
            raise subprocess.TimeoutExpired("private input filename", 1, stderr="private text")
        with patch("portable.transcription.run_tool", side_effect=provider):
            with self.assertRaisesRegex(TranscriptionError, "transcription_timed_out") as error:
                Transcriber(self.manifest, expected_sha256=self.sha).transcribe(self.audio)
        self.assertNotIn("private", str(error.exception))
        self.assertFalse(self.private_path.exists())

    def test_digest_inventory_and_capability_boundary_before_execution(self):
        with self.assertRaises(ValueError):
            Transcriber(self.manifest, expected_sha256="0" * 64)
        adapter = Transcriber(self.manifest, expected_sha256=self.sha)
        (self.bundle / "model.gguf").write_bytes(b"altered")
        with patch("portable.transcription.run_tool") as run, self.assertRaises(ValueError):
            adapter.transcribe(self.audio)
        run.assert_not_called()
        self.config["assets"]["generator"] = self.config["assets"]["transcribe"]
        self.save_manifest()
        with self.assertRaisesRegex(ValueError, "transcribe_only_manifest_required"):
            Transcriber(self.manifest, expected_sha256=self.sha)

    def test_invalid_audio_and_options_never_reach_provider(self):
        adapter = Transcriber(self.manifest, expected_sha256=self.sha)
        for options in ({"language": "en --task instruct"}, {"threads": True},
                        {"timeout": float("nan")}, {"timestamps": "invented"}):
            with patch("portable.transcription.run_tool") as run, self.assertRaises(ValueError):
                adapter.transcribe(self.audio, **options)
            run.assert_not_called()
        self.audio.write_bytes(self.audio.read_bytes()[:-100])
        with patch("portable.transcription.run_tool") as run, self.assertRaisesRegex(ValueError, "truncated_audio"):
            adapter.transcribe(self.audio)
        run.assert_not_called()

    def test_exact_silence_is_refused_without_dropping_quiet_nonzero_audio(self):
        with wave.open(str(self.audio), "wb") as output:
            output.setparams((1, 2, 16000, 16000, "NONE", "not compressed"))
            output.writeframes(b"\0\0" * 16000)
        with patch("portable.transcription.run_tool") as run, self.assertRaisesRegex(ValueError, "audio_is_digital_silence"):
            Transcriber(self.manifest, expected_sha256=self.sha).transcribe(self.audio)
        run.assert_not_called()

    def test_inventory_refuses_extra_files_and_escaping_assets(self):
        (self.bundle / "unreviewed.bin").write_bytes(b"extra")
        with self.assertRaisesRegex(ValueError, "inventory_file_set_mismatch"):
            verify_inventory(self.bundle, self.config["files"], excluded=("manifest.json",))
        (self.bundle / "unreviewed.bin").unlink()
        self.config["assets"]["transcribe"]["path"] = "../selected.wav"
        self.save_manifest()
        with self.assertRaises(ValueError):
            Transcriber(self.manifest, expected_sha256=self.sha).transcribe(self.audio)

    def test_missing_timestamps_stay_missing_and_invalid_output_is_rejected(self):
        header = json.dumps({"type": "batch_header"}) + "\n"
        row = {"file": "fixture.wav", "text": "Unchanged.", "segments": []}
        result = parse_result(header + json.dumps(row), "fixture.wav", 1)
        self.assertEqual(result["segments"], [])
        for change in ({"file": "different.wav"}, {"text": None},
                       {"segments": [{"t0_ms": 9, "t1_ms": 2, "text": "x"}]},
                       {"segments": [{"t0_ms": True, "t1_ms": 2, "text": "x"}]},
                       {"segments": [{"t0_ms": 0, "t1_ms": 99999, "text": "x"}]}):
            with self.assertRaises(TranscriptionError):
                parse_result(header + json.dumps({**row, **change}), "fixture.wav", 1)
        with self.assertRaises(TranscriptionError):
            parse_result(header + json.dumps(row) + "\n{}", "fixture.wav", 1)

    def test_spoken_formatting_is_explicit_and_reconstructible(self):
        raw = "Keep fifteen point two unchanged full stop new paragraph No additions comma please"
        result = format_dictation(raw)
        self.assertEqual(result["text"], "Keep fifteen point two unchanged.\n\nNo additions, please")
        reconstructed = raw
        for edit in reversed(result["edits"]):
            self.assertEqual(raw[edit["start"]:edit["end"]], edit["spoken"])
            reconstructed = reconstructed[:edit["start"]] + edit["replacement"] + reconstructed[edit["end"]:]
        self.assertEqual(reconstructed, result["text"])
        self.assertEqual(format_dictation("Do not alter numbers 15.2 or words.")["edits"], [])

    def test_real_bounded_process_output_and_failure(self):
        self.assertEqual(run_tool(sys.executable, ["-I", "-c", "print('ok')"], max_output=32), "ok\n")
        with self.assertRaisesRegex(ValueError, "provider_output_limit"):
            run_tool(sys.executable, ["-I", "-c", "print('x'*100000)"], max_output=32)
        with self.assertRaises(subprocess.CalledProcessError) as error:
            run_tool(sys.executable, ["-I", "-c", "import sys;sys.stderr.write('private');sys.exit(1)"], max_output=32)
        self.assertIsNone(error.exception.stderr)

    def test_bounded_process_pins_cpu_and_drops_external_backend_environment(self):
        with patch.dict(os.environ, {"TRANSCRIBE_BACKENDS": "all", "GGML_BACKEND_PATH": "untrusted.dll",
                                     "PATH": "untrusted-directory"}):
            result = run_tool(sys.executable, ["-I", "-c", "import json,os;print(json.dumps({"
                "key:os.environ.get(key) for key in ('TRANSCRIBE_BACKENDS','GGML_BACKEND_PATH','PATH')}))"],
                max_output=256)
        self.assertEqual(json.loads(result), {"TRANSCRIBE_BACKENDS": "cpu", "GGML_BACKEND_PATH": None, "PATH": None})

    def test_bounded_text_newlines_preserve_json_string_content(self):
        raw = '\tExact caf\u00e9 words.\r\nSecond\rThird\nLiteral \\r\\n and "quotes".\t'
        rows = [json.dumps({"type": "batch_header"}), json.dumps({
            "file": "fixture.wav", "text": raw, "raw_text": raw,
            "segments": [{"t0_ms": 0, "t1_ms": 1000, "text": raw}]}, ensure_ascii=False)]
        for newline in ("\r\n", "\r", "\n"):
            with self.subTest(newline=repr(newline)):
                payload = (newline.join(rows) + newline).encode("utf-8")
                command = ["-I", "-c", "import sys;sys.stdout.buffer.write(bytes.fromhex("
                           + repr(payload.hex()) + "))"]
                output = run_tool(sys.executable, command, max_output=len(payload))
                self.assertEqual(output, "\n".join(rows) + "\n")
                self.assertEqual(output, run_tool(sys.executable, command))
                result = parse_result(output, "fixture.wav", 1)
                self.assertEqual(result["raw_text"], raw)
                self.assertEqual(result["provider_raw_text"], raw)
                self.assertEqual(result["segments"][0]["text"], raw)

    def test_diarization_smoothing_glossary_and_exports(self):
        flipped = smooth_boundary_flips([
            {"start": 0.0, "end": 1.0, "speaker": "A", "text": "And then"},
            {"start": 1.0, "end": 1.2, "speaker": "B", "text": "the"},
            {"start": 1.2, "end": 2.0, "speaker": "A", "text": "topic moved."},
        ])
        self.assertEqual(len(flipped), 1)
        self.assertEqual(flipped[0]["text"], "And then the topic moved.")
        kept = smooth_boundary_flips([
            {"start": 0.0, "end": 1.0, "speaker": "A", "text": "Is it ready?"},
            {"start": 1.0, "end": 1.2, "speaker": "B", "text": "Yeah."},
            {"start": 1.2, "end": 2.0, "speaker": "A", "text": "Okay."},
        ])
        self.assertEqual(len(kept), 3)
        self.assertEqual(parse_speaker_map("SPEAKER_00=Alice,SPEAKER_01=Bob"),
                         {"SPEAKER_00": "Alice", "SPEAKER_01": "Bob"})
        glossary = self.root / "glossary.txt"
        glossary.write_text("# comment\nacoustical => Acoustical\noutput dir => C:\\new\\reports\n", encoding="utf-8")
        self.assertEqual(apply_glossary("acoustical check", glossary), "Acoustical check")
        self.assertEqual(apply_glossary("see output dir", glossary), r"see C:\new\reports")
        self.assertIn("**A**: Is it ready?", turns_to_markdown(kept))
        self.assertIn("00:00:00,000 --> 00:00:01,000\nA: Is it ready?", turns_to_srt(kept))

    def test_merge_diar_turns_preserves_intervening_speakers(self):
        from portable.transcription import _merge_diar_turns, merge_turns
        merged = _merge_diar_turns([(0.0, 1.0, "A"), (1.0, 1.5, "B"), (1.5, 3.0, "A")])
        self.assertEqual(merged, [(0.0, 1.0, "A"), (1.0, 1.5, "B"), (1.5, 3.0, "A")])
        spaced = merge_turns([
            {"start": 0.0, "end": 1.0, "speaker": "A", "text": "First."},
            {"start": 60.0, "end": 61.0, "speaker": "A", "text": "Later."},
        ])
        self.assertEqual(len(spaced), 2)
        self.assertEqual((spaced[0]["end"], spaced[1]["start"]), (1.0, 60.0))

    def test_metal_runner_enforces_output_limit(self):
        from portable.transcription import _run_transcribe_tool
        script = self.root / "noisy.py"
        script.write_text("#!/usr/bin/env python3\nimport sys, time\nsys.stdout.write('x' * 2048)\nsys.stdout.flush()\ntime.sleep(5)\n")
        script.chmod(0o755)
        with self.assertRaisesRegex(ValueError, "provider_output_limit"):
            _run_transcribe_tool(sys.executable, [script], timeout=5, max_output=512, backends="metal")

    def test_missing_batch_turn_row_rejected(self):
        (self.bundle / "diar.gguf").write_bytes(b"GGUFsynthetic diarizer")
        self.config["assets"]["diarization_model"] = {
            "path": "diar.gguf", "sha256": digest(self.bundle / "diar.gguf"),
        }
        self.config["files"]["diar.gguf"] = {
            "sha256": digest(self.bundle / "diar.gguf"),
            "bytes": (self.bundle / "diar.gguf").stat().st_size,
        }
        self.save_manifest()

        def incomplete_provider(executable, arguments, **options):
            model_arg = Path(arguments[arguments.index("-m") + 1])
            if model_arg.name == "diar.gguf":
                return "  [   0.00 ->    0.50] S1\n  [   0.50 ->    1.00] S2\n"
            paths = [p.strip() for p in Path(arguments[arguments.index("--batch") + 1]).read_text().splitlines() if p.strip()]
            header = json.dumps({"type": "batch_header", "load_ms": 1}) + "\n"
            if len(paths) == 2:
                return header + json.dumps({"file": paths[0], "text": "Hello."})
            return header + json.dumps({"file": paths[0], "text": "Hello."})

        with patch("portable.transcription.run_tool", side_effect=incomplete_provider):
            with self.assertRaisesRegex(TranscriptionError, "provider_reported_incomplete_transcript"):
                Transcriber(self.manifest, expected_sha256=self.sha).transcribe(self.audio)

    def test_bundled_diarizer_runs_and_populates_turns(self):
        (self.bundle / "diar.gguf").write_bytes(b"GGUFsynthetic diarizer")
        self.config["assets"]["diarization_model"] = {
            "path": "diar.gguf", "sha256": digest(self.bundle / "diar.gguf"),
        }
        self.config["files"]["diar.gguf"] = {
            "sha256": digest(self.bundle / "diar.gguf"),
            "bytes": (self.bundle / "diar.gguf").stat().st_size,
        }
        self.save_manifest()

        def provider(executable, arguments, **options):
            model_arg = Path(arguments[arguments.index("-m") + 1])
            if model_arg.name == "diar.gguf":
                return (
                    "speaker segments: 2\n"
                    "  [   0.00 ->    0.50] S1\n"
                    "  [   0.50 ->    1.00] S2\n"
                )
            paths = [p.strip() for p in Path(arguments[arguments.index("--batch") + 1]).read_text().splitlines() if p.strip()]
            header = json.dumps({"type": "batch_header", "load_ms": 1}) + "\n"
            if len(paths) == 2:
                return header + "\n".join([
                    json.dumps({"file": paths[0], "text": "Hello."}),
                    json.dumps({"file": paths[1], "text": "Hi."}),
                ])
            return header + json.dumps({
                "file": paths[0], "text": "Hello. Hi.",
                "segments": [
                    {"t0_ms": 0, "t1_ms": 450, "text": "Hello."},
                    {"t0_ms": 550, "t1_ms": 950, "text": "Hi."},
                ],
            })

        with patch("portable.transcription.run_tool", side_effect=provider) as run:
            result = Transcriber(self.manifest, expected_sha256=self.sha).transcribe(self.audio)
        self.assertEqual(run.call_count, 3)
        self.assertTrue(result["options"]["diarize"])
        self.assertEqual(len(result["turns"]), 2)
        self.assertEqual(result["turns"][0]["speaker"], "SPEAKER_00")
        self.assertEqual(result["turns"][1]["speaker"], "SPEAKER_01")
        self.assertIn("diarization_model_sha256", result["engine"])


if __name__ == "__main__":
    unittest.main()
