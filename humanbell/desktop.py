"""Private, line-framed stdio for the native desktop. No browser or listening port.

The GUI launches this process with redirected handles. These operations belong to
the human surface, never to the agent's CLI / MCP tool schemas.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import sqlite3
import sys
from typing import TextIO

from . import projects
from .core import PULSE_SECONDS, Problem, Store, encode


def desktop_seen(store: Store | None) -> bool:
    if store is None:
        return False
    with store._transaction() as db:
        row = db.execute("SELECT value FROM session WHERE key='desktop'").fetchone()
        return row is not None and 0 <= store.clock() - row[0] < PULSE_SECONDS


def timeline(p: dict) -> dict:
    """Expose enough of the project to navigate without duplicating every full reply."""
    fields = ("id", "title", "owner", "state", "call_id", "output", "after", "phase")
    return {
        "id": p["id"],
        "name": p["name"],
        "goal": p["goal"],
        "status": p["status"],
        "updated_at": p["updated_at"],
        "steps": [{key: node.get(key) for key in fields} for node in p["steps"]],
    }


def pocket_code(content: str) -> list[str]:
    """Encode a plain offline note, never an address, session URL, reply or identifier."""
    try:
        import qrcode
    except ImportError:
        return []
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=1, border=4)
    qr.add_data("HumanBell\n" + content)
    qr.make(fit=True)
    return ["".join("1" if bit else "0" for bit in row) for row in qr.get_matrix()]


class Desktop:
    def __init__(self, store: Store):
        self.store = store
        self.last: float | None = None
        self.codes: dict[str, list[str]] = {}
        self.cached_tag = ""
        self.cached: dict | None = None
        # A persistent read-only observer notices other connections' writes.
        self.watcher = sqlite3.connect(store.path, timeout=2)
        self.version = -1
        self.recheck = 0.0

    def pulse(self) -> None:
        now = self.store.clock()
        if self.last is not None and 0 <= now - self.last < 5:
            return
        with self.store._transaction() as db:
            db.executemany(
                "INSERT OR REPLACE INTO session VALUES (?,?)",
                [("desktop", now), ("pulse", now)],
            )
        self.last = now

    def close(self) -> None:
        self.watcher.close()
        with contextlib.suppress(sqlite3.Error), self.store._transaction() as db:
            db.execute(
                "DELETE FROM session WHERE key IN ('pulse','desktop') AND value=?", (self.last,)
            )

    def view(self, since: str = "") -> dict:
        self.pulse()
        now = self.store.clock()
        version = self.watcher.execute("PRAGMA data_version").fetchone()[0]
        if version != self.version or now >= self.recheck or self.cached is None:
            data = self.store.snapshot()
            calls = data["calls"]
            keep = {}
            for call in calls:
                if call.get("pocket") and call["status"] in ("offered", "started"):
                    cid = call["id"]
                    keep[cid] = (
                        self.codes[cid] if cid in self.codes else pocket_code(call["pocket"])
                    )
                    call["pocket_code"] = keep[cid]
            self.codes = keep
            plans = [timeline(p) for p in projects.overview(self.store)]
            self.cached = {"calls": calls, "projects": plans}
            self.cached_tag = hashlib.sha256(encode(self.cached).encode()).hexdigest()[:32]
            self.version = version
            wake_times = [
                t
                for c in calls
                if c["status"] in ("offered", "started", "snoozed")
                for t in (c["snoozed_until"], c["expires_at"])
                if t
            ]
            self.recheck = min(now + 10, *wake_times) if wake_times else now + 10
        if self.cached_tag == since:
            return {"ok": True, "same": True}
        return {"ok": True, "now": now, "tag": self.cached_tag, **self.cached}

    def dispatch(self, request: dict) -> dict:
        if not isinstance(request, dict):
            raise Problem("Expected an object.")
        op = request.get("op")
        if op == "sync":
            return self.view(request.get("since", ""))
        if op == "act":
            value = request.get("value", "")
            if isinstance(value, str):
                value = value.replace("\r\n", "\n").replace("\r", "\n")
            self.store.act(
                request.get("id"),
                request.get("revision"),
                request.get("event"),
                value,
                request.get("minutes", 10),
            )
        elif op == "cancel_project":
            projects.cancel(self.store, request.get("id"))
        elif op == "forget_project":
            projects.forget(self.store, request.get("id"))
        else:
            raise Problem("Unknown desktop message.")
        self.cached = None
        return self.view()


def run(store: Store, reader: TextIO | None = None, writer: TextIO | None = None) -> None:
    reader = reader or sys.stdin
    writer = writer or sys.stdout
    if hasattr(reader, "reconfigure"):
        reader.reconfigure(encoding="utf-8")
    host = Desktop(store)
    try:
        while line := reader.readline(131073):
            if len(line) > 131072:
                break
            try:
                response = host.dispatch(json.loads(line.lstrip("\ufeff")))
            except Problem as exc:
                response = {"ok": False, "error": exc.code}
            except sqlite3.Error:
                response = {"ok": False, "error": "storage"}
            except (TypeError, ValueError, RecursionError):
                response = {"ok": False, "error": "invalid"}
            print(encode(response), file=writer, flush=True)
    except (BrokenPipeError, OSError):
        pass
    finally:
        host.close()
