"""Resumable projects. A handoff and its project always share one Store transaction."""

from __future__ import annotations

import json
import secrets
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from graphlib import CycleError, TopologicalSorter
from typing import Any

from . import activities, core

MAX_STEPS = 48
OVERVIEW_LIMIT = 50
GAPS = ("blocked", "declined", "cancelled", "expired", "missing")
Project = dict[str, Any]


def _initialize(db: sqlite3.Connection) -> None:
    # Keep v1 calls intact. Store the immutable plan once, and only references to
    # human data. A completed receipt survives erasure as a flag, never as a copy.
    db.execute("""CREATE TABLE IF NOT EXISTS projects (
        sequence INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, project_key TEXT UNIQUE,
        spec TEXT NOT NULL, status TEXT NOT NULL, updated REAL NOT NULL
    )""")
    db.execute("CREATE INDEX IF NOT EXISTS recent_projects ON projects(updated,sequence)")
    db.execute("""CREATE TABLE IF NOT EXISTS project_steps (
        project_id TEXT NOT NULL, step_id TEXT NOT NULL, call_id TEXT UNIQUE,
        resolution TEXT, output TEXT, PRIMARY KEY(project_id,step_id)
    )""")


def _delete(db: sqlite3.Connection, project_id: str) -> None:
    db.execute(
        "DELETE FROM calls WHERE id IN (SELECT call_id FROM project_steps WHERE project_id=?)",
        (project_id,),
    )
    db.execute("DELETE FROM project_steps WHERE project_id=?", (project_id,))
    db.execute("DELETE FROM projects WHERE id=?", (project_id,))


def _cleanup(db: sqlite3.Connection, cutoff: float) -> None:
    rows = db.execute(
        "SELECT id FROM projects WHERE status!='active' AND updated < ?", (cutoff,)
    ).fetchall()
    for (project_id,) in rows:
        _delete(db, project_id)


@contextmanager
def _transaction(store: core.Store) -> Iterator[sqlite3.Connection]:
    with store._transaction() as db:
        store._cleanup(db)
        store._open(db)  # Refresh the bounded inbox before reading any project.
        yield db


def _plan(steps: list[dict]) -> list[dict]:
    if not isinstance(steps, list) or not 1 <= len(steps) <= MAX_STEPS:
        raise core.Problem(f"Provide between 1 and {MAX_STEPS} steps.")
    result = []
    graph = {}
    for item in steps:
        if not isinstance(item, dict) or item.keys() - {"id", "title", "owner", "after"}:
            raise core.Problem("Each step must provide id, title, owner and optionally after.")
        sid = core.text(item.get("id"), "step id", 80)
        if sid in graph:
            raise core.Problem("Step identifiers must be distinct.")
        title = core.text(item.get("title"), "step title", 220)
        owner = core.text(item.get("owner"), "owner", 5)
        if owner not in ("ai", "human"):
            raise core.Problem("Step owner must be ai or human.")
        dependencies = item.get("after", [])
        if not isinstance(dependencies, list) or len(dependencies) >= MAX_STEPS:
            raise core.Problem("after must be a list of predecessor ids.")
        after = [core.text(dep, "predecessor id", 80) for dep in dependencies]
        if len(set(after)) != len(after):
            raise core.Problem("Do not repeat a predecessor.")
        graph[sid] = after
        result.append({"id": sid, "title": title, "owner": owner, "after": after})
    if any(dep not in graph for deps in graph.values() for dep in deps):
        raise core.Problem("Unknown predecessor in after.")
    try:
        TopologicalSorter(graph).prepare()
    except CycleError as exc:
        raise core.Problem("Project steps must not contain a cycle.") from exc
    return result


