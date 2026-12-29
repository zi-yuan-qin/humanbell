"""A human owns a whole assignment. No client can settle it with a progress note."""

import io
import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from humanbell import projects
from humanbell.activities import assist
from humanbell.agent import delegate
from humanbell.cli import main
from humanbell.core import Problem, Store, public_result
from humanbell.desktop import Desktop

TASK = {
    "action": "和场地方谈下周六的档期",
    "why": "需要你代表团队听现场条件",
    "brief": "问清设备、加时费和预留期限。先不签约。",
    "expect": "日期、全包报价、未确认项",
    "next_step": "我来核算总成本和备选方案。",
    "pocket": "30 人，问总价、加时费、预留期限。",
    "request_key": "venue-proof",
}


class ActivityTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.place = Path(scratch.name)
        self.now = 1781350000
        self.s = Store(self.place, clock=lambda: self.now)

    def test_fieldwork_across_restart_and_waiting_for_others(self):
        c = delegate(self.s, **TASK)
        cid = c["id"]
        self.assertEqual(c["phase"], "ready")
        self.assertEqual(c["step"]["options"], [])
        self.assertIsNone(c["step"]["seconds"])
        self.assertFalse(delegate(self.s, **TASK)["created"])
        self.assertEqual(c["expires_at"], self.now + 30 * 86400)
        doing = self.s.act(cid, 1, "start")
        self.now += 3 * 86400
        waiting = self.s.act(
            cid, doing["revision"], "waiting", "约到周二看场地，对方还在确认是否有音响。"
        )
        self.assertEqual(waiting["expires_at"], self.now + 30 * 86400)
        other = Store(self.place, clock=lambda: self.now)
        self.now += 2 * 86400
        now = public_result(other.collect(cid, 2, after_revision=doing["revision"]))
        self.assertIsNone(now["human_reply"])
        self.assertIsNone(now["read_by_agent_at"])
        self.assertEqual(now["phase"], "waiting_external")
        self.assertIn("音响", now["updates"][0]["text"])
        self.assertFalse(now["terminal"])
        with self.assertRaises(Problem):
            other.finish(cid, "还不能交付。")
        note = other.act(cid, waiting["revision"], "progress", "音响有，加收一百。")
        question = other.act(cid, note["revision"], "question", "超预算怎么谈？")
        self.assertEqual(other.wait(cid, 2)["question_id"], 3)
        advice = assist(self.s, cid, 3, "问能否按时段报价。")
        self.assertEqual(advice["phase"], "assisted")
        self.assertIsNone(advice["reply"])
        self.assertEqual(advice, assist(other, cid, 3, "问能否按时段报价。"))
        with self.assertRaises(Problem):
            assist(self.s, cid, 3, "篡改答复")
        with self.assertRaises(Problem):
            self.s.act(cid, question["revision"], "reply", "越过新的建议")
        given = other.act(cid, advice["revision"], "reply", "周六场地 800，投影 100。\\报价\\A.png")
        self.assertEqual(given["phase"], "delivered")
        read = public_result(self.s.collect(cid))
        self.assertEqual(read["read_by_agent_at"], self.now)
        self.assertEqual(len(read["updates"]), 4)
        final = other.finish(cid, "总价 900，剩余 100。")
        self.assertEqual(final["phase"], "returned")
        self.assertEqual(final["reply"], given["reply"])
        with self.assertRaises(Problem):
            self.s.act(cid, final["revision"], "progress", "迟到")
        other.act(cid, final["revision"], "forget")
        self.assertEqual(other.snapshot()["calls"], [])

    def test_project_keeps_dependencies_closed_until_real_work_and_result(self):
        p = projects.start(
            self.s,
            "见面会",
            "预算和走访",
            [
                {"id": "talk", "owner": "human", "title": "跟场地方谈"},
                {"id": "agenda", "owner": "ai", "title": "写流程"},
                {"id": "sheet", "owner": "ai", "title": "核算", "after": ["agenda", "talk"]},
            ],
        )
        pid = p["id"]
        c = delegate(self.s, **TASK, project_id=pid, step_id="talk")
        cid = c["id"]
        self.s.act(cid, 1, "progress", "微信上约到负责人了。")
        state = projects.record(self.s, pid, "agenda", "13:30 入场")
        self.assertEqual(state["ready_ai"], [])
        self.assertEqual(state["steps"][0]["updates"][0]["by"], "human")
        self.s.act(cid, 2, "question", "他们只愿报半天，怎么问？")
        state = projects.status(self.s, pid, collect=True)
        self.assertEqual(state["needs_help"], ["talk"])
        self.assertEqual(state["needs_follow_up"], [])
        self.assertIsNone(state["steps"][0]["human_reply"])
        with self.assertRaises(Problem):
            projects.record(self.s, pid, "talk", "假装已谈", True)
        help_msg = assist(self.s, cid, 2, "问清起止时间和超时计费。")
        self.assertEqual(projects.status(self.s, pid)["needs_help"], [])
        self.s.act(cid, help_msg["revision"], "reply", "下午 4 小时 980，超时另计。")
        self.assertEqual(projects.status(self.s, pid)["needs_follow_up"], ["talk"])
        self.assertFalse(projects.status(self.s, pid)["ready_ai"])
        self.s.finish(cid, "已整理半天报价，超时费待问。")
        self.assertEqual(projects.status(self.s, pid)["ready_ai"], ["sheet"])
        completed = projects.record(self.s, pid, "sheet", "四小时预算 980。")
        self.assertEqual(completed["status"], "completed")
        projects.forget(self.s, pid)
        self.assertEqual(self.s.snapshot()["calls"], [])

    def test_no_progress_as_completion_or_faked_support(self):
        with self.assertRaises(Problem):
            self.s.create(**TASK, options=["完成"])
        with self.assertRaises(Problem):
            self.s.create(**TASK, tiny_action="说好")
        cid = delegate(self.s, **TASK)["id"]
        for val in ["", "OK", "完成。", "已联系", "收到", "✓", "已完成"]:
            with self.assertRaises(Problem):
                self.s.act(cid, 1, "reply", val)
        with self.assertRaises(Problem):
            assist(self.s, cid, 1, "无请求的提醒")
        with self.assertRaises(Problem):
            self.s.act(cid, 1, "advice", "伪装 AI")
        self.s.act(cid, 1, "question", "需要帮忙")
        self.s.act(cid, 2, "waiting", "问题解决，等回电")
        with self.assertRaises(Problem):
            assist(self.s, cid, 1, "过时建议")
        snooze = self.s.act(cid, 3, "snooze", minutes=60)
        self.assertEqual(snooze["phase"], "waiting_external")
        self.now += 3700
        self.assertEqual(self.s.get(cid)["status"], "started")
        self.assertEqual(self.s.get(cid)["phase"], "waiting_external")
        self.s.act(cid, 5, "decline")
        with self.assertRaises(Problem):
            assist(self.s, cid, 1, "别再叫我了")
        self.assertEqual(self.s.get(cid)["status"], "declined")

    def test_bounded_journal_leaves_room_to_deliver(self):
        cid = delegate(self.s, **TASK)["id"]
        for i in range(16):
            self.s.act(cid, i + 1, "progress", "新" * 3000)
        with self.assertRaises(Problem):
            self.s.act(cid, 17, "question", "是否超长")
        reply = self.s.act(cid, 17, "reply", "谈判记录" * 2000)
        self.assertEqual(len(reply["reply"]), 8000)
        call = delegate(self.s, **dict(TASK, request_key="other", days=1))
        self.s.act(call["id"], 1, "question", "请帮我")
        self.now += 86401
        with self.assertRaises(Problem):
            assist(self.s, call["id"], 1, "已过时")
        self.assertEqual(self.s.get(call["id"])["phase"], "expired")

    def test_racing_final_and_assistance_have_one_winner(self):
        cid = delegate(self.s, **TASK)["id"]
        self.s.act(cid, 1, "question", "怎么问？")
        gate = threading.Barrier(2)

        def try_action(mode):
            gate.wait()
            try:
                if mode:
                    return self.s.act(cid, 2, "reply", "谈妥了，场地免费。")["phase"]
                return assist(self.s, cid, 1, "问清是否有附加费。")["phase"]
            except Problem as ex:
                return ex.code

        with ThreadPoolExecutor(max_workers=2) as ex:
            results = list(ex.map(try_action, [False, True]))
        self.assertIn("stale", results)
        self.assertIn(self.s.get(cid)["phase"], ("assisted", "delivered"))
        self.assertEqual(sum(x in ("assisted", "delivered") for x in results), 1)

    def test_cli_and_offline_pocket(self):
        f = self.place / "提纲.txt"
        f.write_text("第一个问题\r\n下一个问题", encoding="utf-8-sig", newline="")

        def cli(*args):
            out = io.StringIO()
            err = io.StringIO()
            with (
                patch.dict("os.environ", {"HUMANBELL_HOME": str(self.place)}),
                redirect_stdout(out),
                redirect_stderr(err),
            ):
                code = main(list(args))
            self.assertEqual(code, 0, err.getvalue())
            return json.loads(out.getvalue())

        self.s = Store(self.place)
        box = Desktop(self.s)
        self.addCleanup(box.close)
        c = cli(
            "humancall",
            "去访谈一位用户",
            "--why",
            "需要面对面倾听",
            "--expect",
            "带回观察",
            "--next",
            "我改方案",
            "--pocket",
            "请问上次怎么做的？",
            "--brief-file",
            str(f),
        )
        self.assertIn("\n", c["brief"])
        self.assertNotIn("pocket_code", c)
        cid = c["id"]
        self.assertNotIn("pocket_code", self.s.get(cid))
        card = box.view()["calls"][0]
        if card["pocket_code"]:
            self.assertTrue(
                all(len(row) == len(card["pocket_code"]) for row in card["pocket_code"])
            )
        box.dispatch(
            {"op": "act", "event": "question", "id": cid, "revision": 1, "value": "怎么开场？"}
        )
        q = cli("wait", cid, "--timeout", "1", "--after", "1")
        self.assertEqual(q["question_id"], 1)
        a = cli("assist", cid, "1", "先征得对方同意，再请他复盘。")
        self.assertEqual(a["updates"][-1]["by"], "agent")
        self.assertNotIn("pocket_code", a)
        cli("cancel", cid)
        self.assertNotIn("pocket_code", box.view()["calls"][0])
        self.assertEqual(box.codes, {})
