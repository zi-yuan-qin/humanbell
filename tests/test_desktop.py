"""Private native transport without a GUI, browser, or live user data."""

import io
import json
import tempfile
import unittest
from pathlib import Path

from humanbell import projects
from humanbell.agent import readiness, ring
from humanbell.core import Problem, Store
from humanbell.desktop import Desktop, run

ACTION = {
    "action": "看一次片头",
    "why": "需要真机的反馈",
    "expect": "说一个看得清的字",
    "next_step": "我改字幕字号",
    "context": "第一版片头已经导出",
}


class DesktopTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.now = 2_000_000_000
        self.store = Store(Path(tmp.name), clock=lambda: self.now)
        self.host = Desktop(self.store)
        self.addCleanup(self.host.close)

    def act(self, c, event, value=""):
        return self.host.dispatch(
            {"op": "act", "id": c["id"], "revision": c["revision"], "event": event, "value": value}
        )

    def test_gui_registration_and_disconnect_preserve_a_browser(self):
        self.assertFalse(readiness(self.store)["desktop_recently_seen"])
        self.host.view()
        self.assertTrue(readiness(self.store)["desktop_recently_seen"])
        self.now += 3
        self.store.snapshot(pulse=True)
        self.host.close()
        self.assertFalse(readiness(self.store)["desktop_recently_seen"])
        self.assertTrue(readiness(self.store)["inbox_recently_seen"])

    def test_freshness_and_local_invalidation_across_processes(self):
        old = self.host.view()
        self.assertTrue(self.host.view(old["tag"])["same"])
        other = Store(self.store.path.parent, clock=lambda: self.now)
        c = ring(other, **ACTION)
        new = self.host.view(old["tag"])
        self.assertEqual(new["calls"][0]["id"], c["id"])
        self.assertTrue(self.host.view(new["tag"])["same"])
        self.now += 22
        self.assertFalse(readiness(other)["desktop_recently_seen"])
        self.host.view()
        self.assertTrue(readiness(other)["desktop_recently_seen"])

    def test_true_pickup_no_implicit_completion(self):
        c = ring(self.store, **ACTION)
        state = self.act(c, "reply", "示例\r\nD:\\草稿\\第一版.mp4")
        reply = state["calls"][0]
        self.assertIsNone(reply.get("read_by_agent_at"))
        self.assertEqual(self.store.get(c["id"])["reply"], "示例\nD:\\草稿\\第一版.mp4")
        self.assertTrue(self.host.view(state["tag"])["same"])
        self.now += 2
        read = self.store.collect(c["id"], 1)
        self.assertEqual(read["read_by_agent_at"], self.now)
        self.assertEqual(self.host.view(state["tag"])["calls"][0]["revision"], read["revision"])
        self.now += 1
        self.assertEqual(self.store.collect(c["id"]), read)
        self.assertIsNone(read["receipt"])
        self.store.finish(c["id"], "大了一号")
        self.assertEqual(self.host.view()["calls"][0]["receipt"], "大了一号")

    def test_desktop_project_deletion_and_recovery(self):
        p = projects.start(
            self.store,
            "原型",
            "确认适配情况",
            [{"id": "screen", "title": "核对显示", "owner": "human"}],
        )
        pid = p["id"]
        c = ring(self.store, **ACTION, project_id=pid, step_id="screen")
        self.assertEqual(self.host.view()["calls"][0]["project_name"], "原型")
        self.act(c, "reply", "看到第三行")
        projects.overview(self.store)
        self.assertIsNone(self.store.get(c["id"]).get("read_by_agent_at"))
        collected = projects.status(self.store, pid, collect=True)
        self.assertEqual(collected["needs_follow_up"], ["screen"])
        self.assertTrue(self.store.get(c["id"])["read_by_agent_at"])
        self.store.finish(c["id"], "已加大字号")
        self.assertEqual(self.host.view()["projects"][0]["status"], "completed")
        self.assertEqual(self.host.dispatch({"op": "forget_project", "id": pid})["projects"], [])
        self.assertEqual(self.host.view()["calls"], [])

    def test_cancel_project_keeps_record(self):
        pid = projects.start(
            self.store,
            "原型",
            "确认适配情况",
            [{"id": "screen", "title": "核对显示", "owner": "human"}],
        )["id"]
        ring(self.store, **ACTION, project_id=pid, step_id="screen")
        with self.assertRaises(Problem):
            self.host.dispatch({"op": "forget_project", "id": pid})
        new = self.host.dispatch({"op": "cancel_project", "id": pid})
        self.assertEqual(new["calls"][0]["status"], "cancelled")
        self.assertEqual(new["projects"][0]["status"], "cancelled")

    def test_untrusted_and_stale_messages_do_not_commit(self):
        c = ring(self.store, **ACTION)
        self.act(c, "snooze")
        with self.assertRaises(Problem):
            self.act(c, "reply", "stale")
        with self.assertRaises(Problem):
            self.host.dispatch({"op": "unknown"})
        self.assertIsNone(self.store.get(c["id"])["reply"])
        incoming = io.StringIO('[]\n{"op":"untrusted"}\nnot_json\n{"op":"sync"}\n')
        outgoing = io.StringIO()
        run(self.store, incoming, outgoing)
        rows = [json.loads(x) for x in outgoing.getvalue().splitlines()]
        self.assertEqual([r["ok"] for r in rows], [False, False, False, True])
        self.assertEqual(rows[-1]["calls"][0]["status"], "snoozed")
