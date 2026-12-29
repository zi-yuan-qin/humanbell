"""Agent-facing operations shared by the CLI and the MCP adapter."""

from __future__ import annotations

from typing import Any

from .core import Call, Store, public_result
from .desktop import desktop_seen


def readiness(store: Store | None) -> Call:
    online = store is not None and store.is_online()
    desktop = desktop_seen(store)
    return {
        "inbox_recently_seen": online or desktop,
        "desktop_recently_seen": desktop,
        "hint": (
            "The local inbox checked in recently. This does not mean the person saw a call."
            if online or desktop
            else "No recent check-in. Ask in chat or have the person open HumanBell locally."
        ),
    }


def ring(store: Store, **spec: Any) -> Call:
    call, created = store.create(**spec)
    return {**public_result(call), "created": created, **readiness(store)}
