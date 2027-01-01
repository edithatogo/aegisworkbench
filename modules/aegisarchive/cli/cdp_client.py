#!/usr/bin/env python3
"""Minimal stdlib-only Chrome DevTools Protocol (CDP) client for AegisArchive.

Speaks RFC 6455 WebSocket directly over localhost to an already-installed
Chromium/Edge browser launched with ``--remote-debugging-port``. Requires zero
third-party packages so it runs cleanly inside portable embeddable Python.
"""

from __future__ import annotations

import base64
import json
import os
import socket
import struct
import time
import urllib.request
from typing import Any
from urllib.parse import urlparse


_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def _encode_ws_frame(opcode: int, payload: bytes, mask_key: bytes | None = None) -> bytes:
    """Encode a client-to-server masked RFC 6455 frame."""
    mask = mask_key if mask_key is not None else os.urandom(4)
    if len(mask) != 4:
        raise ValueError("WebSocket mask key must be exactly 4 bytes")
    length = len(payload)
    header = bytearray([0x80 | (opcode & 0x0F)])
    if length < 126:
        header.append(0x80 | length)
    elif length < 65536:
        header.append(0x80 | 126)
        header.extend(struct.pack("!H", length))
    else:
        header.append(0x80 | 127)
        header.extend(struct.pack("!Q", length))
    header.extend(mask)
    masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
    return bytes(header) + masked


def _encode_ws_text_frame(payload: str, mask_key: bytes | None = None) -> bytes:
    """Encode a client-to-server masked RFC 6455 text frame."""
    return _encode_ws_frame(0x1, payload.encode("utf-8"), mask_key=mask_key)


def _recv_exact(sock: socket.socket, count: int) -> bytes:
    buf = bytearray()
    while len(buf) < count:
        chunk = sock.recv(count - len(buf))
        if not chunk:
            raise ConnectionError("WebSocket connection closed unexpectedly")
        buf.extend(chunk)
    return bytes(buf)


def _read_ws_frame(sock: socket.socket) -> tuple[int, bytes]:
    """Read a single RFC 6455 frame and return ``(opcode, payload_bytes)``."""
    b1, b2 = _recv_exact(sock, 2)
    opcode = b1 & 0x0F
    masked = bool(b2 & 0x80)
    length = b2 & 0x7F
    if length == 126:
        (length,) = struct.unpack("!H", _recv_exact(sock, 2))
    elif length == 127:
        (length,) = struct.unpack("!Q", _recv_exact(sock, 8))
    mask = _recv_exact(sock, 4) if masked else b""
    payload = _recv_exact(sock, length)
    if masked:
        payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
    return opcode, payload


def list_targets(debug_port: int = 9222, host: str = "127.0.0.1", timeout: float = 5.0) -> list[dict[str, Any]]:
    """Fetch open CDP targets from ``http://<host>:<port>/json/list``."""
    url = f"http://{host}:{debug_port}/json/list"
    with urllib.request.urlopen(url, timeout=timeout) as resp:  # nosec B310
        return json.loads(resp.read().decode("utf-8"))


def find_page_ws_url(
    debug_port: int = 9222,
    host: str = "127.0.0.1",
    *,
    timeout: float = 5.0,
) -> str:
    """Return the WebSocket debugger URL for the first ``page`` target."""
    targets = list_targets(debug_port=debug_port, host=host, timeout=timeout)
    for target in targets:
        if target.get("type") == "page" and target.get("webSocketDebuggerUrl"):
            return str(target["webSocketDebuggerUrl"])
    raise RuntimeError(f"No attachable CDP page target found on {host}:{debug_port}")


