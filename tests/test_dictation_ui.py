"""Synthetic attended dictation boundaries; no native accuracy is claimed."""
from contextlib import redirect_stdout
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "modules" / "aegisarchive"))
from portable import dictation_server as app
from portable.transcription import TranscriptionError


def recording():
    output = io.BytesIO()
    with wave.open(output, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(16000)
        audio.writeframes(b"\x10\x00\xf0\xff" * 800)
    return output.getvalue()


class FixtureTranscriber:
    def __init__(self, root):
        self.root = root / "assets"
        self.root.mkdir()
        self.paths = []
        self.fail = None

    def transcribe(self, path, **options):
        path = Path(path)
        self.paths.append(path)
        self.options = options
        self.body = path.read_bytes()
        if self.fail:
            raise self.fail
        return {"schema_version": 1, "agentic": False, "raw_text": "Example comma unchanged.",
                "text": "Example comma unchanged.", "confidence": None, "words": [],
                "source": {"sha256": hashlib.sha256(self.body).hexdigest(), "duration_seconds": .1},
                "segments": [{"start": 0, "end": .1, "text": "Example comma unchanged.", "speaker": None}],
                "review_required": True, "warnings": ["confidence_not_available_from_provider_cli"]}


class DictationInterface(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.adapter = FixtureTranscriber(self.root)
        self.server = app.make_server(self.adapter, temp_root=self.root)
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
        self.thread.start()
        self.addCleanup(self.thread.join, 2)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def request(self, route="/status", body=b"{}", *, method="POST", overrides=None, duplicates=()):
        headers = {"Host": self.server.host, "Origin": "http://" + self.server.host,
                   "Authorization": "Bearer " + self.server.token,
                   "Content-Type": "audio/wav" if route == "/transcribe" else "application/json",
                   "Content-Length": str(len(body))}
        headers.update(overrides or {})
        connection = http.client.HTTPConnection(self.server.host, timeout=5)
        try:
            connection.putrequest(method, route, skip_host=True)
            for name, value in headers.items():
                if value is not None:
                    connection.putheader(name, value)
            for name, value in duplicates:
                connection.putheader(name, value)
            # Send the complete fixture together. The server can reject the headers
            # before a second write, causing Windows to reset an unread response.
            payload = bytearray()
            with patch.object(connection, "send", payload.extend):
                connection.endheaders(body)
            connection.send(payload)
            result = connection.getresponse()
            return result.status, dict(result.getheaders()), result.read()
        finally:
            connection.close()

    def test_authenticated_upload_preserves_input_and_cleans_temporary_files(self):
        before = sorted(self.root.rglob("*"))
        code, headers, body = self.request("/transcribe", recording())
        self.assertEqual(code, 200)
        result = json.loads(body)
        self.assertEqual(result["raw_text"], "Example comma unchanged.")
        self.assertTrue(result["review_required"])
        self.assertFalse(result["agentic"])
        self.assertEqual(self.adapter.body, recording())
        self.assertTrue(all(not path.exists() for path in self.adapter.paths))
        self.assertEqual(before, sorted(self.root.rglob("*")))
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertNotIn(str(self.root), body.decode())
        self.assertEqual(self.adapter.options["language"], "en")
        self.assertEqual(self.adapter.options["timestamps"], "auto")

    def test_host_origin_token_and_duplicate_headers_fail_before_inference(self):
        for change in ({"Host": "evil.invalid"}, {"Origin": "http://evil.invalid"},
                       {"Authorization": "Bearer wrong"}, {"Origin": None}):
            self.assertEqual(self.request("/transcribe", recording(), overrides=change)[0], 403)
        for header in ("Host", "Origin", "Authorization"):
            self.assertEqual(self.request("/transcribe", recording(), duplicates=((header, "extra"),))[0], 403)
        self.assertEqual(self.adapter.paths, [])

    def test_request_boundaries_and_no_interpretation_or_arbitrary_file_routes(self):
        for route in ("/execute", "/generate", "/api", "/files?path=private.txt"):
            self.assertEqual(self.request(route)[0], 404)
        self.assertEqual(self.request("/../dictation_server.py", method="GET")[0], 404)
        self.assertEqual(self.request("/transcribe", overrides={"Content-Length": str(app.MAX_AUDIO_BYTES + 1)})[0], 413)
        code, _, error = self.request(overrides={"Content-Length": "9" * 5000})
        self.assertEqual(code, 411)
        self.assertEqual(json.loads(error)["error"], "content_length_required")
        self.assertEqual(self.request(duplicates=(("Content-Length", "2"),))[0], 411)
        self.assertEqual(self.request(overrides={"Transfer-Encoding": "chunked"})[0], 400)
        self.assertEqual(self.request(overrides={"Content-Type": "text/plain"})[0], 400)
        self.assertEqual(self.request("/transcribe", b"not audio")[0], 422)
        silent = recording()[:44] + b"\x00" * (len(recording()) - 44)
        code, _, body = self.request("/transcribe", silent)
        self.assertEqual(code, 422)
        self.assertEqual(json.loads(body)["error"], "audio_is_digital_silence")
        self.assertEqual(self.adapter.paths, [])

    def test_formatting_is_explicit_and_rejects_additional_fields(self):
        text = "Example comma unchanged."
        code, _, body = self.request("/format", json.dumps({"text": text}).encode())
        self.assertEqual(code, 200)
        result = json.loads(body)
        edit = result["edits"][0]
        self.assertEqual(edit["command"], "comma")
        self.assertEqual(edit["spoken"], text[edit["start"]:edit["end"]])
        self.assertIn(",", result["text"])
        self.assertEqual(self.request("/format", b'{"text":"A","prompt":"summarise"}')[0], 422)
        self.assertEqual(self.request("/format", b'{"text":"A","text":"B"}')[0], 422)
        self.assertEqual(self.adapter.paths, [])

    def test_errors_are_content_free_and_cleanup_still_runs(self):
        for error in (ValueError("PRIVATE_CONTENT"), TranscriptionError("PRIVATE_CONTENT"),
                      TranscriptionError("transcription_timed_out")):
            self.adapter.fail = error
            code, _, body = self.request("/transcribe", recording())
            self.assertIn(code, (422, 504))
            self.assertNotIn("PRIVATE_CONTENT", body.decode())
            self.assertNotIn(str(self.root), body.decode())
            self.assertTrue(all(not path.exists() for path in self.adapter.paths))
            self.assertEqual([path.name for path in self.root.iterdir()], ["assets"])

    def test_static_assets_have_restrictive_policy_and_no_token_embedded(self):
        code, headers, body = self.request("/", method="GET")
        self.assertEqual(code, 200)
        self.assertNotIn(self.server.token.encode(), body)
        self.assertIn("Non-agentic dictation", body.decode())
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        self.assertIn("media-src blob:", headers["Content-Security-Policy"])
        self.assertEqual(headers["Cross-Origin-Resource-Policy"], "same-origin")
        self.assertNotIn("Access-Control-Allow-Origin", headers)
        self.assertEqual(self.request("/app.js", method="GET")[0], 200)
        self.assertEqual(self.request("/", method="GET", overrides={"Host": "localhost"})[0], 403)

    def test_startup_is_dns_independent_and_rejects_private_roots_in_application(self):
        with patch("socket.getfqdn", side_effect=AssertionError("DNS consulted")), \
                app.make_server(self.adapter, temp_root=self.root) as server:
            self.assertEqual(server.server_name, "127.0.0.1")
        with self.assertRaises(ValueError):
            app.make_server(self.adapter, temp_root=ROOT)
        with self.assertRaises(ValueError):
            app.make_server(self.adapter, temp_root=self.adapter.root)
        for args in ({"threads": 17}, {"timeout": 3601}, {"port": -1}):
            with self.assertRaises(ValueError):
                app.make_server(self.adapter, temp_root=self.root, **args)

    def test_cli_json_preserves_raw_output_and_never_asserts_review(self):
        audio = self.root / "selected.wav"
        audio.write_bytes(recording())
        output = self.root / "document.json"
        arguments = ["--manifest", str(self.adapter.root / "manifest.json"), "--expect-manifest", "a" * 64,
                     "--temp-root", str(self.root), "transcribe", str(audio), "--output", str(output), "--format-commands"]
        with patch.object(app, "Transcriber", return_value=self.adapter), redirect_stdout(io.StringIO()) as stdout:
            self.assertEqual(app.main(arguments), 0)
        result = json.loads(output.read_text())
        self.assertEqual(result["transcription"]["raw_text"], "Example comma unchanged.")
        self.assertFalse(result["document"]["reviewed"])
        self.assertTrue(json.loads(stdout.getvalue())["review_required"])
        self.assertNotIn("unchanged", stdout.getvalue())
        with patch.object(app, "Transcriber", return_value=self.adapter), self.assertRaises(ValueError):
            app.main(arguments)
        self.assertEqual(len(self.adapter.paths), 1)
        self.assertEqual(audio.read_bytes(), recording())

    def test_standalone_help_does_not_load_other_modules_or_models(self):
        process = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "dictate.py"), "--help"],
                                 capture_output=True, text=True, timeout=15)
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertIn("transcribe", process.stdout)
        self.assertNotIn("generate", process.stdout)
        for path in (ROOT / "dictate.py", app.WEB_ROOT.parent / "dictation_server.py"):
            source = path.read_text()
            for forbidden in ("import workbench", "import extensions", "portable.intelligence", "aegis-forge", "mcp.server"):
                self.assertNotIn(forbidden, source)

    def test_output_is_private_before_writing_and_failed_write_is_removed(self):
        audio = self.root / "selected.wav"
        audio.write_bytes(recording())
        output = self.root / "interrupted.json"
        real_fdopen = os.fdopen
        modes = []

        class InterruptedWriter:
            def __init__(self, descriptor, *args, **kwargs):
                modes.append(os.fstat(descriptor).st_mode & 0o777)
                self.file = real_fdopen(descriptor, *args, **kwargs)

            def __enter__(self):
                return self

            def write(self, value):
                self.file.write(value[:12])
                raise OSError("synthetic_write_failure")

            def __exit__(self, *args):
                self.file.close()

        args = ["--manifest", str(self.adapter.root / "manifest.json"), "--expect-manifest", "a" * 64,
                "transcribe", str(audio), "--output", str(output)]
        with patch.object(app, "Transcriber", return_value=self.adapter), \
                patch.object(app.os, "fdopen", InterruptedWriter), self.assertRaises(OSError):
            app.main(args)
        self.assertFalse(output.exists())
        if os.name != "nt":
            self.assertEqual(modes, [0o600])

    def test_packaged_temp_and_exports_cannot_mutate_runtime_inventory(self):
        package = self.root / "package"
        application = package / "application"
        application.mkdir(parents=True)
        runtime = package / "runtime"
        runtime.mkdir()
        (package / "manifest.json").write_text('{"format":"aegis-dictate-portable/1"}')
        with patch.object(app, "APP_ROOT", application):
            with self.assertRaises(ValueError):
                app.private_temp_root(runtime)
            with self.assertRaises(ValueError):
                app._output_path(package / "document.json")


if __name__ == "__main__":
    unittest.main()
