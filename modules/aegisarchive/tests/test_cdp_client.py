"""Unit tests for the stdlib-only CDP WebSocket client."""

from __future__ import annotations

import io
import socket
import struct
import sys
import unittest
from pathlib import Path

MODULE_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MODULE_ROOT / "cli"))

import cdp_client  # noqa: E402


class _FakeSock:
    def __init__(self, data: bytes) -> None:
        self._buf = io.BytesIO(data)

    def recv(self, n: int) -> bytes:
        return self._buf.read(n)


class CDPClientTests(unittest.TestCase):
    def test_encode_ws_text_frame_short_and_extended(self) -> None:
        mask = b"\x01\x02\x03\x04"
        frame = cdp_client._encode_ws_text_frame("hello", mask_key=mask)
        self.assertEqual(frame[0], 0x81)
        self.assertEqual(frame[1], 0x80 | 5)
        self.assertEqual(frame[2:6], mask)
        unmasked = bytes(b ^ mask[i % 4] for i, b in enumerate(frame[6:]))
        self.assertEqual(unmasked, b"hello")

        big = "a" * 200
        big_frame = cdp_client._encode_ws_text_frame(big, mask_key=mask)
        self.assertEqual(big_frame[1], 0x80 | 126)
        (ext_len,) = struct.unpack("!H", big_frame[2:4])
        self.assertEqual(ext_len, 200)

    def test_read_ws_frame_unmasked(self) -> None:
        raw = bytes([0x81, 4]) + b"pong"
        opcode, payload = cdp_client._read_ws_frame(_FakeSock(raw))  # type: ignore[arg-type]
        self.assertEqual(opcode, 0x1)
        self.assertEqual(payload, b"pong")

    def test_cdp_client_rejects_non_ws_url(self) -> None:
        with self.assertRaises(ValueError):
            cdp_client.CDPClient("https://example.local/devtools")

    def test_cdp_client_rejects_non_loopback_host_by_default(self) -> None:
        with self.assertRaises(ValueError):
            cdp_client.CDPClient("ws://10.0.0.5:9222/devtools/page/1")

    def test_encode_pong_frame_uses_opcode_0xA(self) -> None:
        frame = cdp_client._encode_ws_frame(0xA, b"hi", mask_key=b"\x00\x00\x00\x00")
        self.assertEqual(frame[0], 0x8A)

    def test_call_fails_loudly_on_javascript_dialog_event(self) -> None:
        import json

        event = json.dumps(
            {
                "method": "Page.javascriptDialogOpening",
                "params": {"message": "Failed to open document, You don't have access to this document."},
            }
        ).encode("utf-8")
        header = bytes([0x81, len(event)]) if len(event) < 126 else bytes([0x81, 126]) + struct.pack("!H", len(event))
        frame = header + event

        class _SendableFakeSock(_FakeSock):
            def sendall(self, _: bytes) -> None:
                return None

        client = cdp_client.CDPClient("ws://127.0.0.1:9222/devtools/page/1")
        client._sock = _SendableFakeSock(frame)  # type: ignore[assignment]
        with self.assertRaisesRegex(RuntimeError, "modal dialog blocked CDP execution"):
            client.call("Runtime.evaluate", {"expression": "location.href"})

    def test_default_transport_is_cdp_with_pacing(self) -> None:
        import qlik_export_runner

        cfg = qlik_export_runner.validate_job_config(
            {
                "dataset_id": "demo",
                "backend": "qlikview",
                "source_url": "https://qlikview.intranet.local/QvAJAXZfc/opendoc.htm?document=Ops%2FDemo.qvw",
                "sealed_dir": "sealed",
                "receipt_log": "runs.jsonl",
            }
        )
        self.assertEqual(cfg["transport"], "cdp")
        self.assertGreaterEqual(cfg["pace_ms"], 1000)


if __name__ == "__main__":
    unittest.main()
