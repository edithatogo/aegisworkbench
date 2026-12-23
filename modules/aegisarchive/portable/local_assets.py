"""Shared local asset integrity and explicit process boundary; no model policy."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import threading


def _file(path):
    path = Path(path).resolve(strict=True)
    if not path.is_file():
        raise ValueError("Expected a regular file: " + str(path))
    return path


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def immutable_root(application_root):
    """Include the sibling runtime when code is inside an assembled package."""
    application_root = Path(application_root).resolve()
    if application_root.name == "application" and (application_root.parent / "manifest.json").is_file():
        return application_root.parent
    return application_root


def confined_file(root, relative):
    if (not isinstance(relative, str) or not relative or "\\" in relative
            or ":" in relative or "\x00" in relative
            or PurePosixPath(relative).is_absolute()
            or any(part in ("", ".", "..") for part in relative.split("/"))):
        raise ValueError("invalid_asset_path")
    root = Path(root).resolve(strict=True)
    path = root.joinpath(*relative.split("/"))
    if (any(part.is_symlink() or (hasattr(part, "is_junction") and part.is_junction())
            for part in (path, *path.parents) if part != root and root in part.parents)
            or not path.resolve().is_relative_to(root) or not path.is_file()):
        raise ValueError("asset_must_be_regular_inside_bundle")
    return path


def verify_inventory(root, files, *, excluded=()):
    """Verify a complete local inventory, including absence of unlisted files."""
    root = Path(root).resolve(strict=True)
    if (not isinstance(files, dict) or not files or len(files) > 100000
            or any(not isinstance(name, str) for name in files)):
        raise ValueError("invalid_file_inventory")
    if len({name.casefold() for name in files}) != len(files):
        raise ValueError("inventory_path_collision")
    actual = set()
    for path in root.rglob("*"):
        if path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction()):
            raise ValueError("inventory_link_refused")
        if path.is_file():
            actual.add(path.relative_to(root).as_posix())
        elif not path.is_dir():
            raise ValueError("inventory_special_file")
    if actual - set(excluded) != set(files) or set(files) & set(excluded):
        raise ValueError("inventory_file_set_mismatch")
    for relative, record in files.items():
        path = confined_file(root, relative)
        if (not isinstance(record, dict)
                or not isinstance(record.get("sha256"), str)
                or not re.fullmatch(r"[0-9a-f]{64}", record["sha256"])):
            raise ValueError("invalid_inventory_digest")
        for key in ("bytes", "size"):
            if key in record and (type(record[key]) is not int or record[key] < 0
                                  or path.stat().st_size != record[key]):
                raise ValueError("inventory_size_mismatch")
        if digest(path) != record["sha256"]:
            raise ValueError("inventory_digest_mismatch")
    return {"ok": True, "files": len(files)}


@dataclass(frozen=True)
class ManifestSnapshot:
    """Bytes bound to the reviewed bundle root, shared across provider starts."""
    path: Path
    content: bytes


class AssetBundle:
    """Existing Archive mapping/list asset manifests, optionally externally pinned."""
    def __init__(self, manifest, *, expected_sha256=None):
        if isinstance(manifest, ManifestSnapshot):
            self.manifest_path = manifest.path
            if self.manifest_path.resolve() != self.manifest_path:
                raise ValueError("Model manifest path changed")
            content = manifest.content
        else:
            self.manifest_path = _file(manifest)
            if self.manifest_path.stat().st_size > 16 * 1024 * 1024:
                raise ValueError("manifest_size_limit")
            content = self.manifest_path.read_bytes()
        if len(content) > 16 * 1024 * 1024:
            raise ValueError("manifest_size_limit")
        self.root = self.manifest_path.parent
        self.manifest_sha256 = hashlib.sha256(content).hexdigest()
        if expected_sha256 is not None and (
                not isinstance(expected_sha256, str)
                or not re.fullmatch(r"[0-9a-f]{64}", expected_sha256)
                or self.manifest_sha256 != expected_sha256):
            raise ValueError("manifest_digest_mismatch")
        self.config = json.loads(content)
        if not isinstance(self.config, dict) or not isinstance(self.config.get("assets"), (dict, list)):
            raise ValueError("invalid_asset_manifest")

    def asset(self, name):
        assets = self.config["assets"]
        if isinstance(assets, list):
            matches = [asset for asset in assets if asset["id"] == name]
            if len(matches) != 1:
                raise ValueError("Expected exactly one asset: " + name)
            relative = "runtime/" + name + "/" + matches[0]["entrypoint"]
            record = {"path": relative, "sha256": self.config["files"][relative]["sha256"]}
        else:
            record = assets[name]
        path = confined_file(self.root, record["path"])
        expected = record.get("sha256", "")
        if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
            raise ValueError("Asset requires a SHA-256 digest")
        if digest(path) != expected:
            raise ValueError("Asset digest mismatch: " + name)
        return path

    def verify_all(self):
        if digest(self.manifest_path) != self.manifest_sha256:
            raise ValueError("manifest_changed")
        return verify_inventory(self.root, self.config.get("files"),
                                excluded=(self.manifest_path.name,))


def run_tool(executable, arguments, *, text=None, timeout=300, cwd=None,
             max_output=None, backends="cpu"):
    """Explicit local process; bounded mode discards stderr and never echoes it."""
    if backends not in ("cpu", "metal"):
        raise ValueError("unsupported_backend_mask")
    executable = _file(executable)
    command = [str(executable), *map(str, arguments)]
    if max_output is None:
        return subprocess.run(command, input=text, text=True, encoding="utf-8",
                              capture_output=True, timeout=timeout, cwd=cwd, check=True,
                              env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1",
                                   "PYTHONNOUSERSITE": "1"}).stdout
    if type(max_output) is not int or max_output < 1 or text is not None:
        raise ValueError("invalid_bounded_process_options")
    # Native ASR needs no credentials, model cache or environment-injected libraries.
    env = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR", "LANG", "LC_ALL")
           if key in os.environ}
    # CPU variants remain local to the verified provider directory. The fixed
    # mask also excludes ggml's external-module and GPU registration paths.
    env["TRANSCRIBE_BACKENDS"] = backends
    if cwd is not None:
        env.update({key: str(cwd) for key in ("TMP", "TEMP", "TMPDIR")})
    with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, cwd=cwd, env=env) as process:
        chunks, failures = [], []

        def read_output():
            count = 0
            try:
                while block := process.stdout.read(65536):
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
        # Match text=True's universal newlines after enforcing the byte limit.
        # JSON string escapes stay untouched, preserving decoded source text.
        return b"".join(chunks).decode("utf-8", errors="strict").replace("\r\n", "\n").replace("\r", "\n")
