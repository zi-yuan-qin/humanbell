"""The handoff state machine. All writes run under the same SQLite transaction."""

from __future__ import annotations

import json
import os
import secrets
import sqlite3
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from . import activities, projects

ACTIVE = ("offered", "started", "snoozed")
TERMINAL = ("replied", "declined", "blocked", "cancelled", "expired")
CAPACITY = 8
RETENTION_DAYS = 30
PULSE_SECONDS = 18
Call = dict[str, Any]


class Problem(ValueError):
    """An error safe to show to a client."""

    def __init__(self, message: str, code: str = "invalid"):
        super().__init__(message)
        self.code = code


def home() -> Path:
    if value := os.environ.get("HUMANBELL_HOME"):
        return Path(value).expanduser().resolve()
    if sys.platform == "win32":
        return Path(os.getenv("LOCALAPPDATA", Path.home() / "AppData/Local")) / "HumanBell"
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/HumanBell"
    return Path(os.getenv("XDG_DATA_HOME", Path.home() / ".local/share")) / "humanbell"


def text(value: Any, field: str, limit: int, *, required: bool = True) -> str:
    if not isinstance(value, str):
        raise Problem(f"{field} must be text.")
    value = value.strip().replace("\r\n", "\n")
    if required and not value:
        raise Problem(f"{field} is required.")
    if len(value) > limit:
        raise Problem(f"{field} must be at most {limit} characters.")
    if any((ord(c) < 32 and c not in "\n\t") or 0xD800 <= ord(c) <= 0xDFFF for c in value):
        raise Problem(f"{field} contains invalid characters.")
    return value


def number(value: Any, field: str, low: int, high: int) -> int:
    if type(value) is not int or not low <= value <= high:
        raise Problem(f"{field} must be an integer between {low} and {high}.")
    return value


def choices(values: list[str] | None) -> list[str]:
    if values is None:
        return []
    if not isinstance(values, list) or len(values) > 5:
        raise Problem("Provide up to five choices.")
    result = [text(v, "choice", 70) for v in values]
    if len(set(result)) != len(result):
        raise Problem("Choices must be distinct.")
    return result


