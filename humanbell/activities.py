"""Long-running human work. Progress and requests for assistance never resolve a step."""

from __future__ import annotations

from typing import Any

from . import core

PHASES = {"progress": "working", "waiting": "waiting_external", "question": "needs_help"}
MAX_UPDATES = 64
MAX_CHARS = 48000
FIELDS = ("kind", "why", "next_step", "brief", "pocket", "phase", "updates", "question_id")


def is_task(call: dict) -> bool:
    return call.get("kind") == "activity"


def public(call: dict) -> dict:
    if not is_task(call):
        return {}
    return {name: call[name] for name in FIELDS}


def renew(call: dict, now: float) -> None:
    if is_task(call):
        call["expires_at"] = now + call["ttl_minutes"] * 60


def update(call: dict, event: str, value: str, now: float) -> None:
    """Append a human-authored update. Only the human surfaces call this."""
    body = core.text(value, "update", 3000)
    # Leave room to answer a question even when the journal is almost full.
    log = call["updates"]
    allowance = 3000 if event == "question" else 0
    if len(log) >= MAX_UPDATES - (1 if allowance else 0) or (
        sum(len(item["text"]) for item in log) + len(body) + allowance > MAX_CHARS
    ):
        raise core.Problem("Journal full. You can still deliver the result.", "log_full")
    seq = len(log) + 1
    log.append({"seq": seq, "by": "human", "event": event, "text": body, "at": now})
    if call["started_at"] is None:
        call["started_at"] = now
    # The latest dispatch from the person supersedes an unresolved question.
    call["phase"] = PHASES[event]
    call["question_id"] = seq if event == "question" else None
    renew(call, now)


def assist(store: core.Store, call_id: str, question_id: int, advice: str) -> dict[str, Any]:
    """Reply exactly once to a real request for help, without claiming the person is done."""
    q = core.number(question_id, "question_id", 1, MAX_UPDATES)
    body = core.text(advice, "advice", 3000)
    with store._transaction() as db:
        call = store._get(db, call_id)
        if not is_task(call):
            raise core.Problem("This is not a field task.", "unavailable")
        log = call["updates"]
        for entry in log:
            if entry.get("in_reply_to") == q:
                if entry["text"] == body:
                    return call
                raise core.Problem("This question has an answer.", "conflict")
        if call["status"] not in core.ACTIVE or call["question_id"] != q:
            raise core.Problem("No matching open question. Read the latest update.", "stale")
        now = store.clock()
        log.append(
            {
                "seq": len(log) + 1,
                "by": "agent",
                "event": "advice",
                "text": body,
                "at": now,
                "in_reply_to": q,
            }
        )
        call.update(phase="assisted", question_id=None)
        renew(call, now)
        return store._save(db, call, call["status"])


def outcome(value: str) -> str:
    """No 'mark done' shortcut. A short actual observation can still be meaningful."""
    result = core.text(value, "outcome", 8000)
    plain = result.casefold().strip(" ，,。.！!…✓✅\t\n")
    if plain in {
        "",
        "ok",
        "okay",
        "done",
        "yes",
        "confirmed",
        "finished",
        "got it",
        "确定",
        "确认",
        "好",
        "好的",
        "收到",
        "已收到",
        "明白",
        "同意",
        "完成",
        "已完成",
        "我去",
        "知道了",
        "已联系",
        "聊完了",
        "搞定",
        "搞定了",
        "做完了",
        "已执行",
        "执行完毕",
    }:
        raise core.Problem("Share what actually happened, not an acknowledgement.", "need_outcome")
    return result
