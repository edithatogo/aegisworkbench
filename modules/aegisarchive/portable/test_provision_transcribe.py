"""Pinned input, extraction and complete standalone speech inventory checks."""
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from portable import provision_transcribe as provider
from portable.transcription import Transcriber


class TranscribeProvisionTests(unittest.TestCase):
    def test_preparer_help_runs_with_isolated_source_imports(self):
        result = subprocess.run([sys.executable, "-I", "-B", str(Path(provider.__file__)), "--help"],
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("whisper-turbo-q8", result.stdout)

    def test_unknown_model_is_refused_before_any_preparation(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "bundle"
            with patch.object(provider, "materialize") as fetch, self.assertRaisesRegex(ValueError, "Unknown pinned"):
                provider.provision(destination, model_id="arbitrary-download-url")
            self.assertFalse(destination.exists())
            fetch.assert_not_called()

    def test_changed_cache_is_rejected_without_network_replacement(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cache, work = root / "cache", root / "work"
            cache.mkdir()
            work.mkdir()
            original = cache / "model.gguf"
            original.write_bytes(b"pinned model")
            pin = {"filename": original.name, "sha256": provider.digest(original),
                   "bytes": original.stat().st_size, "url": "https://example.invalid/model"}
            original.write_bytes(b"altered data")
            with patch.object(provider, "download") as download, self.assertRaisesRegex(ValueError, "differs"):
                provider.materialize(pin, work, cache)
            download.assert_not_called()

    def test_source_extraction_refuses_links_traversal_and_duplicates(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, kind in (("../escape", tarfile.REGTYPE), ("source/link", tarfile.SYMTYPE),
                               ("source/duplicate", tarfile.REGTYPE)):
                with self.subTest(name=name):
                    archive = root / "source.tar.gz"
                    with tarfile.open(archive, "w:gz") as output:
                        entry = tarfile.TarInfo(name)
                        entry.type = kind
                        entry.linkname = "../../outside" if kind == tarfile.SYMTYPE else ""
                        output.addfile(entry)
                        if "duplicate" in name:
                            output.addfile(entry)
                    with self.assertRaisesRegex(ValueError, "Unsafe"):
                        provider.extract_source(archive, root / "unpacked")
                    self.assertFalse((root / "unpacked").exists())

    def test_staged_manifest_binds_model_licences_and_every_runtime_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "source.tar.gz"
            files = {name: b"MIT notice" for name in (
                "LICENSE", "THIRD-PARTY-LICENSES.md", "ggml/LICENSE",
                "src/third_party/miniz/LICENSE", "src/third_party/silero_vad/LICENSE")}
            files["examples/common/dr_wav.h"] = (
                b"header\nThis software is available as a choice of the following licenses.\nMIT-0")
            files["ggml/src/ggml-cpu/llamafile/sgemm.cpp"] = b"// Copyright 2024 Mozilla Foundation\n// MIT\n\ncode"
            with tarfile.open(archive, "w:gz") as output:
                for name, body in files.items():
                    entry = tarfile.TarInfo("source/" + name)
                    entry.size = len(body)
                    output.addfile(entry, io.BytesIO(body))

            def materialize(pin, work, cache):
                target = work / pin["filename"]
                if pin["filename"].endswith(".tar.gz"):
                    shutil.copyfile(archive, target)
                else:
                    target.write_bytes(("pinned fixture " + pin["filename"]).encode())
                return target

            calls = []

            def run(command, log):
                command = list(map(str, command))
                calls.append(command)
                with Path(log).open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps(command) + "\n")
                if "--build" in command:
                    binary = Path(command[command.index("--build") + 1]) / "bin/transcribe-cli"
                    binary.parent.mkdir(parents=True)
                    binary.write_bytes(b"native fixture")

            for preset, filename, qualification in (
                    ("reference-tiny-en", "whisper-tiny.en-Q8_0.gguf", "reference-smoke-only"),
                    ("whisper-turbo-q8", "whisper-large-v3-turbo-Q8_0.gguf", "accuracy-candidate-unqualified")):
                with self.subTest(model=preset):
                    destination = root / preset
                    with patch.object(provider, "materialize", side_effect=materialize), \
                         patch.object(provider, "run", side_effect=run), \
                         patch.object(provider, "native_target", return_value="linux-x86_64"):
                        receipt = provider.provision(destination, "cmake", 2, model_id=preset)
                        with self.assertRaisesRegex(ValueError, "new transcription"):
                            provider.provision(destination, "cmake", 2)
                    manifest_path = Path(receipt["manifest"])
                    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                    self.assertEqual(receipt["sha256"], provider.digest(manifest_path))
                    bundle = Transcriber(manifest_path, expected_sha256=receipt["sha256"])
                    self.assertTrue(bundle.verify_all()["ok"])
                    self.assertFalse(Path(receipt["build_log"]).is_relative_to(destination))
                    self.assertEqual(set(manifest["assets"]), {"transcribe", "transcription_model"})
                    self.assertEqual(manifest["profile"], "transcribe-only")
                    self.assertEqual(manifest["model"]["qualification"], qualification)
                    self.assertEqual(manifest["provenance"]["model_preset"], preset)
                    self.assertEqual(bundle.asset("transcription_model").name, filename)
                    self.assertEqual(manifest["qualification"]["status"], "provisioned-unqualified")
                    self.assertEqual(set(manifest["files"]), {
                        path.relative_to(destination).as_posix()
                        for path in (destination / "transcribe").rglob("*") if path.is_file()})
                    for name, record in manifest["files"].items():
                        path = destination / name
                        self.assertEqual(record, {"sha256": provider.digest(path), "bytes": path.stat().st_size})
                    self.assertIn("transcribe/licenses/MODEL-LICENSE", manifest["files"])
                    self.assertEqual("transcribe/licenses/MODEL-UPSTREAM-LICENSE" in manifest["files"],
                                     preset == "reference-tiny-en")
                    if preset == "reference-tiny-en":
                        self.assertEqual(manifest["model"]["upstream_license"], "MIT")
                        self.assertTrue(any(pin["filename"] == "WHISPER-UPSTREAM-LICENSE"
                                            for pin in manifest["provenance"]["downloads"]))
                    self.assertIn("transcribe/licenses/DR-WAV-LICENSE.txt", manifest["files"])
                    self.assertIn("-DTRANSCRIBE_BUILD_SHARED=OFF", calls[0])
                    self.assertIn("-DTRANSCRIBE_ENABLE_VALIDATION_HOOKS=OFF", calls[0])
                    self.assertEqual(calls[-1][-1], "--help")


if __name__ == "__main__":
    unittest.main()
