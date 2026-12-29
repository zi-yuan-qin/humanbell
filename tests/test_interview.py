import tempfile
import unittest
from pathlib import Path

from examples.interview import follow
from humanbell.core import Problem, Store


class InterviewExample(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.output = self.root / "field"
        self.store = Store(self.root / "inbox")

    def begin(self):
        self.store.snapshot(pulse=True)
        self.assertEqual(follow(self.store, self.output), "ready")
        self.assertTrue((self.output / "brief.html").is_file())
        self.assertTrue((self.output / "comparison.html").is_file())
        self.assertEqual(follow(self.store, self.output), "ready")
        calls = self.store.snapshot()["calls"]
        self.assertEqual(len(calls), 1)
        return calls[0]["id"]

    def test_restart_support_and_factual_report(self):
        cid = self.begin()
        s = Store(self.root / "inbox")
        s.act(cid, 1, "waiting", "还没约到合适的人。")
        self.assertEqual(follow(s, self.output), "waiting_external")
        s.act(cid, 2, "question", "对方不愿录音，怎么办？")
        self.assertEqual(follow(s, self.output), "assisted")
        latest = s.get(cid)
        self.assertEqual(latest["updates"][-1]["event"], "advice")
        self.assertIn("尊重", latest["updates"][-1]["text"])
        self.assertFalse((self.output / "interview.html").exists())
        s.act(cid, latest["revision"], "reply", "他后来找同事一起写。 <b>摘录</b>")
        self.assertEqual(follow(s, self.output), "completed")
        self.assertEqual(follow(s, self.output), "completed")
        report = (self.output / "interview.html").read_text(encoding="utf8")
        self.assertIn("找同事一起写", report)
        self.assertIn("&lt;b&gt;", report)
        self.assertNotIn("<b>摘录", report)
        self.assertNotIn("录音", report)
        self.assertTrue(s.get(cid)["receipt"].endswith("interview.html"))
        self.assertEqual(len(s.snapshot()["calls"]), 1)

    def test_decline_is_respected(self):
        cid = self.begin()
        self.store.act(cid, 1, "decline")
        self.assertEqual(follow(self.store, self.output), "declined")
        self.assertEqual(follow(self.store, self.output), "cancelled")
        self.assertFalse((self.output / "interview.html").exists())

    def test_no_inbox_no_task_and_preserve_existing_work(self):
        with self.assertRaises(Problem):
            follow(self.store, self.output)
        self.assertFalse(self.output.exists())
        self.store.snapshot(pulse=True)
        self.output.mkdir()
        guide = self.output / "brief.html"
        guide.write_bytes(b"previous")
        with self.assertRaises(Problem):
            follow(self.store, self.output)
        self.assertEqual(guide.read_bytes(), b"previous")
        self.assertFalse(self.store.snapshot()["calls"])
