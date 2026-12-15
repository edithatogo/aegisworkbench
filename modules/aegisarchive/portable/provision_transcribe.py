"""Prepare a pinned transcribe.cpp CPU bundle; never called by the runtime.

Requires a native CMake C/C++ toolchain on the preparation machine. The result
needs no compiler, pip packages or downloads. The small English model is only
a software smoke baseline; documentation accuracy needs separate evaluation.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path, PurePosixPath
import platform
import shutil
import sys
import tarfile
import tempfile

if __package__ in (None, ""):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from portable.provision_speech import digest, download, run


def native_target():
    targets = {("Darwin", "arm64"): "macos-arm64", ("Darwin", "x86_64"): "macos-x86_64",
               ("Linux", "aarch64"): "linux-arm64", ("Linux", "x86_64"): "linux-x86_64",
               ("Windows", "AMD64"): "windows-amd64"}
    try:
        return targets[(platform.system(), platform.machine())]
    except KeyError:
        raise ValueError("Unsupported native transcription build target") from None


def model_presets(lock):
    return {"reference-tiny-en": lock["model"], **lock.get("models", {})}


def materialize(pin, directory, cache=None):
    """Reuse hash-checked preparation inputs, or the existing download helper."""
    path = directory / pin["filename"]
    cached = cache / pin["filename"] if cache is not None else None
    if cached is not None and cached.exists():
        if cached.is_symlink() or not cached.is_file():
            raise ValueError("Expected a regular cached artifact")
        shutil.copyfile(cached, path)
    else:
        download(pin["url"], path, pin["sha256"])
    if path.stat().st_size != pin["bytes"] or digest(path) != pin["sha256"]:
        raise ValueError("Pinned transcription artifact differs: " + pin["filename"])
    return path


def extract_source(archive, destination):
    with tarfile.open(archive) as source:
        names = set()
        for member in source:
            name = PurePosixPath(member.name)
            if (name.is_absolute() or ".." in name.parts or "\\" in member.name
                    or not (member.isfile() or member.isdir()) or name in names):
                raise ValueError("Unsafe transcription source member: " + member.name)
            names.add(name)
        source.extractall(destination, filter="data")
    roots = list(destination.iterdir())
    if len(roots) != 1 or not roots[0].is_dir():
        raise ValueError("Expected one transcription source root")
    return roots[0]


def provision(destination, cmake="cmake", jobs=2, cache=None, model_id="reference-tiny-en"):
    if isinstance(jobs, bool) or not isinstance(jobs, int) or not 1 <= jobs <= 64:
        raise ValueError("jobs must be between 1 and 64")
    target = native_target()
    destination = Path(destination).absolute()
    source_file = Path(__file__).resolve()
    application = next((p for p in source_file.parents if (p / "suite.json").is_file()), source_file.parents[1])
    if (destination.exists() or any(p.is_symlink() for p in (destination, *destination.parents))
            or destination.resolve().is_relative_to(application)):
        raise ValueError("Choose a new transcription bundle directory outside application source")
    log = destination.with_name(destination.name + "-build.log")
    if log.exists() or log.is_symlink():
        raise ValueError("Transcription build log already exists")
    if cache is not None:
        cache = Path(cache).resolve(strict=True)
        if not cache.is_dir():
            raise ValueError("Cache must be a directory of pinned preparation inputs")
    lock = json.loads(source_file.with_name("transcribe-lock.json").read_text(encoding="utf-8"))
    presets = model_presets(lock)
    if not isinstance(model_id, str) or model_id not in presets:
        raise ValueError("Unknown pinned transcription model")
    selected_model = presets[model_id]
    destination.mkdir(mode=0o700, parents=False)
    log.touch(exist_ok=False)
    payload = destination / "transcribe"
    for directory in ("bin", "models", "licenses"):
        (payload / directory).mkdir(parents=True)
    flags = ["-DCMAKE_BUILD_TYPE=Release", "-DTRANSCRIBE_BUILD_TESTS=OFF",
             "-DTRANSCRIBE_BUILD_EXAMPLES=ON", "-DTRANSCRIBE_BUILD_TOOLS=OFF",
             "-DTRANSCRIBE_BUILD_SHARED=OFF", "-DTRANSCRIBE_GGML_BACKEND_DL=OFF",
             "-DTRANSCRIBE_ENABLE_VALIDATION_HOOKS=OFF", "-DTRANSCRIBE_USE_OPENMP=OFF",
             "-DTRANSCRIBE_USE_SYSTEM_BLAS=OFF", "-DTRANSCRIBE_METAL=OFF",
             "-DTRANSCRIBE_VULKAN=OFF", "-DTRANSCRIBE_CUDA=OFF", "-DTRANSCRIBE_HIP=OFF",
             "-DTRANSCRIBE_X86_CONSERVATIVE=ON", "-DGGML_NATIVE=OFF", "-DGGML_RPC=OFF",
             "-DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded"]
    if target.startswith("linux-"):
        flags.append("-DCMAKE_EXE_LINKER_FLAGS=-static-libgcc -static-libstdc++")
    with tempfile.TemporaryDirectory(prefix="aegis-transcribe-build-") as directory:
        work = Path(directory)
        archive = materialize(lock["engine"]["source"], work, cache)
        source_root = work / "source"
        source_root.mkdir()
        source = extract_source(archive, source_root)
        build = work / "build"
        run([cmake, "-S", source, "-B", build, *flags], log)
        run([cmake, "--build", build, "--config", "Release", "--target", "transcribe-cli",
             "--parallel", str(jobs)], log)
        executable_name = "transcribe-cli.exe" if target.startswith("windows-") else "transcribe-cli"
        binaries = list((build / "bin").rglob(executable_name))
        if len(binaries) != 1 or binaries[0].is_symlink():
            raise ValueError("Expected one native transcription executable")
        executable = payload / "bin" / executable_name
        shutil.copyfile(binaries[0], executable)
        executable.chmod(0o755)
        run([executable, "--help"], log)
        notices = {"LICENSE": "TRANSCRIBE-LICENSE", "THIRD-PARTY-LICENSES.md": "THIRD-PARTY-LICENSES.md",
                   "ggml/LICENSE": "GGML-LICENSE", "src/third_party/miniz/LICENSE": "MINIZ-LICENSE",
                   "src/third_party/silero_vad/LICENSE": "SILERO-VAD-LICENSE"}
        for original, name in notices.items():
            shutil.copyfile(source / original, payload / "licenses" / name)
        # These additional CLI/CPU notices live in their pinned source headers.
        wav = (source / "examples/common/dr_wav.h").read_text(encoding="utf-8")
        marker = "This software is available as a choice of the following licenses."
        if marker not in wav:
            raise ValueError("Pinned dr_wav license text missing")
        (payload / "licenses/DR-WAV-LICENSE.txt").write_text(wav[wav.index(marker):], encoding="utf-8")
        tinyblas = (source / "ggml/src/ggml-cpu/llamafile/sgemm.cpp").read_text(encoding="utf-8")
        if "Copyright 2024 Mozilla Foundation" not in tinyblas.split("\n\n", 1)[0]:
            raise ValueError("Pinned tinyBLAS license text missing")
        (payload / "licenses/TINYBLAS-LICENSE.txt").write_text(tinyblas.split("\n\n", 1)[0] + "\n", encoding="utf-8")
        model_paths = {"model": payload / "models" / selected_model["artifacts"]["model"]["filename"],
                       "license": payload / "licenses/MODEL-LICENSE", "card": payload / "licenses/MODEL-CARD.md",
                       "upstream_license": payload / "licenses/MODEL-UPSTREAM-LICENSE"}
        for role, pin in selected_model["artifacts"].items():
            shutil.copyfile(materialize(pin, work, cache), model_paths[role])
    files = {path.relative_to(destination).as_posix(): {"sha256": digest(path), "bytes": path.stat().st_size}
             for path in sorted(payload.rglob("*")) if path.is_file()}
    assets = {name: {"path": path.relative_to(destination).as_posix(), "sha256": digest(path)}
              for name, path in {"transcribe": executable, "transcription_model": model_paths["model"]}.items()}
    manifest = {"schema_version": 1, "profile": "transcribe-only", "target": target,
                "engine": lock["engine"], "model": {k: v for k, v in selected_model.items() if k != "artifacts"},
                "assets": assets, "files": files,
                "qualification": {"status": "provisioned-unqualified", "domain_accuracy": "not-evaluated"},
                "provenance": {"build_flags": flags, "build_log_sha256": digest(log),
                               "build_platform": platform.platform(),
                               "model_preset": model_id,
                               "downloads": [lock["engine"]["source"], *selected_model["artifacts"].values()]}}
    manifest_path = destination / "transcribe-assets.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return {"manifest": str(manifest_path), "sha256": digest(manifest_path), "target": target,
            "build_log": str(log)}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--destination", required=True, type=Path)
    parser.add_argument("--cmake", default="cmake")
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--cache", type=Path, help="Reuse exact pinned filenames from this preparation directory")
    lock = json.loads(Path(__file__).with_name("transcribe-lock.json").read_text(encoding="utf-8"))
    parser.add_argument("--model", choices=sorted(model_presets(lock)), default="reference-tiny-en",
                        help="Pinned model recipe; default is a software smoke reference only")
    args = parser.parse_args()
    print(json.dumps(provision(args.destination, args.cmake, args.jobs, args.cache, args.model), indent=2))


if __name__ == "__main__":
    main()
