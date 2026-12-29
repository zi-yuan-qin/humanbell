"""A real local handoff with a scripted outcome, no account or language model."""

import argparse
import sys
import uuid
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from humanbell.core import ACTIVE, Store, current_step


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resume", metavar="ID")
    args = parser.parse_args()
    store = Store()
    if args.resume:
        call = store.get(args.resume)
        if call["why"] != "本机接力示例 · 只记录你亲眼观察到的情况。":
            raise SystemExit("This call was not created by the lamp example.")
    else:
        if not store.is_online():
            raise SystemExit(
                "先打开本机收件箱，再运行示例。Run python -m humanbell serve --open first."
            )
        call, _ = store.create(
            action="看看手边的灯亮不亮，是什么光色？",
            why="本机接力示例 · 只记录你亲眼观察到的情况。",
            expect="告诉我你看到了什么。没有灯可以点「卡住了」。",
            next_step="我会按预设模板生成一条转卖文案，不对外发布。",
            seconds=30,
            options=["亮了，暖黄光", "亮了，白光", "没亮"],
            tiny_action="只看一眼灯现在亮不亮",
            tiny_expect="不用试别的功能。",
            tiny_options=["现在亮着", "现在没亮"],
            request_key="example-" + uuid.uuid4().hex,
            ttl_minutes=30,
        )
    print("等待收件箱回复 / waiting for a reply", call["id"], flush=True)
    try:
        call = store.wait(call["id"], 120)
    except KeyboardInterrupt:
        print("本次等待已停止。")
        call = store.get(call["id"])
    if call["status"] in ACTIVE:
        print("继续读取 / resume with", "python examples/lamp.py --resume", call["id"])
        return
    if call["receipt"]:
        print(call["receipt"])
        return
    if call["status"] not in ("replied", "blocked"):
        print("请求已结束 / closed", call["status"])
        return
    print(current_step(call)["action"])
    if call["status"] == "blocked":
        draft = "闲置台灯转让。通电状态尚未确认。"
    else:
        draft = "闲置台灯转让。现场观察「" + call["reply"] + "」。其他功能暂未确认。"
    store.finish(call["id"], draft)
    print(draft)


if __name__ == "__main__":
    main()