def _render(db: sqlite3.Connection, row: tuple) -> Project:
    project_id, spec, state, updated = row
    project = json.loads(spec)
    steps = project["steps"]
    by_id = {step["id"]: step for step in steps}
    complete = set()
    occupied = False
    rows = db.execute(
        "SELECT s.step_id,s.call_id,s.resolution,s.output,c.data FROM project_steps s "
        "LEFT JOIN calls c ON c.id=s.call_id WHERE s.project_id=?",
        (project_id,),
    )
    for sid, call_id, resolution, output, data in rows:
        step = by_id[sid]
        step.update(state=resolution, call_id=call_id, output=output)
        if resolution:
            complete.add(sid)
        if data:
            call = json.loads(data)
            step.update(
                mode=call["mode"],
                step=core.current_step(call),
                human_reply=call["reply"],
                receipt=call["receipt"],
                context=call.get("context", ""),
            )
            if activities.is_task(call):
                step.update(activities.public(call), revision=call["revision"])
            if resolution == "done":
                step["output"] = call["receipt"]
            elif not resolution:
                step["state"] = "answered" if call["status"] == "replied" else call["status"]
                if step["state"] in (*core.ACTIVE, "answered"):
                    occupied = True
        elif call_id and not resolution:
            step["state"] = "missing"

    # Compute availability after resolving *all* calls. Plan order need not be topological.
    ready_ai, ready_human, needs_follow_up, blocked = [], [], [], []
    for step in steps:
        if state != "active":
            step["state"] = step["state"] or "cancelled"
            continue
        if step["state"] == "answered":
            needs_follow_up.append(step["id"])
        elif step["state"] in GAPS:
            blocked.append(step["id"])
        elif not step["state"]:
            human = step["owner"] == "human"
            if (human and occupied) or not complete.issuperset(step["after"]):
                step["state"] = "waiting"
            else:
                step["state"] = "ready"
                (ready_human if human else ready_ai).append(step["id"])
    project.update(
        id=project_id,
        status=state,
        updated_at=updated,
        ready_ai=ready_ai,
        ready_human=ready_human,
        needs_follow_up=needs_follow_up,
        needs_help=[s["id"] for s in steps if state == "active" and s.get("question_id")],
        blocked=blocked,
    )
    return project


def _read(db: sqlite3.Connection, project_id: str) -> Project:
    row = db.execute(
        "SELECT id,spec,status,updated FROM projects WHERE id=?",
        (core.text(project_id, "project_id", 80),),
    ).fetchone()
    if row is None:
        raise core.Problem("Project not found or already forgotten.", "missing")
    return _render(db, row)


def _step(project: Project, step_id: str) -> dict:
    sid = core.text(step_id, "step_id", 80)
    for step in project["steps"]:
        if step["id"] == sid:
            return step
    raise core.Problem("No such step in this project.", "missing")


def _bind(db: sqlite3.Connection, project_id: str, step_id: str, call_id: str, now: float) -> str:
    """Called once inside Store.create, after retries, expiry and capacity checks."""
    project = _read(db, project_id)
    step = _step(project, step_id)
    if project["status"] != "active":
        raise core.Problem("This project has ended.", "closed")
    if step["owner"] != "human":
        raise core.Problem("Only a human step can receive a call.")
    if step["call_id"]:
        raise core.Problem("This step already has a call. Check its status.", "conflict")
    if step["state"] != "ready":
        raise core.Problem("Finish prerequisites and pending handoffs first.", "unavailable")
    db.execute(
        "UPDATE project_steps SET call_id=? WHERE project_id=? AND step_id=?",
        (call_id, project_id, step_id),
    )
    db.execute("UPDATE projects SET updated=? WHERE id=?", (now, project_id))
    return project["name"]


def _resolve(
    db: sqlite3.Connection,
    project_id: str,
    step_id: str,
    now: float,
    result: str | None = None,
    adapted: bool = False,
) -> None:
    db.execute(
        "UPDATE project_steps SET resolution=?,output=? WHERE project_id=? AND step_id=?",
        ("adapted" if adapted else "done", result, project_id, step_id),
    )
    remaining, gaps = db.execute(
        "SELECT COUNT(*)-COUNT(resolution), MAX(resolution='adapted') "
        "FROM project_steps WHERE project_id=?",
        (project_id,),
    ).fetchone()
    state = "active" if remaining else ("completed_with_gaps" if gaps else "completed")
    db.execute("UPDATE projects SET updated=?,status=? WHERE id=?", (now, state, project_id))


def _changed(db: sqlite3.Connection, call: core.Call) -> None:
    """Synchronize an existing call without opening another SQLite connection."""
    project_id = call["project_id"]
    row = db.execute("SELECT status FROM projects WHERE id=?", (project_id,)).fetchone()
    if row is None or row[0] == "cancelled":
        raise core.Problem("This project is closed.", "closed")
    if call["status"] == "replied" and call["reply"] and call["receipt"]:
        _resolve(db, project_id, call["step_id"], call["updated_at"])
    else:
        db.execute("UPDATE projects SET updated=? WHERE id=?", (call["updated_at"], project_id))