class CDPClient:
    """Synchronous stdlib CDP client for a single browser page target."""

    def __init__(self, ws_url: str, *, timeout: float = 30.0, allow_remote: bool = False) -> None:
        parsed = urlparse(ws_url)
        if parsed.scheme != "ws":
            raise ValueError(f"Only loopback WebSocket CDP URLs are supported, got {parsed.scheme!r}")
        host = (parsed.hostname or "127.0.0.1").lower()
        if not allow_remote and host not in _LOOPBACK_HOSTS:
            raise ValueError(f"Refusing non-loopback CDP host {host!r} without allow_remote=True")
        self._host = host
        self._port = parsed.port or 9222
        self._path = parsed.path + (f"?{parsed.query}" if parsed.query else "")
        self._timeout = timeout
        self._sock: socket.socket | None = None
        self._next_id = 1

    def connect(self) -> None:
        sock = socket.create_connection((self._host, self._port), timeout=self._timeout)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = (
            f"GET {self._path} HTTP/1.1\r\n"
            f"Host: {self._host}:{self._port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        )
        sock.sendall(req.encode("ascii"))
        head = bytearray()
        while b"\r\n\r\n" not in head:
            chunk = sock.recv(4096)
            if not chunk:
                sock.close()
                raise ConnectionError("CDP WebSocket handshake closed")
            head.extend(chunk)
        if b"101 " not in bytes(head).split(b"\r\n", 1)[0]:
            sock.close()
            raise ConnectionError(f"CDP WebSocket handshake rejected: {bytes(head[:80])!r}")
        self._sock = sock

    def close(self) -> None:
        if self._sock is not None:
            try:
                self._sock.close()
            finally:
                self._sock = None

    def __enter__(self) -> CDPClient:
        self.connect()
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def call(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """Send a CDP command and wait for its matching response."""
        if self._sock is None:
            raise RuntimeError("CDPClient is not connected")
        cmd_id = self._next_id
        self._next_id += 1
        msg = json.dumps({"id": cmd_id, "method": method, "params": params or {}})
        self._sock.sendall(_encode_ws_text_frame(msg))
        while True:
            opcode, payload = _read_ws_frame(self._sock)
            if opcode == 0x8:
                raise ConnectionError("CDP WebSocket closed by browser")
            if opcode == 0x9:  # ping -> pong (RFC 6455 opcode 0xA)
                self._sock.sendall(_encode_ws_frame(0xA, payload))
                continue
            if opcode != 0x1:
                continue
            data = json.loads(payload.decode("utf-8"))
            if data.get("method") == "Page.javascriptDialogOpening":
                dialog_msg = str((data.get("params") or {}).get("message") or "").strip()
                raise RuntimeError(
                    f"Browser modal dialog blocked CDP execution (check session login): {dialog_msg!r}"
                )
            if data.get("id") == cmd_id:
                if "error" in data:
                    raise RuntimeError(f"CDP {method} error: {data['error']}")
                return data.get("result") or {}

    def navigate(self, url: str, *, settle_s: float = 4.0) -> None:
        self.call("Page.enable")
        self.call("Page.navigate", {"url": url})
        time.sleep(settle_s)

    def eval_js(self, expression: str, *, await_promise: bool = False) -> Any:
        result = self.call(
            "Runtime.evaluate",
            {"expression": expression, "returnByValue": True, "awaitPromise": await_promise},
        )
        exc = result.get("exceptionDetails")
        if exc:
            detail = (exc.get("exception") or {}).get("description") or exc.get("text") or str(exc)
            raise RuntimeError(f"JS evaluation error: {detail}")
        return (result.get("result") or {}).get("value")

    def set_download_dir(self, download_dir: str) -> None:
        self.call("Browser.setDownloadBehavior", {"behavior": "allow", "downloadPath": download_dir})

    def click_at(self, x: float, y: float, *, button: str = "left") -> None:
        """Dispatch real mouse events so Ajax handlers that ignore synthetic .click() fire."""
        base = {"x": float(x), "y": float(y), "button": button, "clickCount": 1}
        self.call("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": float(x), "y": float(y)})
        self.call("Input.dispatchMouseEvent", {"type": "mousePressed", **base})
        self.call("Input.dispatchMouseEvent", {"type": "mouseReleased", **base})

    def insert_text(self, text: str) -> None:
        self.call("Input.insertText", {"text": text})

    def press_enter(self) -> None:
        self._press_key("Enter", "Enter", 13)

    def press_escape(self) -> None:
        self._press_key("Escape", "Escape", 27)

    def _press_key(self, key: str, code: str, vk: int) -> None:
        for ev_type in ("keyDown", "keyUp"):
            self.call(
                "Input.dispatchKeyEvent",
                {
                    "type": ev_type,
                    "key": key,
                    "code": code,
                    "windowsVirtualKeyCode": vk,
                    "nativeVirtualKeyCode": vk,
                },
            )
