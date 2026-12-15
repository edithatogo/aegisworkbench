"""Prepare an offline, disposable Rust4PM build without editing Cargo's cache."""
import argparse
import hashlib
import io
from pathlib import Path
import shutil
import tarfile

HERE = Path(__file__).resolve().parent

# Original registry checksums, retained here because Cargo omits them for path patches.
ARCHIVES = {
    "process_mining-0.7.1": "be919e400388d9cc922b35d157f5550b612379d1a230cdc5c0e5e76a1d9cc22b",
    "rusqlite-0.41.1": "da9bba6f3506135e120a6586df05be18b48d18896600646a4bec8f993d91a594",
    "schemars-1.2.3": "ab508826f74a77ca9d5aba6ff19b522583ee3eaf28a19384ff3d0e5835fadf6e",
    "serde_with-3.25.0": "56cb1ca7c93ae63d6439b5250f6b6b040f7e121f32e5dd2f5d523dd4149b3204",
}


def retarget(text):
    # The crate aliases stay the same, including rusqlite's wasm target and
    # schemars' dev dependency. Only change the normalized registry manifests.
    text = text.replace('package = "chrono"\n', '')
    for alias, versions in (
        ("chrono", ("0.4.40", "0.4.42")),
        ("chrono04", ("0.4.39", "0.4")),
        ("chrono_0_4", ("0.4.20",)),
    ):
        for version in versions:
            key = f'dependencies.{alias}]\n'
            text = text.replace(key + f'version = "{version}"',
                                key + 'package = "sad-chrono"\nversion = "=0.5.2"')
    return text


def prepare(cache, output):
    # Source exports have no .git. Portable builds also own the adjacent runtime.
    root = next((p for p in HERE.parents if (p / "suite.json").is_file()
                 or (p / ".git").exists()), HERE.parents[1])
    if root.name == "application" and (root.parent / "manifest.json").is_file():
        root = root.parent
    if output.resolve().is_relative_to(root):
        raise ValueError("choose a new build directory outside the checkout or package")
    archives = {}
    for name, digest in ARCHIVES.items():
        data = (cache / f"{name}.crate").read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"checksum mismatch for {name}")
        archives[name] = data

    output.mkdir(mode=0o700)
    for name, data in archives.items():
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            archive.extractall(output / "deps", filter="data")
        manifest = output / "deps" / name / "Cargo.toml"
        manifest.write_text(retarget(manifest.read_text(encoding="utf-8")),
                            encoding="utf-8", newline="\n")
    shutil.copytree(HERE / "src", output / "src")
    for name in ("Cargo.lock", "Cargo.toml"):
        shutil.copyfile(HERE / name, output / name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--crate-cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    prepare(args.crate_cache, args.output)