def start(
    store: core.Store, name: str, goal: str, steps: list[dict], project_key: str = ""
) -> Project:
    """Save a plan without ringing. Replaying its key resumes the same project."""
    plan = _plan(steps)
    spec = core.encode(
        {
            "name": core.text(name, "name", 120),
            "goal": core.text(goal, "goal", 1000),
            "steps": plan,
        }
    )
    key = core.text(project_key, "project_key", 128, required=False) or None
    with _transaction(store) as db:
        if key:
            row = db.execute(
                "SELECT id,spec,status,updated FROM projects WHERE project_key=?", (key,)
            ).fetchone()
            if row:
                if row[1] != spec:
                    raise core.Problem("Project key already used for another plan.", "conflict")
                return _render(db, row)
        project_id = secrets.token_hex(16)
        db.execute(
            "INSERT INTO projects(id,project_key,spec,status,updated) VALUES(?,?,?,'active',?)",
            (project_id, key, spec, store.clock()),
        )
        db.executemany(
            "INSERT INTO project_steps(project_id,step_id) VALUES(?,?)",
            ((project_id, step["id"]) for step in plan),
        )
        return _read(db, project_id)


def status(store: core.Store, project_id: str, *, collect: bool = False) -> Project:
    """Resume by project id, including replies awaiting a receipt."""
    with _transaction(store) as db:
        plan = _read(db, project_id)
        if collect:
            for step in plan["steps"]:
                if step.get("human_reply") and not step.get("receipt"):
                    store._acknowledge(db, store._get(db, step["call_id"]))
        return plan


def record(
    store: core.Store, project_id: str, step_id: str, result: str, adapted: bool = False
) -> Project:
    """Record completed AI work, or an explicit fallback for an unavailable human step."""
    result = core.text(result, "result", 4000)
    if type(adapted) is not bool:
        raise core.Problem("adapted must be a boolean.")
    with _transaction(store) as db:
        project = _read(db, project_id)
        step = _step(project, step_id)
        if step["state"] in ("done", "adapted"):
            expected = ("human", "adapted") if adapted else ("ai", "done")
            if (step["owner"], step["state"]) == expected and step["output"] == result:
                return project
            raise core.Problem("This step already has a result.", "conflict")
        if project["status"] != "active":
            raise core.Problem("This project has ended.", "closed")
        if adapted:
            if step["owner"] != "human" or step["state"] not in GAPS:
                raise core.Problem(
                    "Only a failed or missing handoff can be adapted.", "unavailable"
                )
        elif step["owner"] != "ai" or step["state"] != "ready":
            raise core.Problem("Record only ready AI steps. Use finish for replies.", "unavailable")
        _resolve(db, project["id"], step["id"], store.clock(), result, adapted)
        return _read(db, project["id"])


def cancel(store: core.Store, project_id: str) -> Project:
    """Withdraw outstanding requests atomically. Preserve previous work and replies."""
    with _transaction(store) as db:
        project = _read(db, project_id)
        if project["status"] == "cancelled":
            return project
        if project["status"] != "active":
            raise core.Problem("A completed project cannot be cancelled.", "closed")
        for step in project["steps"]:
            if step["state"] in core.ACTIVE:
                call = store._get(db, step["call_id"])
                if call["status"] in core.ACTIVE:
                    store._save(db, call, "cancelled")
        db.execute(
            "UPDATE projects SET status='cancelled',updated=? WHERE id=?",
            (store.clock(), project["id"]),
        )
        return _read(db, project["id"])


def overview(store: core.Store) -> list[Project]:
    """Bounded recent history for the local human interface."""
    with _transaction(store) as db:
        rows = db.execute(
            "SELECT id,spec,status,updated FROM projects ORDER BY updated DESC,sequence DESC LIMIT ?",
            (OVERVIEW_LIMIT,),
        )
        return [_render(db, row) for row in rows]


def forget(store: core.Store, project_id: str) -> dict:
    """Only the human interface may erase an ended project and all its calls."""
    with _transaction(store) as db:
        project = _read(db, project_id)
        if project["status"] == "active":
            raise core.Problem("End the project before deleting it.", "unavailable")
        _delete(db, project["id"])
        return {"forgotten": True}
