"""Use the same inbox model as the packaged app for offline rendering tests."""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent))
from humanbell import activities, agent, projects  # noqa: E402
from humanbell.core import Store  # noqa: E402
from humanbell.desktop import Desktop  # noqa: E402

out = Path(sys.argv[1]).resolve()
out.mkdir(parents=True, exist_ok=True)


def save(d, n):
    (out / (n + ".json")).write_text(json.dumps(d.view(), ensure_ascii=False), encoding="utf8")


with TemporaryDirectory(dir=out) as tmp:
    s = Store(Path(tmp))
    d = Desktop(s)
    save(d, "empty")
    project = projects.start(
        s,
        "HumanBell 桌面版发布",
        "交付能直接发的发布素材，先保留草稿。",
        [
            {"id": "concept", "owner": "ai", "title": "写两套标题和开场白"},
            {
                "id": "pick",
                "owner": "human",
                "title": "选一句自己会点开的标题",
                "after": ["concept"],
            },
            {"id": "test", "owner": "ai", "title": "核对导出尺寸与字幕时间"},
            {
                "id": "cut",
                "owner": "ai",
                "title": "按选中的标题整理发布包",
                "after": ["pick", "test"],
            },
            {"id": "sound", "owner": "human", "title": "听一遍开场，确认说法", "after": ["cut"]},
            {"id": "final", "owner": "ai", "title": "交回最终标题、封面与短片", "after": ["sound"]},
        ],
    )
    pid = project["id"]
    projects.record(s, pid, "concept", "写好了两种讲法。一个讲自己的经历，一个直接讲产品。")
    call, _ = s.create(
        "哪句标题你会点开？",
        "你的选择会决定开场和视频封面。",
        "选一句，或者写一个更像你的说法。",
        "我来匹配封面，整理好整套文案。",
        project_id=pid,
        step_id="pick",
        context="短片剪好了，正在核对字幕时间。",
        tiny_action="凭第一感觉选 A 或 B",
        tiny_expect="选 A 或 B 就行。",
        options=["我把自己做成了 AI 能调用的工具", "现在，AI 也能调用我了"],
        tiny_options=["A", "B"],
        seconds=30,
    )
    save(d, "call")
    cid = call["id"]
    projects.record(s, pid, "test", "视频 32 秒，15 段字幕，时长与画面匹配。")
    s.act(cid, 1, "shrink")
    save(d, "tiny")
    s.act(cid, 2, "reply", "A")
    save(d, "reply")
    s.finish(cid, "已选 A「我把自己做成了 AI 能调用的工具」。竖版封面和第一段文案已经配好。")
    projects.record(s, pid, "cut", "已把两版短片、封面和文案放进同一个发布包。")
    save(d, "receipt")
    s.create(
        "确认最后一个镜头的旁白是否自然？" * 11,
        "这里有一些需要你真实观察的情况。" * 12,
        "哪几个词需要改？",
        "我会按你的意见改写。",
        project_id=pid,
        step_id="sound",
        options=[
            "暂时没有要改的地方",
            "开头听着不顺，需要把句子再分开一些，重新试一遍",
            "没听清楚最后几个字",
            "其他",
        ],
        seconds=45,
    )
    save(d, "long")
    d.close()
with TemporaryDirectory(dir=out) as tmp:
    s = Store(Path(tmp))
    d = Desktop(s)
    s.create(
        "Check the sound in the room",
        "The caption timing depends on this.",
        "What can you hear?",
        "I’ll prepare the next cut.",
        options=["Clear", "Too loud", "Needs captions"],
        seconds=30,
        tiny_action="Listen to one line",
        tiny_expect="Is it clear?",
    )
    save(d, "english")
    d.close()

with TemporaryDirectory(dir=out) as tmp:
    s = Store(Path(tmp))
    d = Desktop(s)
    c, _ = s.create(
        "片头这声「叮」留吗？",
        "两版片头只差这个音效。",
        "也可以写下别的想法。",
        "我来调整片头，再导出短片。",
        context="两个版本都剪好了。",
        options=["留着", "去掉"],
        seconds=10,
    )
    save(d, "short")
    s.act(c["id"], 1, "reply", "留着")
    save(d, "picked")
    s.finish(c["id"], "留着了，短片已导出。")
    save(d, "done")
    s.create(
        "门框有多宽？", "我会用来核对尺寸。", "告诉我厘米数…", "我来筛掉放不下的款式。", seconds=30
    )
    save(d, "free")
    d.close()
with TemporaryDirectory(dir=out) as tmp:
    s = Store(Path(tmp))
    d = Desktop(s)
    s.create(
        "Keep the opening ding?",
        "Both versions are ready.",
        "Either is fine.",
        "I’ll export the video.",
        options=["Keep it", "Cut it"],
        seconds=10,
    )
    save(d, "brief_en")
    d.close()

with TemporaryDirectory(dir=out) as tmp:
    s = Store(Path(tmp))
    d = Desktop(s)
    call = agent.delegate(
        s,
        action="跟场地方谈谈周六的报价",
        why="需要你当面了解场地条件，谈到真实报价。",
        brief="开场可以这样说\n我们周六想办一场 30 人的分享会，下午两点到五点，有合适的空间吗？\n\n① 投影和音响算在总价里吗？\n② 提前布场和超时怎么计费？\n③ 这个报价能保留到哪天？\n\n先带回条件，不替团队承诺。",
        context="我已列好 30 人活动的流程和预算表。",
        expect="带回档期、全包价和附加条件。",
        next_step="我用真实条件核算人均成本，整理场地比较表。",
        pocket="周六 14–17 点，30 人分享会。\n问总价、设备、布场、超时费、留档期限。先收集条件，不承诺预订。",
    )
    cid = call["id"]
    save(d, "field")
    s.act(cid, 1, "start")
    save(d, "doing")
    s.act(cid, 2, "waiting", "约好了，明天下午去看场地。")
    save(d, "pending")
    s.act(cid, 3, "question", "对方报了 1200，还要追问什么？")
    save(d, "asking")
    activities.assist(s, cid, 2, "问清投影是否另收费，提前布场算不算时间。")
    save(d, "advice")
    s.act(cid, 5, "reply", "周六有空。场租 1200，投影另收 300，可免费提前半小时布场。")
    save(d, "reported")
    s.finish(cid, "共 1500 元，每人 50 元。")
    save(d, "result")
    d.close()

with TemporaryDirectory(dir=out) as tmp:
    s = Store(Path(tmp))
    d = Desktop(s)
    agent.delegate(
        s,
        action="Talk to the venue manager",
        why="You can visit and get the actual terms.",
        brief="Ask for a room on Saturday and confirm all extra fees.",
        expect="Bring back a quote and the terms.",
        next_step="I’ll update the budget.",
        pocket="30 attendees, Saturday. Ask about the all-in price, equipment, and setup time.",
    )
    save(d, "field_en")
    d.close()
