"""Prepare a pinned transcribe.cpp CPU bundle; never called by the runtime.

Requires a native CMake C/C++ toolchain on the preparation machine. The result
needs no compiler, pip packages or downloads. The small English model is only
a software smoke baseline; documentation accuracy needs separate evaluation.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import sys
import tarfile
import tempfile

if __package__ in (None, ""):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from portable.provision_speech import digest, download, run
from portable.local_assets import run_tool

CPU_PROFILES = ("conservative", "windows-dispatch")
# Exact MSVC CPU variants from the pinned ggml/src/CMakeLists.txt. The x64
# module is the baseline; upstream scores the others using CPUID and XCR0.
WINDOWS_DISPATCH_VARIANTS = (
    "x64", "sse42", "sandybridge", "haswell", "skylakex", "cannonlake",
    "cascadelake", "icelake", "alderlake",
)
WINDOWS_DISPATCH_DLLS = (
    "transcribe.dll", "ggml.dll", "ggml-base.dll",
    *("ggml-cpu-" + variant + ".dll" for variant in WINDOWS_DISPATCH_VARIANTS),
)
DISPATCH_CLI_PATCH = {
    "id": "transcribe-cli-dynamic-backend-init-v1",
    "path": "examples/cli/main.cpp",
    "before_sha256": "10ff49ba19f8f42abbb0f71d3fd32ba6198d3e1c2dce7d2870c35e01552549eb",
    "after_sha256": "61435000a07dd87be5cb3421abb37478fccedd7c9e2eb313241b91daecbfcfe3",
    "patch_sha256": "c0b30281ed03269a1e1236c631720b65f06828027af9bc8fa07884b8bd75f7b6",
}
_CLI_BACKEND_ANCHOR = b"    std::ofstream   output_file;\n"
_CLI_BACKEND_INIT = b'''    // Dynamic modules must be registered before model/device selection.
    const transcribe_status backend_st = transcribe_init_backends_default();
    if (backend_st != TRANSCRIBE_OK) {
        std::fprintf(stderr, "backend initialization: %s\\n", transcribe_status_string(backend_st));
        return EXIT_FAILURE;
    }

'''


def source_patch_records(cpu_profile="conservative"):
    """Exact prepared-source changes; upstream engine/model pins stay separate."""
    if cpu_profile not in CPU_PROFILES:
        raise ValueError("Unknown transcription CPU profile")
    return [dict(DISPATCH_CLI_PATCH)] if cpu_profile == "windows-dispatch" else []


def apply_source_patches(source, cpu_profile):
    """Patch only the exact pinned CLI, before configuring the dispatch build."""
    records = source_patch_records(cpu_profile)
    for record in records:
        path = Path(source) / record["path"]
        if path.is_symlink() or not path.is_file():
            raise ValueError("source_patch_input_mismatch")
        original = path.read_bytes()
        if hashlib.sha256(original).hexdigest() != record["before_sha256"]:
            raise ValueError("source_patch_input_mismatch")
        if original.count(_CLI_BACKEND_ANCHOR) != 1:
            raise ValueError("source_patch_anchor_mismatch")
        updated = original.replace(_CLI_BACKEND_ANCHOR, _CLI_BACKEND_INIT + _CLI_BACKEND_ANCHOR, 1)
        change = "".join(difflib.unified_diff(
            original.decode("utf-8").splitlines(keepends=True),
            updated.decode("utf-8").splitlines(keepends=True),
            fromfile="a/" + record["path"], tofile="b/" + record["path"])).encode("utf-8")
        if (hashlib.sha256(updated).hexdigest() != record["after_sha256"]
                or hashlib.sha256(change).hexdigest() != record["patch_sha256"]):
            raise ValueError("source_patch_output_mismatch")
        path.write_bytes(updated)
    return records


def native_filenames(target, cpu_profile="conservative"):
    """Closed runtime inventory shared by preparation and package verification."""
    if cpu_profile not in CPU_PROFILES:
        raise ValueError("Unknown transcription CPU profile")
    if cpu_profile == "windows-dispatch" and target != "windows-amd64":
        raise ValueError("windows-dispatch requires windows-amd64")
    executable = "transcribe-cli.exe" if target == "windows-amd64" else "transcribe-cli"
    return (executable, *WINDOWS_DISPATCH_DLLS) if cpu_profile == "windows-dispatch" else (executable,)


def native_outputs(build, target, cpu_profile):
    """Select the existing static CLI or the exact Windows Release DLL set."""
    expected = native_filenames(target, cpu_profile)
    output = Path(build) / "bin"
    if cpu_profile == "conservative":
        binaries = list(output.rglob(expected[0]))
        if len(binaries) != 1 or binaries[0].is_symlink():
            raise ValueError("Expected one native transcription executable")
        return {expected[0]: binaries[0]}
    actual = set()
    for path in output.rglob("*"):
        if path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction()):
            raise ValueError("Linked Windows native output refused")
        if path.is_file() and path.suffix.lower() in (".exe", ".dll", ".so", ".dylib"):
            actual.add(path.relative_to(output).as_posix())
    if actual != {"Release/" + name for name in expected}:
        raise ValueError("Windows dispatch requires the exact Release native inventory")
    return {name: output / "Release" / name for name in expected}


def probe_cpu_backend(executable, log):
    """Use upstream's model-free query without retaining device identifiers."""
    output = run_tool(executable, ["--list-devices"], cwd=executable.parent,
                      timeout=30, max_output=16384)
    if re.findall(r"\bkind=(\S+)", output) != ["cpu"]:
        raise ValueError("Expected exactly one local CPU backend")
    receipt = {"command": "--list-devices", "status": "passed", "cpu_devices": 1,
               "selected_cpu_variant": "not_observed",
               "output_sha256": hashlib.sha256(output.encode("utf-8")).hexdigest()}
    with Path(log).open("a", encoding="utf-8") as stream:
        stream.write(json.dumps({"native_backend_probe": receipt}) + "\n")
    return receipt


