"""Pinned input, extraction and complete standalone speech inventory checks."""
import difflib
import hashlib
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


CLI_SOURCE = b"int main() {\n    std::ofstream   output_file;\n}\n"
CLI_PATCHED = b'''int main() {
    // Dynamic modules must be registered before model/device selection.
    const transcribe_status backend_st = transcribe_init_backends_default();
    if (backend_st != TRANSCRIBE_OK) {
        std::fprintf(stderr, "backend initialization: %s\\n", transcribe_status_string(backend_st));
        return EXIT_FAILURE;
    }

    std::ofstream   output_file;
}
'''


def fixture_patch_record():
    """Synthetic source identity for exercising guards without bundling upstream."""
    record = dict(provider.DISPATCH_CLI_PATCH)
    change = "".join(difflib.unified_diff(
        CLI_SOURCE.decode().splitlines(keepends=True), CLI_PATCHED.decode().splitlines(keepends=True),
        fromfile="a/" + record["path"], tofile="b/" + record["path"])).encode()
    record.update(before_sha256=hashlib.sha256(CLI_SOURCE).hexdigest(),
                  after_sha256=hashlib.sha256(CLI_PATCHED).hexdigest(),
                  patch_sha256=hashlib.sha256(change).hexdigest())
    return record


class TranscribeProvisionTests(unittest.TestCase):
    def test_preparer_help_runs_with_isolated_source_imports(self):
        result = subprocess.run([sys.executable, "-I", "-B", str(Path(provider.__file__)), "--help"],
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("whisper-turbo-q8", result.stdout)
        self.assertIn("windows-dispatch", result.stdout)

    def test_unknown_or_non_windows_dispatch_profile_creates_no_artifacts(self):
        with tempfile.TemporaryDirectory() as directory:
            for target, profile in (("windows-amd64", "native"), ("linux-x86_64", "windows-dispatch"),
                                    ("macos-arm64", "windows-dispatch")):
                with self.subTest(target=target, profile=profile):
                    destination = Path(directory) / "bundle"
                    with patch.object(provider, "native_target", return_value=target), \
                         patch.object(provider, "materialize") as fetch, self.assertRaises(ValueError):
                        provider.provision(destination, cpu_profile=profile)
                    self.assertEqual(list(Path(directory).iterdir()), [])
                    fetch.assert_not_called()

    def test_source_patch_records_are_profile_bound_and_independent(self):
        self.assertEqual(provider.source_patch_records("conservative"), [])
        records = provider.source_patch_records("windows-dispatch")
        self.assertEqual(records, [provider.DISPATCH_CLI_PATCH])
        records[0]["after_sha256"] = "0" * 64
        self.assertEqual(provider.source_patch_records("windows-dispatch"), [provider.DISPATCH_CLI_PATCH])
        with self.assertRaisesRegex(ValueError, "Unknown transcription CPU profile"):
            provider.source_patch_records("native")

    def test_source_patch_refuses_unknown_or_already_patched_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            target = source / provider.DISPATCH_CLI_PATCH["path"]
            target.parent.mkdir(parents=True)
            target.write_bytes(CLI_SOURCE)
            with self.assertRaisesRegex(ValueError, "source_patch_input_mismatch"):
                provider.apply_source_patches(source, "windows-dispatch")
            self.assertEqual(target.read_bytes(), CLI_SOURCE)
            self.assertEqual(provider.apply_source_patches(source, "conservative"), [])
            self.assertEqual(target.read_bytes(), CLI_SOURCE)
            with patch.object(provider, "DISPATCH_CLI_PATCH", fixture_patch_record()):
                records = provider.apply_source_patches(source, "windows-dispatch")
                self.assertEqual(target.read_bytes(), CLI_PATCHED)
                self.assertEqual(records, provider.source_patch_records("windows-dispatch"))
                with self.assertRaisesRegex(ValueError, "source_patch_input_mismatch"):
                    provider.apply_source_patches(source, "windows-dispatch")
                self.assertEqual(target.read_bytes(), CLI_PATCHED)

    def test_source_patch_requires_expected_output_and_diff_before_write(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            target = source / provider.DISPATCH_CLI_PATCH["path"]
            target.parent.mkdir(parents=True)
            target.write_bytes(CLI_SOURCE)
            for field in ("after_sha256", "patch_sha256"):
                with self.subTest(field=field):
                    record = fixture_patch_record()
                    record[field] = "0" * 64
                    with patch.object(provider, "DISPATCH_CLI_PATCH", record), \
                         self.assertRaisesRegex(ValueError, "source_patch_output_mismatch"):
                        provider.apply_source_patches(source, "windows-dispatch")
                    self.assertEqual(target.read_bytes(), CLI_SOURCE)

    def test_windows_dispatch_rejects_missing_extra_or_non_release_binaries(self):
        with tempfile.TemporaryDirectory() as directory:
            build = Path(directory)
            release = build / "bin/Release"
            release.mkdir(parents=True)
            names = provider.native_filenames("windows-amd64", "windows-dispatch")
            for name in names:
                (release / name).write_bytes(b"unexecuted native fixture")
            self.assertEqual(set(provider.native_outputs(build, "windows-amd64", "windows-dispatch")), set(names))
            baseline = release / "ggml-cpu-x64.dll"
            baseline.unlink()
            with self.assertRaisesRegex(ValueError, "exact Release"):
                provider.native_outputs(build, "windows-amd64", "windows-dispatch")
            baseline.write_bytes(b"unexecuted baseline fixture")
            extra = release / "ggml-cpu-unreviewed.dll"
            extra.write_bytes(b"unreviewed")
            with self.assertRaisesRegex(ValueError, "exact Release"):
                provider.native_outputs(build, "windows-amd64", "windows-dispatch")
            extra.unlink()
            (build / "bin/Debug").mkdir()
            baseline.rename(build / "bin/Debug" / baseline.name)
            with self.assertRaisesRegex(ValueError, "exact Release"):
                provider.native_outputs(build, "windows-amd64", "windows-dispatch")

    def test_backend_query_rejects_missing_or_extra_devices_without_recording_identifiers(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for output in ("", "name=GPU kind=vulkan", "name=CPU kind=cpu\nname=GPU kind=cuda"):
                with patch.object(provider, "run_tool", return_value=output), \
                     self.assertRaisesRegex(ValueError, "exactly one local CPU"):
                    provider.probe_cpu_backend(root / "transcribe-cli.exe", root / "probe.log")
            self.assertFalse((root / "probe.log").exists())
            with patch.object(provider, "run_tool", return_value="name=synthetic-device kind=cpu") as probe:
                receipt = provider.probe_cpu_backend(root / "transcribe-cli.exe", root / "probe.log")
            self.assertEqual(receipt["selected_cpu_variant"], "not_observed")
            self.assertEqual(probe.call_args.kwargs["timeout"], 30)
            self.assertEqual(probe.call_args.kwargs["max_output"], 16384)
            self.assertNotIn("synthetic-device", (root / "probe.log").read_text())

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
            files[provider.DISPATCH_CLI_PATCH["path"]] = CLI_SOURCE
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
                if "-S" in command:
                    source = Path(command[command.index("-S") + 1])
                    self.assertEqual((source / provider.DISPATCH_CLI_PATCH["path"]).read_bytes(),
                                     CLI_PATCHED if cpu_profile == "windows-dispatch" else CLI_SOURCE)
                with Path(log).open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps(command) + "\n")
                if "--build" in command:
                    output = Path(command[command.index("--build") + 1]) / "bin"
                    if target == "windows-amd64":
                        output /= "Release"
                    output.mkdir(parents=True)
                    for name in provider.native_filenames(target, cpu_profile):
                        (output / name).write_bytes(b"native fixture")

            for preset, filename, qualification, target, cpu_profile in (
                    ("reference-tiny-en", "whisper-tiny.en-Q8_0.gguf", "reference-smoke-only",
                     "linux-x86_64", "conservative"),
                    ("whisper-turbo-q8", "whisper-large-v3-turbo-Q8_0.gguf", "accuracy-candidate-unqualified",
                     "linux-x86_64", "conservative"),
                    ("whisper-turbo-q8", "whisper-large-v3-turbo-Q8_0.gguf", "accuracy-candidate-unqualified",
                     "windows-amd64", "windows-dispatch")):
                with self.subTest(model=preset, cpu_profile=cpu_profile):
                    calls.clear()
                    destination = root / (preset + "-" + cpu_profile)
                    with patch.object(provider, "materialize", side_effect=materialize), \
                         patch.object(provider, "run", side_effect=run), \
                         patch.object(provider, "run_tool", return_value="name=CPU kind=cpu") as native_probe, \
                         patch.object(provider, "DISPATCH_CLI_PATCH", fixture_patch_record()), \
                         patch.object(provider, "native_target", return_value=target):
                        options = {"cpu_profile": cpu_profile} if cpu_profile != "conservative" else {}
                        receipt = provider.provision(destination, "cmake", 2, model_id=preset, **options)
                        expected_patches = provider.source_patch_records(cpu_profile)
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
                    self.assertEqual(manifest["provenance"]["cpu_profile"], cpu_profile)
                    self.assertEqual(manifest["provenance"]["source_patches"], expected_patches)
                    self.assertEqual(receipt["cpu_profile"], cpu_profile)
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
                    mode = "ON" if cpu_profile == "windows-dispatch" else "OFF"
                    self.assertIn("-DTRANSCRIBE_BUILD_SHARED=" + mode, calls[0])
                    self.assertIn("-DTRANSCRIBE_GGML_BACKEND_DL=" + mode, calls[0])
                    self.assertEqual("-DGGML_CPU_ALL_VARIANTS=ON" in calls[0], cpu_profile == "windows-dispatch")
                    self.assertIn("-DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded", calls[0])
                    self.assertIn("-DTRANSCRIBE_X86_CONSERVATIVE=ON", calls[0])
                    self.assertEqual(calls[1][calls[1].index("--config") + 1], "Release")
                    self.assertIn("-DTRANSCRIBE_ENABLE_VALIDATION_HOOKS=OFF", calls[0])
                    self.assertEqual(native_probe.call_args_list[0].args[1], ["--help"])
                    self.assertEqual(native_probe.call_args_list[0].kwargs["timeout"], 30)
                    self.assertEqual(native_probe.call_count, 2 if cpu_profile == "windows-dispatch" else 1)
                    if cpu_profile == "windows-dispatch":
                        self.assertEqual(manifest["provenance"]["backend_probe"]["cpu_devices"], 1)
                        self.assertEqual(native_probe.call_args.args[1], ["--list-devices"])
                    native_paths = {"transcribe/bin/" + name for name in provider.native_filenames(target, cpu_profile)}
                    self.assertEqual({name for name in manifest["files"] if name.startswith("transcribe/bin/")},
                                     native_paths)


if __name__ == "__main__":
    unittest.main()
