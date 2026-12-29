"""Headless end-to-end integration using the real Windows channel and packaged engine.

Build RenderTests next to HumanBell.exe and pass the distribution directory.
Uses a dedicated temporary home. No window, webview or desktop input is involved.
"""

import argparse
import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main(dist: Path, skill_path: Path) -> None:
    assert sys.platform == "win32"
    render = dist / "HumanBell.RenderTests.exe"
    assert render.is_file() and (dist / "HumanBell.exe").is_file()
    with tempfile.TemporaryDirectory(dir=dist) as tmp:
        room = Path(tmp)
        env = {**os.environ, "HUMANBELL_HOME": str(room / "isolated"), "PYTHONUTF8": "1"}
        process = subprocess.Popen(
            [str(render), str(room), "--transport"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf8",
            env=env,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        received = queue.Queue()

        def watch():
            for line in process.stdout:
                received.put(json.loads(line.lstrip("\ufeff")))
            received.put({"exit": True})

        threading.Thread(target=watch, daemon=True).start()

        def until(predicate, timeout=12):
            end = time.monotonic() + timeout
            while time.monotonic() < end:
                data = received.get(timeout=max(0.2, end - time.monotonic()))
                if data.get("exit"):
                    raise AssertionError(process.stderr.read()[:250])
                if predicate(data):
                    return data
            raise AssertionError("No matching desktop message")

        def agent(*args):
            result = subprocess.run(
                [sys.executable, "-B", "-I", str(skill_path), *args],
                check=True,
                env=env,
                cwd=room,
                capture_output=True,
                timeout=15,
                encoding="utf8",
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            return json.loads(result.stdout)

        def action(c, event, value=""):
            msg = {
                "op": "act",
                "id": c["id"],
                "revision": c["revision"],
                "event": event,
                "value": value,
            }
            process.stdin.write(json.dumps(msg, ensure_ascii=False) + "\n")
            process.stdin.flush()

        def see(identifier, status=None, mode=None, phase=None):
            def pick(state):
                return next(
                    (
                        c
                        for c in state["calls"]
                        if c["id"] == identifier
                        and (not status or c["status"] == status)
                        and (not mode or c["mode"] == mode)
                        and (not phase or c.get("phase") == phase)
                    ),
                    None,
                )

            return pick(until(pick))

        try:
            until(lambda s: not s["calls"], 30)
            assert agent("ready")["desktop_recently_seen"]
            steps = [
                {"id": "draft", "owner": "ai", "title": "写好两版提纲"},
                {"id": "choice", "owner": "human", "title": "看一下哪句更顺", "after": ["draft"]},
                {"id": "check", "owner": "ai", "title": "检查素材"},
                {"id": "use", "owner": "ai", "title": "制作样片", "after": ["choice", "check"]},
                {"id": "review", "owner": "human", "title": "实际听一遍", "after": ["use"]},
                {"id": "finish", "owner": "ai", "title": "交成品", "after": ["review"]},
            ]
            plan = room / "plan.json"
            plan.write_text(
                json.dumps(
                    {
                        "name": "试播 · 🎙",
                        "goal": "用真实反馈完善短片",
                        "steps": steps,
                        "project_key": "sample",
                    },
                    ensure_ascii=False,
                ),
                encoding="utf8",
            )
            p = agent("start-project", str(plan))
            pid = p["id"]
            assert set(p["ready_ai"]) == {"draft", "check"}
            agent("record", pid, "draft", "有两个开头。")

            def ask(sid):
                return agent(
                    "call",
                    "看看效果",
                    "--context",
                    "有两个开头。",
                    "--why",
                    "需要实际判断",
                    "--next",
                    "整理反馈",
                    "--expect",
                    "听感如何？",
                    "--tiny",
                    "挑一句",
                    "--tiny-expect",
                    "选 A 或 B",
                    "--project",
                    pid,
                    "--step",
                    sid,
                    "--key",
                    sid,
                )

            clock = time.monotonic()
            ref = ask("choice")
            c = see(ref["id"], "offered")
            print("Channel delivered in", round(time.monotonic() - clock, 3), "s")
            assert c["project_name"] == "试播 · 🎙" and c["step_id"] == "choice"
            partial = agent("record", pid, "check", "字幕格式正常。")
            assert not partial["ready_ai"] and not partial["ready_human"]
            action(c, "shrink")
            small = see(c["id"], "offered", "tiny")
            reply = "B 说着顺口。\r\n备用文案放在 🎙 目录。"
            action(small, "reply", reply)
            see(c["id"], "replied")
            saved = agent("wait", c["id"], "--timeout", "2")
            assert saved["human_reply"] == reply.replace("\r\n", "\n") and saved["mode"] == "tiny"
            assert agent("project", pid)["needs_follow_up"] == ["choice"]
            agent("finish", c["id"], "用 B 做片头。")
            until(
                lambda s: any(
                    x["id"] == c["id"] and x["receipt"] == "用 B 做片头。" for x in s["calls"]
                )
            )
            assert agent("record", pid, "use", "桌面测试样片就绪。")["ready_human"] == ["review"]
            c2 = see(ask("review")["id"], "offered")
            action(c2, "snooze")
            asleep = see(c2["id"], "snoozed")
            action(asleep, "wake")
            awake = see(c2["id"], "offered")
            action(awake, "block", "现在不能放声音")
            see(c2["id"], "blocked")
            assert agent("project", pid)["blocked"] == ["review"]
            agent("finish", c2["id"], "先按无声版交付。")
            agent("record", pid, "review", "保留听感待确认，先做无声版。", "--adapted")
            final = agent("record", pid, "finish", "交付无声版。")
            assert final["status"] == "completed_with_gaps"
            until(lambda s: s["projects"][0]["status"] == "completed_with_gaps")
            print(
                "Six steps, concurrent progress, two human calls, tiny, snooze, blocker, receipt: OK"
            )
            delegated = agent(
                "humancall",
                "和场地方谈活动报价",
                "--why",
                "需要到现场谈条件",
                "--brief",
                "先看空间，再问全包价和超时费。",
                "--expect",
                "带回报价和限制",
                "--next",
                "更新预算",
                "--pocket",
                "30 人，问场租和设备费用。",
                "--key",
                "venue",
            )
            cid = delegated["id"]
            task = see(cid, "offered")
            assert task["kind"] == "activity" and task.get("pocket_code")
            action(task, "waiting", "约好明天见面。")
            pending = see(cid, "started", phase="waiting_external")
            progress = agent("wait", cid, "--after", str(task["revision"]), "--timeout", "2")
            assert progress["updates"][-1]["event"] == "waiting" and not progress["terminal"]
            action(pending, "question", "对方报 1200 元，还有哪些遗漏？")
            see(cid, "started", phase="needs_help")
            asked = agent("wait", cid, "--timeout", "2")
            assert asked["question_id"] == 2 and not asked["human_reply"]
            agent("assist", cid, "2", "问清投影是否包含在内。")
            advised = see(cid, "started", phase="assisted")
            assert advised["updates"][-1]["by"] == "agent"
            action(advised, "reply", "周六有空，场租 1200 元，另收 300 元投影费。")
            see(cid, "replied", phase="delivered")
            delivered = agent("wait", cid, "--timeout", "2")
            assert delivered["terminal"] and "投影费" in delivered["human_reply"]
            assert "pocket_code" not in delivered
            agent("finish", cid, "合计 1500 元，30 人每人 50 元。")
            assert "1500" in see(cid, "replied", phase="returned")["receipt"]
            print("Local protected drafts, brief, QR, waiting, help, advice, delivery, receipt: OK")
        finally:
            if process.poll() is None:
                process.stdin.write("quit\n")
                process.stdin.flush()
                process.wait(timeout=10)
            assert process.returncode == 0
        assert not agent("ready")["desktop_recently_seen"]
        print("Immediate clean disconnect: OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dist", type=Path)
    parser.add_argument("--skill", type=Path, default=ROOT / "skills/humanbell/scripts/bell.py")
    args = parser.parse_args()
    main(args.dist.resolve(), args.skill.resolve())