def encode(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def current_step(call: Call) -> Call:
    return call["tiny"] if call["mode"] == "tiny" else call["step"]


def public_result(call: Call) -> Call:
    """Return a compact result. Keep user input separate from operational instructions."""
    keys = ("id", "status", "mode", "revision", "expires_at", "snoozed_until", "receipt")
    return {
        **{k: call[k] for k in keys},
        **{k: call.get(k, "") for k in ("project_id", "project_name", "step_id", "context")},
        "step": current_step(call),
        "human_reply": call["reply"],
        **activities.public(call),
        "read_by_agent_at": call.get("read_by_agent_at"),
        "terminal": call["status"] in TERMINAL,
    }


class Store:
    def __init__(self, directory: Path | None = None, clock: Callable[[], float] = time.time):
        directory = directory or home()
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path = directory / "inbox.sqlite3"
        self.clock = clock
        with self._transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS calls (
                sequence INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, request_key TEXT UNIQUE,
                spec TEXT NOT NULL, status TEXT NOT NULL, updated REAL NOT NULL, data TEXT NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS session (
                key TEXT PRIMARY KEY, value REAL NOT NULL
            )""")
            projects._initialize(db)
            self._cleanup(db)
        if os.name == "posix":
            self.path.chmod(0o600)

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=5)
        try:
            db.execute("BEGIN IMMEDIATE")
            with db:
                yield db
        finally:
            db.close()

    def _save(self, db: sqlite3.Connection, call: Call, status: str) -> Call:
        call.update(status=status, revision=call["revision"] + 1, updated_at=self.clock())
        if activities.is_task(call) and status in TERMINAL:
            call["question_id"] = None
            call["phase"] = (
                ("returned" if call["receipt"] else "delivered") if status == "replied" else status
            )
        if status != "snoozed":
            call["snoozed_until"] = None
        db.execute(
            "UPDATE calls SET status=?, updated=?, data=? WHERE id=?",
            (status, call["updated_at"], encode(call), call["id"]),
        )
        if call.get("project_id"):
            projects._changed(db, call)
        return call

    def _refresh(self, db: sqlite3.Connection, call: Call) -> Call:
        if call["status"] in ACTIVE:
            if self.clock() >= call["expires_at"]:
                self._save(db, call, "expired")
            elif call["status"] == "snoozed" and self.clock() >= call["snoozed_until"]:
                self._save(
                    db,
                    call,
                    "started"
                    if activities.is_task(call) and call["started_at"] is not None
                    else "offered",
                )
        return call

    def _cleanup(self, db: sqlite3.Connection) -> None:
        cutoff = self.clock() - RETENTION_DAYS * 86400
        projects._cleanup(db, cutoff)
        self._remove_calls(db, before=cutoff)

    def _remove_calls(
        self, db: sqlite3.Connection, *, before: float | None = None, call_id: str | None = None
    ) -> int:
        """Erasing a reply can turn an active project's pending handoff into a gap."""
        where = "status NOT IN (?,?,?)"
        args: tuple = ACTIVE
        if before is not None:
            where += " AND updated < ?"
            args += (before,)
        if call_id is not None:
            where += " AND id=?"
            args += (call_id,)
        if not db.execute(f"SELECT 1 FROM calls WHERE {where} LIMIT 1", args).fetchone():
            return 0
        db.execute(
            "UPDATE projects SET updated=? WHERE status='active' AND id IN "
            "(SELECT project_id FROM project_steps WHERE call_id IN "
            f"(SELECT id FROM calls WHERE {where}))",
            (self.clock(), *args),
        )
        return db.execute(f"DELETE FROM calls WHERE {where}", args).rowcount

    def _open(self, db: sqlite3.Connection) -> list[Call]:
        rows = db.execute(
            "SELECT data FROM calls WHERE status IN (?,?,?) ORDER BY sequence", ACTIVE
        ).fetchall()
        items = [self._refresh(db, json.loads(row[0])) for row in rows]
        return [call for call in items if call["status"] in ACTIVE]

    def _get(self, db: sqlite3.Connection, call_id: str) -> Call:
        row = db.execute(
            "SELECT data FROM calls WHERE id=? AND (status IN (?,?,?) OR updated >= ?)",
            (text(call_id, "id", 80), *ACTIVE, self.clock() - RETENTION_DAYS * 86400),
        ).fetchone()
        if row is None:
            raise Problem("Call not found or already forgotten.", "missing")
        return self._refresh(db, json.loads(row[0]))

    def get(self, call_id: str) -> Call:
        with self._transaction() as db:
            return self._get(db, call_id)

    def _acknowledge(self, db: sqlite3.Connection, call: Call) -> Call:
        """A tool client collected a reply. A UI refresh is never a read receipt."""
        if call["reply"] and not call.get("read_by_agent_at") and not call["receipt"]:
            call["read_by_agent_at"] = self.clock()
            call["revision"] += 1
            # Keep the retention clock and project completion separate from this indicator.
            db.execute("UPDATE calls SET data=? WHERE id=?", (encode(call), call["id"]))
        return call

    def collect(self, call_id: str, timeout: int = 0, after_revision: int | None = None) -> Call:
        """Wait at most timeout seconds, marking only a returned reply as collected."""
        number(timeout, "timeout", 0, 120)
        if timeout:
            result = self.wait(call_id, timeout, after_revision)
            if not result["reply"]:
                return result
        with self._transaction() as db:
            return self._acknowledge(db, self._get(db, call_id))

    def is_online(self) -> bool:
        with self._transaction() as db:
            row = db.execute("SELECT value FROM session WHERE key='pulse'").fetchone()
            return row is not None and 0 <= self.clock() - row[0] < PULSE_SECONDS

    def create(
        self,
        action: str,
        why: str,
        expect: str,
        next_step: str,
        *,
        seconds: int = 60,
        options: list[str] | None = None,
        tiny_action: str = "",
        tiny_expect: str = "",
        tiny_options: list[str] | None = None,
        tiny_seconds: int = 5,
        ttl_minutes: int = 1440,
        request_key: str = "",
        project_id: str = "",
        step_id: str = "",
        context: str = "",
        brief: str | None = None,
        pocket: str = "",
    ) -> tuple[Call, bool]:
        """Create or replay a request. The same key cannot change the promised action."""
        fieldwork = brief is not None
        if fieldwork and (tiny_action or tiny_expect or tiny_options or options):
            raise Problem("An activity requires a real outcome. Omit quick choices and shrink.")
        if not fieldwork and pocket:
            raise Problem("A pocket note requires an activity brief.")
        step = {
            "action": text(action, "action", 220),
            "expect": text(expect, "expect", 600 if fieldwork else 220),
            "seconds": None if fieldwork else number(seconds, "seconds", 5, 600),
            "options": choices(options),
        }
        tiny = None
        tiny_action = text(tiny_action, "tiny_action", 220, required=False)
        tiny_expect = text(tiny_expect, "tiny_expect", 220, required=False)
        small_options = choices(tiny_options)
        if tiny_action:
            if tiny_action == step["action"]:
                raise Problem("Make the smaller action different.")
            tiny = {
                "action": tiny_action,
                "expect": tiny_expect or step["expect"],
                "seconds": number(tiny_seconds, "tiny_seconds", 1, min(seconds - 1, 60)),
                "options": small_options,
            }
        elif tiny_expect or small_options:
            raise Problem("Supply tiny_action with its reply format.")
        spec = {
            "why": text(why, "why", 280),
            "next_step": text(next_step, "next_step", 220),
            "step": step,
            "tiny": tiny,
            "ttl_minutes": number(ttl_minutes, "ttl_minutes", 1, 525600 if fieldwork else 10080),
        }
        if fieldwork:
            spec.update(
                kind="activity",
                brief=text(brief, "brief", 5000),
                pocket=text(pocket, "pocket", 320, required=False),
            )
        key = text(request_key, "request_key", 128, required=False) or None
        context = text(context, "context", 400, required=False)
        # An ordinary v1 call must retain the same canonical spec on replay.
        if project_id != "" or step_id != "":
            project_id = text(project_id, "project_id", 80)
            step_id = text(step_id, "step_id", 80)
            spec.update(project_id=project_id, step_id=step_id)
        if context:
            spec["context"] = context
        spec_json = encode(spec)
        with self._transaction() as db:
            self._cleanup(db)
            opened = self._open(db)
            if key:
                match = db.execute(
                    "SELECT spec, data FROM calls WHERE request_key=?", (key,)
                ).fetchone()
                if match:
                    if match[0] != spec_json:
                        raise Problem("Request key already used for a different call.", "conflict")
                    return json.loads(match[1]), False
            else:
                repeat = db.execute(
                    "SELECT data FROM calls WHERE spec=? AND request_key IS NULL "
                    "AND (? OR status IN (?,?,?))",
                    (spec_json, bool(project_id), *ACTIVE),
                ).fetchone()
                if repeat:
                    return json.loads(repeat[0]), False
            if len(opened) >= CAPACITY:
                raise Problem("Inbox full. Wait for a response before asking again.", "full")
            now = self.clock()
            call_id = secrets.token_hex(16)
            name = projects._bind(db, project_id, step_id, call_id, now) if project_id else ""
            call = {
                **spec,
                "id": call_id,
                "project_id": project_id,
                "project_name": name,
                "step_id": step_id,
                "context": context,
                "mode": "full",
                "status": "offered",
                "revision": 1,
                "created_at": now,
                "updated_at": now,
                "expires_at": now + ttl_minutes * 60,
                "started_at": None,
                "snoozed_until": None,
                "reply": None,
                "receipt": None,
            }
            if fieldwork:
                call.update(phase="ready", updates=[], question_id=None)
            db.execute(
                "INSERT INTO calls(id,request_key,spec,status,updated,data) VALUES(?,?,?,?,?,?)",
                (call["id"], key, spec_json, "offered", now, encode(call)),
            )
            return call, True

    def snapshot(self, *, pulse: bool = False) -> Call:
        with self._transaction() as db:
            if pulse:
                db.execute("INSERT OR REPLACE INTO session VALUES ('pulse',?)", (self.clock(),))
            self._cleanup(db)
            opened = self._open(db)
            priority = {"started": 0, "offered": 1, "snoozed": 2}
            opened.sort(key=lambda c: priority[c["status"]])
            history = db.execute(
                "SELECT data FROM calls WHERE status NOT IN (?,?,?) "
                "ORDER BY updated DESC, sequence DESC LIMIT 30",
                ACTIVE,
            )
            return {"calls": opened + [json.loads(row[0]) for row in history], "now": self.clock()}

    def clear_history(self) -> int:
        with self._transaction() as db:
            return self._remove_calls(db)

    def act(
        self,
        call_id: str,
        revision: int,
        event: str,
        value: str = "",
        minutes: int = 10,
    ) -> Call:
        """Only the human interface uses this entry point. Reject stale tabs."""
        number(revision, "revision", 1, 2**31 - 1)
        event = text(event, "event", 20)
        with self._transaction() as db:
            call = self._get(db, call_id)
            if call["revision"] != revision:
                raise Problem("This call changed. Refresh before replying.", "stale")
            state = call["status"]
            if event == "forget" and state in TERMINAL:
                self._remove_calls(db, call_id=call["id"])
                return {"forgotten": True}
            if state not in ACTIVE:
                raise Problem("This call is already closed.", "closed")
            fieldwork = activities.is_task(call)
            if event == "wake" and state == "snoozed":
                return self._save(
                    db,
                    call,
                    "started" if fieldwork and call["started_at"] is not None else "offered",
                )
            if event == "decline":
                return self._save(db, call, "declined")
            if state == "snoozed":
                raise Problem("Wake this call before acting on it.")
            if event == "start" and state == "offered":
                if not fieldwork and any(
                    c["status"] == "started" and not activities.is_task(c) for c in self._open(db)
                ):
                    raise Problem("Finish or pause your other action first.", "busy")
                call["started_at"] = self.clock()
                if fieldwork:
                    call["phase"] = "working"
                    activities.renew(call, self.clock())
                return self._save(db, call, "started")
            if fieldwork and event in activities.PHASES:
                activities.update(call, event, value, self.clock())
                return self._save(db, call, "started")
            if event == "shrink" and call["tiny"] and call["mode"] == "full":
                call.update(mode="tiny", started_at=None)
                return self._save(db, call, "offered")
            if event == "snooze":
                delay = number(minutes, "minutes", 1, 1440) * 60
                if self.clock() + delay >= call["expires_at"]:
                    raise Problem("That would be past the expiry time.", "too_late")
                call.update(
                    started_at=call["started_at"] if fieldwork else None,
                    snoozed_until=self.clock() + delay,
                )
                return self._save(db, call, "snoozed")
            if event in ("reply", "block"):
                call["reply"] = (
                    activities.outcome(value)
                    if fieldwork and event == "reply"
                    else text(value, "reply", 2000)
                )
                return self._save(db, call, "replied" if event == "reply" else "blocked")
            raise Problem("That action is unavailable.", "unavailable")

    def cancel(self, call_id: str) -> Call:
        with self._transaction() as db:
            call = self._get(db, call_id)
            if call["status"] == "cancelled":
                return call
            if call["status"] not in ACTIVE:
                raise Problem("A finished handoff cannot be cancelled.", "closed")
            return self._save(db, call, "cancelled")

    def finish(self, call_id: str, result: str) -> Call:
        """Deliver a single receipt. Never change the person's reply."""
        result = text(result, "result", 4000)
        with self._transaction() as db:
            call = self._get(db, call_id)
            if call["status"] not in ("replied", "blocked"):
                raise Problem("Wait for a reply or a blocker first.", "unavailable")
            if call["receipt"] == result:
                return call
            if call["receipt"] is not None:
                raise Problem("A result was already delivered.", "conflict")
            call["receipt"] = result
            return self._save(db, call, call["status"])

    def wait(self, call_id: str, timeout: int = 25, after_revision: int | None = None) -> Call:
        number(timeout, "timeout", 0, 120)
        if after_revision is not None:
            number(after_revision, "after_revision", 0, 2**31 - 1)
        until = time.monotonic() + timeout
        while True:
            call = self.get(call_id)
            left = until - time.monotonic()
            if after_revision is not None and call["revision"] > after_revision:
                return call
            if activities.is_task(call) and call["phase"] == "needs_help":
                return call
            if left <= 0 or call["status"] in (*TERMINAL, "snoozed"):
                return call
            time.sleep(min(left, 0.35))
