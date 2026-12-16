# SPDX-License-Identifier: Apache-2.0
"""Private release checks use fictional archives and no live GitHub writes."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]


class ReleaseWorkflow(unittest.TestCase):
    def test_signed_path_cannot_publish_or_substitute_a_preview(self):
        workflow = (ROOT / ".github/workflows/release.yml").read_text()
        self.assertIn('scripts/release_assets.py --version "$RELEASE_VERSION"', workflow)
        self.assertIn('--revision "$GITHUB_SHA" remote --release-id "$RELEASE_ID"', workflow)
        self.assertIn("github.event.release.id", workflow)
        self.assertIn("release-source-", workflow)
        self.assertNotIn("contents: write", workflow)
        self.assertNotIn("gh release upload", workflow)
        self.assertNotIn("gh release create", workflow)


spec = importlib.util.spec_from_file_location("release", ROOT / "scripts/release_assets.py")
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)
VERSION = "v0.1.0-beta.1"
REV = "a" * 40
REVS = {"workbench": REV, "archive": "b" * 40}


def tar_member(name, body):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w:gz") as archive:
        if name == 'release-manifest.json':
            archive.addfile(tarfile.TarInfo('release-metadata.json'))
            archive.addfile(tarfile.TarInfo('README.md'))
        entry = tarfile.TarInfo(name)
        entry.size = len(body)
        archive.addfile(entry, io.BytesIO(body))
    return stream.getvalue()


class SignedSelection(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.pkg = self.root / "reviewed packages"
        self.pkg.mkdir()
        self.names = a.packages(VERSION)
        self.archive = tar_member(f"aegisarchive-{VERSION}/README.md", b"example")
        (self.pkg / self.names["archive"]).write_bytes(self.archive)
        source = json.dumps({"revisions": REVS, "runtime_included": False}).encode()
        (self.pkg / self.names["source"]).write_bytes(tar_member("release-manifest.json", source))
        for t in a.TARGETS:
            path = self.pkg / self.names[t]
            raw = json.dumps({"runtime": {"version": "3.15.3", "entrypoint": "python"},
                              "files": {"runtime/python/python": {"sha256": "d"*64}},
                              "target": t, "revisions": REVS, "format": "aegis-workbench-portable/1",
                              "runtime_scope": "core_python_only_optional_models_node_and_providers_not_included"}).encode()
            if path.suffix == ".zip":
                with zipfile.ZipFile(path, "w") as z:
                    z.writestr("manifest.json", raw)
            else:
                path.write_bytes(tar_member("manifest.json", raw))
            receipt = dict(launcher="passed", python="3.15.3", runtime_sha256="d"*64,
                           revisions=REVS, target=t, artifact_sha256=a.digest(path),
                           manifest_sha256=hashlib.sha256(raw).hexdigest(), relocated_with_spaces=True,
                           sqlite_fts5=True, archive_help="passed", motion_fixture="passed",
                           knowledge_fixture="passed", forge_effect_and_nonreplay="passed",
                           package_inventory_after="passed")
            (self.root / (t + ".json")).write_text(json.dumps(receipt))
        self.enterContext(patch.object(a, "revisions", return_value=REVS))
        def git(*args):
            return self.archive if args[-1] != REV else tar_member("README.md", b"")
        self.enterContext(patch.object(a, "git", side_effect=git))
        self.canonical, self.hashes = a.check(self.pkg, VERSION, REV, self.root, unsigned=True)
        (self.pkg / a.SUMS).write_bytes(self.canonical)
        (self.pkg / a.KEY).write_bytes(b"fictional")
        (self.pkg / a.SIGNATURE).write_bytes(b"fixture")
        self.pin = hashlib.sha256(self.canonical).hexdigest()

    def test_reject_key_substitution_before_gpg(self):
        with patch.object(a.subprocess, "run") as invoke, self.assertRaisesRegex(ValueError, "untrusted"):
            a.check(self.pkg, VERSION, REV)
        invoke.assert_not_called()

    def test_key_and_signature_pins(self):
        with patch.object(a, "PUBLIC_CERTIFICATE_SHA256", a.digest(self.pkg / a.KEY)), \
             patch.object(a.subprocess, "run"), patch.object(a.subprocess, "check_output") as status:
            good = f"[GNUPG:] VALIDSIG {a.SIGNER} ... {a.PRIMARY}\n".encode()
            status.return_value = good
            a.verify_signature(self.pkg)
            for invalid in (b"", good * 2, good.replace(a.PRIMARY.encode(), b"other"),
                            good.replace(a.SIGNER.encode(), b"other"), b"[GNUPG:] EXPKEYSIG key\n" + good):
                status.return_value = invalid
                with self.assertRaises(ValueError):
                    a.verify_signature(self.pkg)

    def test_unsafe_name_or_incomplete_selection(self):
        for invalid in ("../v1", "v2/../x", "v1\n", "v1..", "--help"):
            with self.assertRaises(ValueError):
                a.packages(invalid)
        rogue = self.pkg / "unreviewed"
        rogue.write_bytes(b"extra")
        with self.assertRaises(ValueError):
            a.check(self.pkg, VERSION, REV)
        rogue.unlink()
        (self.pkg / a.SIGNATURE).unlink()
        with self.assertRaises(ValueError):
            a.check(self.pkg, VERSION, REV)

    @patch.object(a, "verify_signature")
    def test_exact_bytes_receipts_and_revision(self, verify):
        a.check(self.pkg, VERSION, REV, self.root)
        verify.assert_called_once()
        with patch.object(a, "revisions", return_value={"workbench": "c" * 40}):
            with self.assertRaisesRegex(ValueError, "source mismatch"):
                a.check(self.pkg, VERSION, REV)
        receipt = self.root / "linux-arm64.json"
        data = json.loads(receipt.read_text())
        for k, v in (("artifact_sha256", "other"), ("manifest_sha256", "other"),
                     ("target", "linux-x86_64"), ("relocated_with_spaces", False),
                     ("package_inventory_after", "failed"), ("launcher", "failed"),
                     ("python", "incorrect"), ("runtime_sha256", "incorrect")):
            receipt.write_text(json.dumps({**data, k: v}))
            with self.assertRaisesRegex(ValueError, "qualification mismatch"):
                a.check(self.pkg, VERSION, REV, self.root)
        for changed in (self.canonical * 2, self.canonical.replace(b"aegis", b"../other")):
            (self.pkg / a.SUMS).write_bytes(changed)
            with self.assertRaisesRegex(ValueError, "inventory"):
                a.check(self.pkg, VERSION, REV)
        (self.pkg / a.SUMS).write_bytes(self.canonical)
        (self.pkg / self.names["windows-amd64"]).write_bytes(b"x")
        with self.assertRaisesRegex(ValueError, "inventory"):
            a.check(self.pkg, VERSION, REV)

    @patch.object(a, "verify_signature")
    def test_draft_stage_roundtrip_and_ambiguous_failure(self, verify):
        store = {}
        url = "https://uploads.github.com/repos/edithatogo/aegisworkbench/releases/12/assets"
        draft = dict(id=12, tag_name=VERSION, draft=True, target_commitish=REV,
                     upload_url=url + "{?name,label}", assets=[])

        def send(command, **kwargs):
            path = Path(command[-1])
            self.assertEqual(command[:3], ["gh", "api", url + "?name=" + path.name])
            self.assertEqual(command[3:5], ["--method", "POST"])
            pos = len(store) + 1
            store[f"assets/{pos}"] = path.read_bytes()
            row = dict(id=pos, name=path.name, size=path.stat().st_size,
                       state="uploaded", digest="sha256:" + a.digest(path))
            draft["assets"].append(row)
            return json.dumps(row).encode()

        def fetch(route, destination=None):
            if destination is None:
                self.assertEqual(route, "12")
                return draft
            destination.write_bytes(store[route])

        def stage():
            return a.stage(self.pkg, 12, VERSION, REV, self.root, self.pin)

        with patch.object(a, "api", side_effect=fetch), \
             patch.object(a.subprocess, "check_output", side_effect=send) as upload:
            for field, bad in (("id", 13), ("upload_url", "other"), ("draft", False), ("tag_name", "v2"), ("target_commitish", "main")):
                with patch.dict(draft, {field: bad}), self.assertRaises(ValueError):
                    stage()
            with self.assertRaisesRegex(ValueError, "reviewed inventory"):
                a.stage(self.pkg, 12, VERSION, REV, self.root, "wrong")
            upload.assert_not_called()
            self.assertEqual(stage(), self.canonical)
            self.assertEqual(len(store), 11)
            statement = json.loads(a.statement(VERSION, REV, self.hashes))
            self.assertEqual(len(statement["subject"]), 7)
            draft["assets"].pop()
            with self.assertRaisesRegex(ValueError, "already has assets"):
                stage()
            with self.assertRaisesRegex(ValueError, "incomplete"):
                a.remote(self.root, 12, VERSION, REV, True)
            self.assertEqual(upload.call_count, 11)
