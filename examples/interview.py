"""Run a real, restartable field interview. Local templates only, no AI or network.

Run from the checkout with python examples/interview.py. Execute it again in
the same output directory after the interview. No synthetic answers are sent.
"""

from __future__ import annotations

import argparse
import html
import re
import secrets
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from humanbell import activities, agent, projects
from humanbell.core import Problem, Store

GOAL = "弄清楚一份 AI 计划为什么没走出聊天框"
PLAN = [
    {"id": "guide", "owner": "ai", "title": "整理访谈提纲"},
    {
        "id": "talk",
        "owner": "human",
        "title": "约一位愿意聊的人，听他讲真实经历",
        "after": ["guide"],
    },
    {"id": "compare", "owner": "ai", "title": "准备对照访谈的问题", "after": ["guide"]},
    {
        "id": "report",
        "owner": "ai",
        "title": "生成访谈卡与待验证事项",
        "after": ["talk", "compare"],
    },
]
GUIDE = """先征得同意，只记匿名笔记。

“你上一次让 AI 帮你计划一件事，后来没有做下去，是什么时候？方便聊十分钟吗？”

请对方讲当时具体发生的事。
· 你原本想做成什么？
· 关掉聊天框后，做了什么？
· 卡住的那一刻，谁在场？缺了什么？
· 后来你用什么办法继续，或为什么放下了？

先听完经历，再讨论想法。不要录音。省去姓名、公司、联系方式和可识别细节。对方不想谈就结束。"""
CONTROL = """再找一个把类似计划做完的人，沿用相同的提问顺序。
比较关掉聊天框以后发生的第一件事、是否需要联系别人、拿到反馈的时机。
先找反例，再决定产品应该解决哪个问题。"""
KEY = ".humanbell-interview"
TIP = "本地示例 · "


def support(question: str) -> str:
    if any(k in question for k in ("拒绝", "不愿", "不想", "隐私", "敏感", "录音")):
        return TIP + "尊重对方的意愿，可以到此结束。不要记录隐私。没有得到回答也是有效的情况。"
    if any(k in question for k in ("没回", "等回复", "约不到", "没空")):
        return TIP + "先选「等回复」记下现状。若没有合适人选就先放下，不用反复催问。"
    return (
        TIP + "可以追问「你还记得当时，下一件实际做的事是什么吗？」给对方时间回想，先别介绍产品。"
    )


def artifact(title: str, sections: list[tuple[str, str]]) -> str:
    rows = "".join(
        f"<section><h2>{html.escape(label)}</h2><p dir='auto'>{html.escape(body)}</p></section>"
        for label, body in sections
    )
    return f"""<!doctype html><html lang="zh-Hans"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';base-uri 'none';form-action 'none'">
<title>{html.escape(title)} · HumanBell</title>
<style>*{{box-sizing:border-box}}body{{background:#f7f4ed;color:#252525;margin:0;font:17px/1.78 system-ui,sans-serif}}
main{{max-width:710px;margin:auto;padding:8vh 24px 10vh}}header{{font:bold 14px monospace;letter-spacing:.06em;color:#914126}}
h1{{font-size:clamp(30px,5vw,49px);line-height:1.32;letter-spacing:-.035em}}h2{{font-size:19px;margin:0;color:#19523e}}
section{{margin-top:1.25rem;background:#fffdf8;border-radius:22px;padding:1.35rem 1.65rem}}
p{{white-space:pre-wrap;overflow-wrap:anywhere;margin:.6em 0 0}}footer{{margin-top:2rem;color:#62635e;font-size:14px}}
@media print{{body{{background:white}}main{{padding:0}}section{{break-inside:avoid;border:1px solid #eee}}}}</style>
</head><body><main><header>HUMANBELL　/　FIELD NOTES</header><h1>{html.escape(title)}</h1>{rows}
<footer>本地模板生成 · 仅供个人研究。单次经历不能代表所有人。</footer></main></body></html>"""


def write_once(path: Path, content: str) -> None:
    data = content.encode("utf8")
    try:
        with path.open("xb") as file:
            file.write(data)
    except FileExistsError:
        if path.is_symlink() or path.read_bytes() != data:
            raise Problem("文件已有不同内容。为保留原文，请先另存该文件，再继续。") from None


