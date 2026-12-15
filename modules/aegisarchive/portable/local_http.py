"""Shared, DNS-independent loopback HTTP guards for attended local interfaces."""
import hmac
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import secrets
from socketserver import TCPServer


class LoopbackServer(HTTPServer):
    def server_bind(self):
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def handle_error(self, request, client_address):
        # Request bodies and provider exceptions can contain private content.
        pass


class LocalHandler(BaseHTTPRequestHandler):
    content_security_policy = (
        "default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; "
        "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
    )
    permissions_policy = "camera=(), microphone=(), geolocation=()"

    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def log_message(self, *args):
        pass

    def send_data(self, code, body, kind):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", self.content_security_policy)
        self.send_header("Permissions-Policy", self.permissions_policy)
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def json_response(self, code, value):
        self.send_data(code, json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8"),
                       "application/json; charset=utf-8")

    def host_ok(self):
        return self.headers.get_all("Host") == [self.server.host]

    def authorized(self):
        authorization = self.headers.get_all("Authorization", [])
        return (self.host_ok() and self.headers.get_all("Origin") == ["http://" + self.server.host]
                and len(authorization) == 1
                and hmac.compare_digest(authorization[0].encode("utf-8"),
                                        ("Bearer " + self.server.token).encode("ascii")))


def new_server(handler, port=0):
    if type(port) is not int or not 0 <= port <= 65535:
        raise ValueError("invalid_port")
    server = LoopbackServer(("127.0.0.1", port), handler)
    server.token = secrets.token_urlsafe(32)
    server.host = "127.0.0.1:" + str(server.server_port)
    return server