def native_target():
    targets = {("Darwin", "arm64"): "macos-arm64", ("Darwin", "x86_64"): "macos-x86_64",
               ("Linux", "aarch64"): "linux-arm64", ("Linux", "x86_64"): "linux-x86_64",
               ("Windows", "AMD64"): "windows-amd64"}
    try:
        return targets[(platform.system(), platform.machine())]
    except KeyError:
        raise ValueError("Unsupported native transcription build target") from None


def load_lock(source_file=None):
    base = Path(source_file or __file__).resolve()
    lock = json.loads(base.with_name("transcribe-lock.json").read_text(encoding="utf-8"))
    ext_path = base.with_name("transcribe-diarization-lock.json")
    if ext_path.is_file():
        ext = json.loads(ext_path.read_text(encoding="utf-8"))
        lock = {
            **lock,
            "models": {**lock.get("models", {}), **ext.get("models", {})},
            "diarizers": {**lock.get("diarizers", {}), **ext.get("diarizers", {})},
        }
    return lock


def model_presets(lock):
    return {"reference-tiny-en": lock["model"], **lock.get("models", {})}


def diarizer_presets(lock):
    return dict(lock.get("diarizers", {}))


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


def provision(destination, cmake="cmake", jobs=2, cache=None, model_id="reference-tiny-en",
              cpu_profile="conservative", diarizer_id=None, metal=False):
    if isinstance(jobs, bool) or not isinstance(jobs, int) or not 1 <= jobs <= 64:
        raise ValueError("jobs must be between 1 and 64")
    target = native_target()
    native_filenames(target, cpu_profile)  # Reject unsupported profiles before creating artifacts.
    if metal and target != "macos-arm64":
        raise ValueError("Metal acceleration requires macos-arm64")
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
    lock = load_lock(source_file)
    presets = model_presets(lock)
    if not isinstance(model_id, str) or model_id not in presets:
        raise ValueError("Unknown pinned transcription model")
    selected_model = presets[model_id]
    selected_diarizer = None
    if diarizer_id is not None:
        d_presets = diarizer_presets(lock)
        if not isinstance(diarizer_id, str) or diarizer_id not in d_presets:
            raise ValueError("Unknown pinned diarization model")
        selected_diarizer = d_presets[diarizer_id]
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
    if metal:
        flags[flags.index("-DTRANSCRIBE_METAL=OFF")] = "-DTRANSCRIBE_METAL=ON"
    if cpu_profile == "windows-dispatch":
        flags[flags.index("-DTRANSCRIBE_BUILD_SHARED=OFF")] = "-DTRANSCRIBE_BUILD_SHARED=ON"
        flags[flags.index("-DTRANSCRIBE_GGML_BACKEND_DL=OFF")] = "-DTRANSCRIBE_GGML_BACKEND_DL=ON"
        flags.append("-DGGML_CPU_ALL_VARIANTS=ON")
    backend_probe = None
    with tempfile.TemporaryDirectory(prefix="aegis-transcribe-build-") as directory:
        work = Path(directory)
        archive = materialize(lock["engine"]["source"], work, cache)
        source_root = work / "source"
        source_root.mkdir()
        source = extract_source(archive, source_root)
        source_patches = apply_source_patches(source, cpu_profile)
        with log.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({"source_patches": source_patches}) + "\n")
        build = work / "build"
        run([cmake, "-S", source, "-B", build, *flags], log)
        run([cmake, "--build", build, "--config", "Release", "--target", "transcribe-cli",
             "--parallel", str(jobs)], log)
        binaries = native_outputs(build, target, cpu_profile)
        executable_name = native_filenames(target, cpu_profile)[0]
        for name, original in binaries.items():
            shutil.copyfile(original, payload / "bin" / name)
        executable = payload / "bin" / executable_name
        executable.chmod(0o755)
        help_output = run_tool(executable, ["--help"], cwd=executable.parent, timeout=30, max_output=65536)
        with log.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({"native_help_probe": {"status": "passed",
                "output_sha256": hashlib.sha256(help_output.encode("utf-8")).hexdigest()}}) + "\n")
        if cpu_profile == "windows-dispatch":
            backend_probe = probe_cpu_backend(executable, log)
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
        diarizer_model_path = None
        if selected_diarizer is not None:
            d_paths = {"model": payload / "models" / selected_diarizer["artifacts"]["model"]["filename"],
                       "license": payload / "licenses/DIARIZER-LICENSE", "card": payload / "licenses/DIARIZER-CARD.md",
                       "upstream_license": payload / "licenses/DIARIZER-UPSTREAM-LICENSE"}
            for role, pin in selected_diarizer["artifacts"].items():
                shutil.copyfile(materialize(pin, work, cache), d_paths[role])
            diarizer_model_path = d_paths["model"]
    files = {path.relative_to(destination).as_posix(): {"sha256": digest(path), "bytes": path.stat().st_size}
             for path in sorted(payload.rglob("*")) if path.is_file()}
    asset_map = {"transcribe": executable, "transcription_model": model_paths["model"]}
    if diarizer_model_path is not None:
        asset_map["diarization_model"] = diarizer_model_path
    assets = {name: {"path": path.relative_to(destination).as_posix(), "sha256": digest(path)}
              for name, path in asset_map.items()}
    downloads = [lock["engine"]["source"], *selected_model["artifacts"].values()]
    if selected_diarizer is not None:
        downloads.extend(selected_diarizer["artifacts"].values())
    manifest = {"schema_version": 1, "profile": "transcribe-only", "target": target,
                "engine": lock["engine"], "model": {k: v for k, v in selected_model.items() if k != "artifacts"},
                "assets": assets, "files": files,
                "qualification": {"status": "provisioned-unqualified", "domain_accuracy": "not-evaluated"},
                "provenance": {"build_flags": flags, "build_log_sha256": digest(log),
                               "build_platform": platform.platform(),
                               "model_preset": model_id, "diarizer_preset": diarizer_id,
                               "metal": metal, "cpu_profile": cpu_profile,
                               "source_patches": source_patches,
                               "downloads": downloads}}
    if selected_diarizer is not None:
        manifest["diarizer"] = {k: v for k, v in selected_diarizer.items() if k != "artifacts"}
    if backend_probe is not None:
        manifest["provenance"]["backend_probe"] = backend_probe
    manifest_path = destination / "transcribe-assets.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return {"manifest": str(manifest_path), "sha256": digest(manifest_path), "target": target,
            "build_log": str(log), "cpu_profile": cpu_profile}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--destination", required=True, type=Path)
    parser.add_argument("--cmake", default="cmake")
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--cache", type=Path, help="Reuse exact pinned filenames from this preparation directory")
    lock = load_lock(__file__)
    parser.add_argument("--model", choices=sorted(model_presets(lock)), default="reference-tiny-en",
                        help="Pinned model recipe; default is a software smoke reference only")
    parser.add_argument("--cpu-profile", choices=CPU_PROFILES, default="conservative",
                        help="Optional Windows CPU variants selected by the pinned native backend")
    diar_choices = sorted(diarizer_presets(lock))
    if diar_choices:
        parser.add_argument("--diarizer", choices=diar_choices, default=None,
                            help="Optional pinned speaker diarization model (e.g. sortformer-v2.1)")
    parser.add_argument("--metal", action="store_true",
                        help="Enable Apple Silicon Metal backend (macos-arm64 only)")
    args = parser.parse_args()
    print(json.dumps(provision(args.destination, args.cmake, args.jobs, args.cache, args.model,
                               args.cpu_profile, getattr(args, "diarizer", None), args.metal), indent=2))


if __name__ == "__main__":
    main()
