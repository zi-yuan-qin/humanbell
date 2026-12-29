"""Private single-user inbox. No outgoing requests and no control of the host computer."""

from __future__ import annotations

import contextlib
import json
import secrets
import sqlite3
import sys
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from urllib.parse import urlsplit

from .core import Problem, Store, encode

ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/bell.svg": ("bell.svg", "image/svg+xml"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/model.js": ("model.js", "text/javascript; charset=utf-8"),
    "/mascot.webp": ("mascot.webp", "image/webp"),
    "/off.webp": ("off.webp", "image/webp"),
    "/on.webp": ("on.webp", "image/webp"),
    "/ding.wav": ("ding.wav", "audio/wav"),
}
ERROR_CODES = {"invalid": 400, "missing": 404, "too_late": 422}


class Inbox(ThreadingHTTPServer):
    """A random token per server. It is never sent as part of an HTTP path."""

    daemon_threads = True
    allow_reuse_address = False
    request_queue_size = 24

    def __init__(self, store: Store, port: int = 0):
        self.store = store
        self.token = secrets.token_urlsafe(32)
        self.assets = {
            url: (files("humanbell").joinpath("web", name).read_bytes(), content_type)
            for url, (name, content_type) in ASSETS.items()
        }
        super().__init__(("127.0.0.1", port), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.url = f"http://{self.host}"
        self.link = f"{self.url}/#{self.token}"


class Handler(BaseHTTPRequestHandler):
    server: Inbox
    server_version = "HumanBell"
    sys_version = ""

    def setup(self) -> None:
        super().setup()
        self.connection.settimeout(8)

    def log_message(self, fmt: str, *args: object) -> None:
        # Never log arbitrary paths, actions, credentials or replies.
        return

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
            "connect-src 'self'; media-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
        )
        self.end_headers()
        with contextlib.suppress(ConnectionError, TimeoutError):
            self.wfile.write(body)

    def _json(self, status: int, data: object) -> None:
        self._send(status, encode(data).encode(), "application/json; charset=utf-8")

    def _origin_ok(self, *, write: bool = False) -> bool:
        origin = self.headers.get("Origin")
        return (
            self.headers.get_all("Host") == [self.server.host]
            and len(self.headers.get_all("Origin", [])) <= 1
            and (origin == self.server.url or (not write and origin is None))
            and self.headers.get("Sec-Fetch-Site") in (None, "none", "same-origin")
        )

    def _authorized(self) -> bool:
        provided = self.headers.get("Authorization", "")
        return provided.isascii() and secrets.compare_digest(
            provided, "Bearer " + self.server.token
        )

    def _inbox(self) -> None:
        """Hold one authenticated request, so background tabs need no fast JS timer."""
        since = self.headers.get("X-HumanBell-Since")
        deadline = time.monotonic() + 10
        snapshot = self.server.store.snapshot(pulse=True)
        if since is not None:
            while True:
                state = "|".join(f"{c['id']}.{c['revision']}" for c in snapshot["calls"])
                if state != since:
                    break
                if time.monotonic() >= deadline:
                    snapshot = {"unchanged": True, "now": snapshot["now"]}
                    break
                time.sleep(0.75)
                snapshot = self.server.store.snapshot()
        self._json(200, snapshot)

    def do_GET(self) -> None:
        # A first navigation may arrive from chat, but no data can be read without the token.
        if self.headers.get_all("Host") != [self.server.host]:
            self._json(403, {"error": "host"})
            return
        try:
            path = urlsplit(self.path).path
        except ValueError:
            self._json(400, {"error": "path"})
            return
        if path in self.server.assets:
            self._send(200, *self.server.assets[path])
        elif path == "/api/inbox":
            if not self._origin_ok() or not self._authorized():
                self._json(403, {"error": "unauthorized"})
                return
            try:
                self._inbox()
            except sqlite3.Error:
                self._json(503, {"error": "database"})
        else:
            self._json(404, {"error": "missing"})

    def _reject_post(self, status: int, code: str) -> None:
        # An early close with unread bytes can discard the error response on Windows.
        # Send the decision first. Discard at most one small, bounded body, without
        # interpreting or keeping it. These HTTP/1.0 connections are never reused.
        self.close_connection = True
        self._json(status, {"error": code})
        if self.headers.get("Transfer-Encoding"):
            return
        with contextlib.suppress(OSError, ValueError):
            length = int(self.headers.get("Content-Length", "0"))
            if 0 < length <= 65536:
                self.connection.settimeout(0.1)
                self.rfile.read(length)

    def do_POST(self) -> None:
        if not self._origin_ok(write=True) or not self._authorized():
            self._reject_post(403, "unauthorized")
            return
        if self.path not in ("/api/act", "/api/clear"):
            self._reject_post(404, "missing")
            return
        if self.headers.get_content_type() != "application/json" or self.headers.get(
            "Transfer-Encoding"
        ):
            self._reject_post(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "format")
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 32768:
                self._reject_post(413, "size")
                return
            raw = self.rfile.read(length)
            if len(raw) != length:
                raise Problem("Incomplete body.")
            args = json.loads(raw.decode("utf-8"))
            if not isinstance(args, dict):
                raise Problem("Expected an object.")
            if self.path == "/api/clear":
                if args != {"confirm": "clear-history"}:
                    raise Problem("Confirmation required.")
                result = {"removed": self.server.store.clear_history()}
            else:
                allowed = {"id", "revision", "event", "value", "minutes"}
                if not {"id", "revision", "event"} <= args.keys() <= allowed:
                    raise Problem("Invalid arguments.")
                result = self.server.store.act(
                    args["id"],
                    args["revision"],
                    args["event"],
                    args.get("value", ""),
                    args.get("minutes", 10),
                )
            self._json(200, result)
        except Problem as exc:
            self._json(ERROR_CODES.get(exc.code, 409), {"error": exc.code, "message": str(exc)})
        except (ValueError, TypeError, RecursionError):
            self._json(400, {"error": "invalid"})
        except sqlite3.Error:
            self._json(503, {"error": "database"})


def serve(store: Store, port: int, open_tab: bool) -> None:
    with Inbox(store, port) as server:
        print(f"\n  HumanBell  ·  本机收件箱 / Private inbox\n\n  {server.link}\n", flush=True)
        print("  请勿分享链接。保持此窗口开启，按 Ctrl+C 停止。")
        print("  Keep this link private. Ctrl+C stops the inbox.\n", flush=True)
        if open_tab:
            import webbrowser

            try:
                if not webbrowser.open(server.link):
                    print("Open the link above in your browser.", file=sys.stderr)
            except (OSError, webbrowser.Error):
                print("Open the link above in your browser.", file=sys.stderr)
        with contextlib.suppress(KeyboardInterrupt):
            server.serve_forever()
