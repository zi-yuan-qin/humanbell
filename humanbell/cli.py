"""Command line. The agent API speaks UTF-8 JSON, the web inbox is for the person."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from . import __version__, projects
from .agent import readiness, ring
from .core import Problem, Store, encode, home, number, public_result


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(
        prog="humanbell", description="A small local inbox for human actions."
    )
    cli.add_argument("--version", action="version", version=__version__)
    sub = cli.add_subparsers(dest="command")
    serve = sub.add_parser("serve", help="Start a private inbox on 127.0.0.1")
    serve.add_argument("--port", type=int, default=0, help="Use a fixed port, e.g. 8731")
    serve.add_argument("--open", action="store_true", help="Open the inbox in your default browser")
    sub.add_parser("ready", help="Check for a recent inbox heartbeat without reading any calls")
    sub.add_parser("mcp", help="Run an MCP server on stdio (requires the mcp extra)")
    call = sub.add_parser("call", aliases=["humancall"], help="Offer one action to the person")
    call.add_argument("action")
    call.add_argument("--project", dest="project_id", default="", help="Existing project ID")
    call.add_argument("--step", dest="step_id", default="", help="Human step in the project")
    call.add_argument("--context", default="", help="Actual completed work, shown in the widget")
    call.add_argument("--why", required=True)
    call.add_argument("--expect", required=True)
    call.add_argument("--next", dest="next_step", required=True, help="What the agent will do next")
    call.add_argument("--seconds", type=int, default=60)
    call.add_argument(
        "--option", dest="options", action="append", help="Quick reply, repeat up to five times"
    )
    call.add_argument("--tiny", dest="tiny_action", default="", help="An easier fallback action")
    call.add_argument("--tiny-expect", default="")
    call.add_argument("--tiny-option", dest="tiny_options", action="append")
    call.add_argument("--tiny-seconds", type=int, default=5)
    call.add_argument("--ttl-minutes", type=int, default=1440)
    call.add_argument(
        "--key", dest="request_key", default="", help="Unique across calls, stable across retries"
    )
    for cmd, help_text in (
        ("status", "Get one call by id"),
        ("wait", "Wait briefly for a reply"),
        ("finish", "Give the result back to the person"),
        ("cancel", "Withdraw an open request"),
    ):
        p = sub.add_parser(cmd, help=help_text)
        p.add_argument("id")
        if cmd == "finish":
            p.add_argument("result")
        if cmd == "wait":
            p.add_argument("--timeout", type=int, default=25)
    start = sub.add_parser("start-project", help="Start or resume an idempotent project")
    start.add_argument("plan", help="UTF-8 JSON plan path, or - for standard input")
    for cmd in ("project", "record", "cancel-project"):
        project = sub.add_parser(cmd, help="Inspect, advance or cancel a known project")
        project.add_argument("id")
        if cmd == "record":
            project.add_argument("step")
            project.add_argument("result")
            project.add_argument(
                "--adapted", action="store_true", help="Record a fallback after a blocker"
            )
    sub.add_parser("where", help="Print the local database path")
    return cli


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = parser().parse_args(argv)
    command = args.command
    try:
        if command == "ready" and not (home() / "inbox.sqlite3").is_file():
            print(encode(readiness(None)))
            return 0
        store = Store()
        if command in (None, "serve"):
            from .webserver import serve

            if command is None:
                serve(store, 0, True)
            else:
                serve(store, number(args.port, "port", 0, 65535), args.open)
            return 0
        if command == "mcp":
            try:
                from .mcp_server import run

                run(store)
            except ModuleNotFoundError as exc:
                if exc.name not in ("mcp", "typing_extensions"):
                    raise
                raise Problem(
                    "Install with python -m pip install '.[mcp]' first.", "dependency"
                ) from exc
            return 0
        if command == "ready":
            result = readiness(store)
        elif command in ("call", "humancall"):
            params = vars(args).copy()
            params.pop("command")
            result = ring(store, **params)
        elif command == "start-project":
            try:
                if args.plan == "-":
                    raw = sys.stdin.buffer.read(262145)
                else:
                    with Path(args.plan).open("rb") as plan_file:
                        raw = plan_file.read(262145)
                if len(raw) > 262144:
                    raise Problem("The plan is too large.")
                plan = json.loads(raw.decode("utf-8-sig"))
            except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
                raise Problem("Use a UTF-8 JSON project plan.") from exc
            fields = {"name", "goal", "steps"}
            if not isinstance(plan, dict) or not fields <= set(plan) <= fields | {"project_key"}:
                raise Problem("Supply name, goal, steps and optionally project_key.")
            result = projects.start(store, **plan)
        elif command == "project":
            result = projects.status(store, args.id, collect=True)
        elif command == "record":
            result = projects.record(store, args.id, args.step, args.result, args.adapted)
        elif command == "cancel-project":
            result = projects.cancel(store, args.id)
        elif command == "where":
            result = {"database": str(store.path)}
        elif command == "status":
            result = public_result(store.collect(args.id))
        elif command == "wait":
            result = public_result(store.collect(args.id, args.timeout))
        elif command == "finish":
            result = public_result(store.finish(args.id, args.result))
        else:
            result = public_result(store.cancel(args.id))
        print(encode(result))
        return 0
    except (Problem, OSError, sqlite3.Error) as exc:
        print(
            encode({"error": getattr(exc, "code", "local"), "message": str(exc)}), file=sys.stderr
        )
        return 1
