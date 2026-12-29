"""Offline regression checks for the optional Rust4PM build inputs."""
import hashlib
from pathlib import Path
import runpy
import tempfile
import tomllib
import unittest

BRIDGE = Path(__file__).resolve().parents[1] / "optional/rust4pm-bridge"
BUILD = runpy.run_path(str(BRIDGE / "prepare.py"))


class BridgeBuildTests(unittest.TestCase):
    def test_exact_direct_versions_match_locked_bridge_edges(self):
        manifest = tomllib.loads((BRIDGE / "Cargo.toml").read_text())
        packages = tomllib.loads((BRIDGE / "Cargo.lock").read_text())["package"]
        root = next(p for p in packages if p["name"] == manifest["package"]["name"])
        for name, dep in manifest["dependencies"].items():
            spec = dep if isinstance(dep, str) else dep["version"]
            if not spec.startswith("="):
                continue
            with self.subTest(dependency=name):
                versions = [p["version"] for p in packages if p["name"] == name]
                self.assertIn(spec[1:], versions)
                # Cargo distinguishes the direct edge when a provider uses another version.
                edge = name if len(versions) == 1 else f"{name} {spec[1:]}"
                self.assertIn(edge, root["dependencies"])

    def test_locked_sources_and_patches(self):
        packages = tomllib.loads((BRIDGE / "Cargo.lock").read_text())["package"]
        patches = tomllib.loads((BRIDGE / "Cargo.toml").read_text())["patch"]["crates-io"]
        self.assertNotIn("chrono", {p["name"] for p in packages})
        self.assertEqual([p["version"] for p in packages if p["name"] == "sad-chrono"], ["0.5.2"])
        parents = {p["name"]: p for p in packages if "sad-chrono" in p.get("dependencies", [])}
        self.assertEqual(set(parents), {"process_mining", "rusqlite", "schemars", "serde_with"})
        self.assertEqual(set(patches), set(parents))
        for name, package in parents.items():
            archive = f"{name}-{package['version']}"
            self.assertEqual(patches[name], {"path": f"deps/{archive}"})
            self.assertEqual(len(bytes.fromhex(BUILD["ARCHIVES"][archive])), hashlib.sha256().digest_size)

    def test_preserve_features_and_aliases(self):
        text = """[dependencies.chrono]
version = "0.4.40"
features = ["serde"]
[target.'cfg(foo)'.dependencies.chrono]
version = "0.4.42"
optional = true
[dependencies.chrono04]
version = "0.4.39"
package = "chrono"
[dev-dependencies.chrono04]
version = "0.4"
package = "chrono"
[dependencies.chrono_0_4]
version = "0.4.20"
package = "chrono"
"""
        expected = tomllib.loads(text)
        for dep in (*expected["dependencies"].values(), expected["dev-dependencies"]["chrono04"],
                    expected["target"]["cfg(foo)"]["dependencies"]["chrono"]):
            dep.update(package="sad-chrono", version="=0.5.2")
        self.assertEqual(tomllib.loads(BUILD["retarget"](text)), expected)

    def test_export_and_portable_runtime_are_immutable(self):
        with tempfile.TemporaryDirectory() as folder:
            package = Path(folder)
            app = package / "application"
            bridge = app / "modules/aegis-motion/optional/rust4pm-bridge"
            bridge.mkdir(parents=True)
            (app / "suite.json").write_text("{}")
            script = bridge / "prepare.py"
            script.write_bytes((BRIDGE / "prepare.py").read_bytes())
            prepare = runpy.run_path(str(script))["prepare"]
            with self.assertRaisesRegex(ValueError, "outside the checkout"):
                prepare(package, app / "build")
            (package / "manifest.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "outside the checkout"):
                prepare(package, package / "runtime" / "build")

    def test_tampered_archive_rejected_before_writing(self):
        with tempfile.TemporaryDirectory() as folder:
            cache = Path(folder)
            (cache / (next(iter(BUILD["ARCHIVES"])) + ".crate")).write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                BUILD["prepare"](cache, cache / "out")
            self.assertFalse((cache / "out").exists())
            with self.assertRaisesRegex(ValueError, "outside the checkout"):
                BUILD["prepare"](cache, BRIDGE)
