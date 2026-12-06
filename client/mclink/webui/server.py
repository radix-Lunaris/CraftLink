"""Small, locked-down HTTP server for the local CraftLink Web UI.

Only loopback is supported. Every API request needs the random per-process
capability token, a valid local Host header and (when supplied) a same-origin
Origin header. Static files are an explicit allowlist; there is no general
filesystem mapping and no cookie-based authentication.
"""

from __future__ import annotations

import json
import secrets
import threading
import time
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse


ASSETS = Path(__file__).resolve().parent / "assets"
CLIENT_ASSETS = Path(__file__).resolve().parents[1] / "assets"
MAX_BODY = 64 * 1024


class ApiError(Exception):
    """An expected error that is safe to return to the local browser."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = int(status)
        self.code = code
        self.message = message


class WebUIServer:
    def __init__(self, bridge, host: str = "127.0.0.1", port: int = 0):
        if host not in ("127.0.0.1", "localhost"):
            raise ValueError("CraftLink Web UI may only bind to loopback")

        self.bridge = bridge
        self.host = host
        self.token = secrets.token_urlsafe(32)
        self._started_at = time.monotonic()
        handler = self._handler_class()
        self.httpd = ThreadingHTTPServer((host, int(port)), handler)
        self.httpd.daemon_threads = True
        self.httpd.allow_reuse_address = True
        self.port = int(self.httpd.server_address[1])
        self.base_url = f"http://{host}:{self.port}"
        self._thread = threading.Thread(
            target=self.httpd.serve_forever,
            name="craftlink-webui",
            daemon=True,
        )
        self._closed = False

    def _handler_class(self):
        owner = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.0"
            server_version = "CraftLinkLocal/1.0"

            def log_message(self, _format, *args):
                # Never log a startup URL containing the capability token.
                return

            def _headers(self, status: int, content_type: str, length: int,
                         cache: str = "no-store", extra=None):
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(length))
                self.send_header("Cache-Control", cache)
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("X-Frame-Options", "DENY")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header(
                    "Content-Security-Policy",
                    "default-src 'self'; script-src 'self'; style-src 'self'; "
                    "img-src 'self' data:; connect-src 'self'; font-src 'self'; "
                    "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
                    "form-action 'self'",
                )
                for key, value in (extra or {}).items():
                    self.send_header(key, value)
                self.end_headers()

            def _bytes(self, status: int, body: bytes, content_type: str,
                       cache: str = "no-store", extra=None):
                self._headers(status, content_type, len(body), cache, extra)
                if self.command != "HEAD":
                    self.wfile.write(body)

            def _json(self, status: int, payload):
                body = json.dumps(
                    payload, ensure_ascii=False, separators=(",", ":"),
                ).encode("utf-8")
                self._bytes(status, body, "application/json; charset=utf-8")

            def _valid_host(self) -> bool:
                host_header = str(self.headers.get("Host", ""))
                hostname = host_header.rsplit(":", 1)[0].strip("[]").lower()
                return hostname in ("127.0.0.1", "localhost")

            def _authorized(self) -> bool:
                if not self._valid_host():
                    return False
                supplied = str(self.headers.get("X-CraftLink-Token", ""))
                if not supplied or not secrets.compare_digest(supplied, owner.token):
                    return False
                origin = str(self.headers.get("Origin", ""))
                if origin:
                    parsed = urlparse(origin)
                    if parsed.scheme != "http" or parsed.hostname not in ("127.0.0.1", "localhost"):
                        return False
                    if parsed.port not in (None, owner.port):
                        return False
                if self.headers.get("Sec-Fetch-Site", "") == "cross-site":
                    return False
                return True

            def _require_api(self) -> bool:
                if self._authorized():
                    return True
                self._json(HTTPStatus.UNAUTHORIZED, {
                    "ok": False,
                    "code": "unauthorized",
                    "error": "CraftLink local session is not authorized",
                })
                return False

            def _static(self, filename: str, content_type: str, source: Path):
                # Exact allowlist lookup happens before this method. Resolve and
                # check again so future edits cannot accidentally expose a file.
                roots = (ASSETS.resolve(), CLIENT_ASSETS.resolve())
                resolved = source.resolve()
                if not any(resolved.is_relative_to(root) for root in roots) or not resolved.is_file():
                    self._json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "not found"})
                    return
                self._bytes(
                    HTTPStatus.OK,
                    resolved.read_bytes(),
                    content_type,
                    cache="no-cache",
                )

            def do_HEAD(self):
                self.do_GET()

            def do_GET(self):
                path = urlparse(self.path).path
                if path in ("/", "/index.html"):
                    self._static("index.html", "text/html; charset=utf-8", ASSETS / "index.html")
                    return
                if path == "/assets/app.js":
                    self._static("app.js", "text/javascript; charset=utf-8", ASSETS / "app.js")
                    return
                if path == "/assets/style.css":
                    self._static("style.css", "text/css; charset=utf-8", ASSETS / "style.css")
                    return
                if path == "/favicon.ico":
                    self._static("app.ico", "image/x-icon", CLIENT_ASSETS / "app.ico")
                    return
                if not self._require_api():
                    return
                if path == "/api/state":
                    query = parse_qs(urlparse(self.path).query)
                    include_logs = query.get("logs", [""])[0] == "1"
                    self._json(HTTPStatus.OK, owner.bridge.snapshot(include_logs=include_logs))
                    return
                if path == "/api/logs/download":
                    body, filename = owner.bridge.log_download()
                    self._bytes(
                        HTTPStatus.OK,
                        body,
                        "text/plain; charset=utf-8",
                        extra={"Content-Disposition": f'attachment; filename="{filename}"'},
                    )
                    return
                self._json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "not found"})

            def do_POST(self):
                if not self._require_api():
                    return
                path = urlparse(self.path).path
                if path not in ("/api/action", "/api/shutdown"):
                    self._json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "not found"})
                    return
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                except ValueError:
                    length = 0
                if length <= 0 or length > MAX_BODY:
                    self._json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {
                        "ok": False, "error": "invalid request body size",
                    })
                    return
                content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip()
                if content_type != "application/json":
                    self._json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {
                        "ok": False, "error": "application/json is required",
                    })
                    return
                try:
                    payload = json.loads(self.rfile.read(length).decode("utf-8"))
                    if not isinstance(payload, dict):
                        raise ValueError("JSON object required")
                except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
                    self._json(HTTPStatus.BAD_REQUEST, {
                        "ok": False, "error": f"invalid JSON: {exc}",
                    })
                    return

                try:
                    if path == "/api/shutdown":
                        self._json(HTTPStatus.OK, {"ok": True, "closing": True})
                        threading.Thread(target=owner.bridge.shutdown, daemon=True).start()
                        return
                    result = owner.bridge.action(payload)
                    self._json(HTTPStatus.OK, result)
                except ApiError as exc:
                    self._json(exc.status, {
                        "ok": False,
                        "code": exc.code,
                        "error": exc.message,
                        "message": exc.message,
                    })
                except Exception as exc:  # noqa: BLE001 - HTTP boundary
                    owner.bridge.report_error("web action failed", exc)
                    self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {
                        "ok": False,
                        "code": "internal_error",
                        "error": "The local action failed; see the CraftLink log.",
                    })

        return Handler

    def start(self, open_browser: bool = True):
        self._thread.start()
        if open_browser:
            # Give the listening thread a short head start. The token is removed
            # from the address bar by app.js immediately after it is read.
            threading.Timer(
                0.25,
                lambda: webbrowser.open(f"{self.base_url}/?token={self.token}"),
            ).start()

    def close(self):
        if self._closed:
            return
        self._closed = True
        self.httpd.shutdown()
        self.httpd.server_close()
        if self._thread.is_alive():
            self._thread.join(timeout=3)

    @property
    def startup_url(self) -> str:
        return f"{self.base_url}/?token={self.token}"
