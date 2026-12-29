import json
import os
import subprocess
import sys
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from humanbell.agent import ring
from humanbell.core import CAPACITY, RETENTION_DAYS, Problem, Store, public_result


def request(**changes):
    return {
        "action": "看看台灯有几种光色",
        "expect": "看见了哪些光色？",
        "why": "文案需要真实观察",
        "next_step": "我来写文案",
        "seconds": 30,
        "options": ["暖光", "白光"],
        "tiny_action": "按一下开关",
        "tiny_expect": "亮了吗？",
        "tiny_options": ["亮", "没亮"],
    } | changes


class StoreTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.now = 1790000000.0
        self.s = Store(self.directory, clock=lambda: self.now)

    def new(self, **changes):
        return self.s.create(**request(**changes))[0]

    def act(self, c, event, value="", minutes=10):
        return self.s.act(c["id"], c["revision"], event, value, minutes)

    def test_real_partial_handoff(self):
        c = self.new()
        self.assertEqual(c["status"], "offered")
        started = self.act(c, "start")
        self.now += 200
        self.assertEqual(self.s.get(c["id"])["status"], "started")
        smaller = self.act(started, "shrink")
        self.assertIsNone(smaller["started_at"])
        reply = self.act(smaller, "reply", "  亮了，暖黄光。  ")
        result = public_result(self.s.wait(c["id"], 0))
        self.assertEqual(result["human_reply"], "亮了，暖黄光。")
        self.assertTrue(result["terminal"])
        self.assertEqual(result["mode"], "tiny")
        self.assertEqual(result["step"], c["tiny"])
        saved = self.s.finish(c["id"], "可亮。其他档位没试过。")
        self.assertEqual(saved["reply"], reply["reply"])
        self.assertEqual(self.s.finish(c["id"], saved["receipt"]), saved)
        with self.assertRaises(Problem):
            self.s.finish(c["id"], "改写结果")
        with self.assertRaises(Problem):
            self.s.cancel(c["id"])
        self.assertEqual(Store(self.directory, lambda: self.now).get(c["id"]), saved)

    def test_status_is_not_implicit_success(self):
        c = self.new()
        self.assertFalse(public_result(self.s.wait(c["id"], 0))["terminal"])
        with self.assertRaises(Problem):
            self.s.finish(c["id"], "done")
        with self.assertRaises(Problem):
            self.act(c, "reply", "   ")
        self.assertIsNone(self.s.get(c["id"])["reply"])
        blocked = self.act(c, "block", "不在手边")
        self.assertEqual(blocked["status"], "blocked")
        self.assertEqual(self.s.finish(c["id"], "暂时留空")["status"], "blocked")

    def test_retire_and_forget(self):
        c = self.new(request_key="a")
        with self.assertRaises(Problem):
            self.act(c, "forget")
        d = self.act(c, "decline")
        for f in (lambda: self.s.finish(c["id"], "no"), lambda: self.act(d, "start")):
            with self.assertRaises(Problem):
                f()
        self.assertEqual(self.act(d, "forget"), {"forgotten": True})
        with self.assertRaises(Problem):
            self.s.get(c["id"])
        other = self.new()
        cancelled = self.s.cancel(other["id"])
        self.assertEqual(self.s.cancel(other["id"]), cancelled)
        self.assertEqual(self.s.clear_history(), 1)
        self.assertFalse(self.s.snapshot()["calls"])

    def test_snoozing_never_extends_deadline(self):
        c = self.new(ttl_minutes=15)
        with self.assertRaises(Problem):
            self.act(c, "snooze", minutes=15)
        sleeping = self.act(c, "snooze")
        self.assertEqual(self.s.wait(c["id"], 10)["status"], "snoozed")
        with self.assertRaises(Problem):
            self.act(sleeping, "reply", "not allowed yet")
        self.now += 601
        woken = self.s.get(c["id"])
        self.assertEqual(woken["status"], "offered")
        self.assertIsNone(woken["snoozed_until"])
        self.now += 299
        self.assertEqual(self.s.get(c["id"])["status"], "expired")
        with self.assertRaises(Problem):
            self.act(woken, "reply", "too late")

    def test_manual_wake_preserves_smaller_step(self):
        c = self.act(self.new(), "shrink")
        woken = self.act(self.act(c, "snooze"), "wake")
        self.assertEqual(woken["mode"], "tiny")
        self.assertEqual(woken["status"], "offered")
        with self.assertRaises(Problem):
            self.act(woken, "shrink")

    def test_retry_key_and_open_dedup(self):
        c = self.new(request_key="project:t1")
        self.assertEqual((c, False), self.s.create(**request(request_key="project:t1")))
        with self.assertRaises(Problem):
            self.new(request_key="project:t1", why="a different task")
        self.act(c, "decline")
        self.assertEqual(self.new(request_key="project:t1")["status"], "declined")
        a = self.new()
        self.assertEqual(a, self.new())
        self.s.cancel(a["id"])
        self.assertNotEqual(a["id"], self.new()["id"])

    def test_no_key_alias_across_agents(self):
        a, b = self.new(request_key="task-A"), self.new(request_key="task-B")
        self.assertNotEqual(a["id"], b["id"])
        self.act(a, "reply", "A")
        self.assertIsNone(self.s.get(b["id"])["reply"])

    def test_one_focus_capacity_and_history(self):
        calls = [self.new(request_key=str(i)) for i in range(CAPACITY)]
        with self.assertRaises(Problem) as full:
            self.new(request_key="overflow")
        self.assertEqual(full.exception.code, "full")
        self.act(calls[1], "start")
        self.assertEqual(self.s.snapshot()["calls"][0]["id"], calls[1]["id"])
        with self.assertRaises(Problem):
            self.act(calls[2], "start")
        self.act(calls[0], "snooze")
        self.assertEqual(self.s.snapshot()["calls"][-1]["id"], calls[0]["id"])
        self.act(calls[2], "decline")
        self.assertTrue(self.new(request_key="overflow"))
        self.assertEqual(self.s.clear_history(), 1)
        self.assertEqual(len(self.s.snapshot()["calls"]), CAPACITY)

    def test_retention(self):
        c = self.new()
        self.act(c, "reply", "文字")
        self.now += (RETENTION_DAYS + 1) * 86400
        self.assertEqual(self.s.snapshot()["calls"], [])

    def test_concurrent_duplicate_delivered_once(self):
        def create(_):
            return self.s.create(**request(request_key="same"))

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(create, range(16)))
        self.assertEqual(sum(int(r[1]) for r in results), 1)
        self.assertEqual(len({r[0]["id"] for r in results}), 1)

    def test_concurrent_tabs_do_not_overwrite(self):
        c = self.new()

        def submit(value):
            try:
                return self.act(c, "reply", value)["reply"]
            except Problem as error:
                return error.code

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(submit, ["one", "two"]))
        self.assertEqual(results.count("stale"), 1)
        self.assertIn(self.s.get(c["id"])["reply"], results)

    def test_wait_can_be_resumed_across_instances(self):
        c = self.new()
        other = Store(self.directory, lambda: self.now)
        t = threading.Thread(target=lambda: (time.sleep(0.05), self.act(c, "reply", "亮了")))
        t.start()
        self.assertEqual(other.wait(c["id"], 4)["reply"], "亮了")
        t.join()

    def test_readiness_is_recent_contact_only(self):
        self.assertFalse(self.s.is_online())
        self.s.snapshot()
        self.assertFalse(self.s.is_online())
        self.s.snapshot(pulse=True)
        self.assertTrue(ring(self.s, **request())["inbox_recently_seen"])
        self.now += 19
        self.assertFalse(self.s.is_online())

    def test_validation(self):
        for changes in (
            {"action": " "},
            {"why": "\x1b"},
            {"options": "test"},
            {"tiny_seconds": 31},
            {"seconds": True},
            {"seconds": 0},
            {"seconds": 601},
            {"tiny_action": ""},
            {"options": ["A", " A "]},
            {"options": list("123456")},
            {"ttl_minutes": 0},
            {"tiny_expect": 4},
            {"expect": "x" * 221},
            {"request_key": "\ud800"},
        ):
            with self.subTest(changes=changes), self.assertRaises(Problem):
                self.new(**changes)
        self.assertFalse(self.s.snapshot()["calls"])


class CliTests(unittest.TestCase):
    def test_chat_mode_is_read_only_and_cli_is_json(self):
        with TemporaryDirectory() as folder:
            env = {**os.environ, "HUMANBELL_HOME": str(Path(folder) / "test")}

            def run(*args):
                return subprocess.run(
                    [sys.executable, "-m", "humanbell", *args],
                    env=env,
                    capture_output=True,
                    encoding="utf8",
                    timeout=10,
                )

            dry = run("ready")
            self.assertFalse(json.loads(dry.stdout)["inbox_recently_seen"])
            self.assertFalse(Path(env["HUMANBELL_HOME"]).exists())
            call = run(
                "call", "读一下", "--why", "看不到", "--expect", "一个数字", "--next", "我填表"
            )
            self.assertEqual(call.returncode, 0, call.stderr)
            cid = json.loads(call.stdout)["id"]
            self.assertEqual(
                json.loads(run("wait", cid, "--timeout", "0").stdout)["step"]["action"], "读一下"
            )
            self.assertEqual(json.loads(run("cancel", cid).stdout)["status"], "cancelled")
            self.assertEqual(json.loads(run("status", "missing").stderr)["error"], "missing")