def entry(store: Store, folder: Path) -> dict:
    """Bind one output directory to one particular project. Resume without re-ringing."""
    path = folder / KEY
    if not path.exists():
        if not agent.readiness(store)["inbox_recently_seen"]:
            raise Problem("请先打开桌面铃铛或本机收件箱。")
        folder.mkdir(exist_ok=True, parents=True)
        write_once(path, secrets.token_hex(12))
    if path.is_symlink() or path.stat().st_size != 24:
        raise Problem("无法识别本地项目标记。")
    key = path.read_text(encoding="ascii")
    if not re.fullmatch(r"[a-f0-9]{24}", key):
        raise Problem("本地项目标记无效。")
    project_file = folder / "project.id"
    if project_file.exists():
        if project_file.is_symlink() or project_file.stat().st_size > 80:
            raise Problem("项目编号无效。")
        p = projects.status(store, project_file.read_text(encoding="ascii"))
        if (
            p["name"] != "HumanBell · 真实访谈"
            or p["goal"] != GOAL
            or [x["id"] for x in p["steps"]] != [x["id"] for x in PLAN]
        ):
            raise Problem("项目内容不匹配。")
    else:
        p = projects.start(store, "HumanBell · 真实访谈", GOAL, PLAN, "interview-" + key)
        write_once(project_file, p["id"])
    pid = p["id"]
    if p["status"] != "active":
        return p
    if "guide" in p["ready_ai"]:
        path = folder / "brief.html"
        write_once(
            path,
            artifact(
                GOAL,
                [
                    ("开场与追问", GUIDE),
                    ("带回什么", "一段匿名经历、一个卡点，还有哪些情况不确定。"),
                ],
            ),
        )
        p = projects.record(store, pid, "guide", str(path))
    if "talk" in p["ready_human"]:
        if not agent.readiness(store)["inbox_recently_seen"]:
            raise Problem("请打开桌面铃铛，重新运行同一命令。")
        agent.delegate(
            store,
            action="跟一位用 AI 做计划的人聊聊",
            why="你能听出对方真正犹豫的地方，并根据现场情况追问。",
            expect="带回一次匿名经历、卡住的地方和后续。",
            context="已备好匿名访谈提纲。这是本地模板示例，求助由运行中的脚本处理。",
            brief=GUIDE,
            pocket="先征得同意。上次用 AI 做的计划，关掉聊天框后做了什么？卡在哪？后来呢？只记匿名笔记。",
            next_step="运行这个示例的脚本会用你交回的内容生成访谈卡和复访提纲。",
            project_id=pid,
            step_id="talk",
            request_key="talk-" + pid,
        )
    if "compare" in p["ready_ai"]:
        path = folder / "comparison.html"
        write_once(path, artifact("找一个不同的经历", [("对照访谈", CONTROL)]))
        projects.record(store, pid, "compare", str(path))
    return projects.status(store, pid)


def follow(store: Store, folder: Path, seconds: int = 0) -> str:
    p = entry(store, folder)
    if p["status"] != "active":
        return p["status"]
    task = p["steps"][1]
    if task["state"] == "missing":
        return "missing"
    cid = task["call_id"]
    end = time.monotonic() + seconds
    while True:
        c = store.collect(cid)
        if c["status"] in ("snoozed", "cancelled", "blocked", "expired", "declined"):
            if c["status"] != "snoozed":
                projects.cancel(store, p["id"])
            return c["status"]
        if c["phase"] == "needs_help":
            try:
                activities.assist(store, cid, c["question_id"], support(c["updates"][-1]["text"]))
            except Problem as err:
                if err.code not in ("stale", "conflict"):
                    raise
            continue
        if c["status"] == "replied":
            result = folder / "interview.html"
            doc = artifact(
                "一次访谈，接下来验证什么",
                [
                    ("研究问题", GOAL),
                    ("你交回的现场记录", c["reply"]),
                    ("对照访谈", CONTROL),
                    (
                        "还不能确定",
                        "这个卡点是不是经常出现？如果当时有人一起做，结果会不会不同？需要更多经历来验证。",
                    ),
                ],
            )
            write_once(result, doc)
            if not c["receipt"]:
                store.finish(cid, "访谈卡和复访提纲已整理好。\n" + str(result))
            return projects.record(store, p["id"], "report", str(result))["status"]
        left = int(end - time.monotonic() + 0.99)
        if left <= 0:
            return c["phase"]
        store.wait(cid, min(25, left), after_revision=c["revision"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("humanbell-interview"))
    parser.add_argument("--wait", type=int, default=25, help="Listen locally for 0 to 3600 seconds")
    args = parser.parse_args()
    if not 0 <= args.wait <= 3600:
        parser.error("--wait must be in 0..3600")
    folder = args.out.resolve()
    print("这是一个本地模板示例。它不会联系他人，也不连接大模型。")
    print("可随时关闭。访谈结束后，用相同命令和目录继续。")
    try:
        state = follow(Store(), folder, args.wait)
        print("当前状态", state)
        if state == "completed":
            print("访谈卡", folder / "interview.html")
        elif state in ("ready", "working", "waiting_external", "assisted", "snoozed"):
            print("记录保留在本机。再次运行脚本即可读取新进展。")
    except (Problem, OSError, UnicodeError) as err:
        print(str(err), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("已暂停，稍后可以继续。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
