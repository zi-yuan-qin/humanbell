import http.client
import json
import threading
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from humanbell import activities, agent
from humanbell.core import Store
from humanbell.webserver import ASSETS, Inbox


class InboxTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Store(Path(tmp.name))
        self.c = self.store.create(
            "Press the switch", "Try the lamp", "Is it on?", "I will write a short listing."
        )[0]
        self.h = Inbox(self.store)
        self.addCleanup(self.h.server_close)
        t = threading.Thread(
            target=self.h.serve_forever, kwargs={"poll_interval": 0.03}, daemon=True
        )
        t.start()
        self.addCleanup(self.h.shutdown)
        self.headers = {
            "Origin": self.h.url,
            "Authorization": "Bearer " + self.h.token,
            "Content-Type": "application/json",
        }

    def send(self, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.h.server_port, timeout=4)
        try:
            raw = json.dumps(body).encode() if isinstance(body, (dict, list)) else body
            c.request(
                "GET" if body is None else "POST",
                path,
                raw,
                headers=self.headers if headers is None else headers,
            )
            r = c.getresponse()
            return r.status, dict(r.getheaders()), r.read()
        finally:
            c.close()

    def test_assets_are_served_without_private_data(self):
        for path in ASSETS:
            with self.subTest(path=path):
                status, headers, data = self.send(path, headers={})
                self.assertEqual(status, 200)
                self.assertGreater(len(data), 40)
                self.assertNotIn(self.h.token.encode(), data)
                self.assertNotIn(self.c["id"].encode(), data)
                self.assertEqual(headers["X-Frame-Options"], "DENY")
                self.assertNotIn("Access-Control-Allow-Origin", headers)
        self.assertEqual(self.send("/inbox.sqlite3")[0], 404)

    def test_private_origin_and_access(self):
        for headers in (
            {},
            {"Authorization": "Bearer invalid"},
            self.headers | {"Origin": "https://example.org"},
            self.headers | {"Host": "example.org"},
            self.headers | {"Sec-Fetch-Site": "cross-site"},
        ):
            with self.subTest(headers=list(headers)):
                self.assertEqual(self.send("/api/inbox", headers=headers)[0], 403)
        self.assertFalse(self.store.is_online())
        self.assertEqual(
            self.send("/api/act", {}, {"Authorization": self.headers["Authorization"]})[0], 403
        )

    def test_early_rejection_keeps_the_error_readable(self):
        for missing in ("Origin", "Authorization"):
            headers = {k: v for k, v in self.headers.items() if k != missing}
            for size in (2, 9000, 32000):
                status, _, data = self.send("/api/act", b"x" * size, headers)
                self.assertEqual(status, 403)
                self.assertEqual(json.loads(data)["error"], "unauthorized")
        self.assertEqual(self.store.get(self.c["id"]), self.c)

    def test_inbox_flow_and_stale_tab(self):
        status, _, data = self.send("/api/inbox")
        self.assertEqual(status, 200)
        self.assertTrue(self.store.is_online())
        c = json.loads(data)["calls"][0]
        body = {"id": c["id"], "revision": c["revision"], "event": "reply", "value": "亮了，暖黄光"}
        self.assertEqual(self.send("/api/act", body)[0], 200)
        self.assertEqual(self.send("/api/act", body)[0], 409)
        self.assertEqual(self.store.get(c["id"])["reply"], body["value"])
        self.store.finish(c["id"], "Wrote a draft.")
        self.assertEqual(
            json.loads(self.send("/api/inbox")[2])["calls"][0]["receipt"], "Wrote a draft."
        )
        self.assertEqual(self.send("/api/clear", {})[0], 400)
        self.assertEqual(self.send("/api/clear", {"confirm": "clear-history"})[0], 200)
        self.assertEqual(self.store.snapshot()["calls"], [])

    def test_background_change_is_visible_without_a_browser_timer(self):
        timer = threading.Timer(0.12, self.store.cancel, args=(self.c["id"],))
        timer.start()
        self.addCleanup(timer.join)
        code, _, data = self.send(
            "/api/inbox", headers=self.headers | {"X-HumanBell-Since": self.c["id"] + ".1"}
        )
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(data)["calls"][0]["status"], "cancelled")

    def test_fieldwork_round_trip_and_full_size_utf8_result(self):
        call = agent.delegate(
            self.store,
            action="访谈",
            why="需要听到本人经历",
            brief="先取得同意。",
            expect="带回匿名原话",
            next_step="整理访谈卡",
            pocket="听经历，记原话。",
        )
        cid = call["id"]

        def post(revision, event, value):
            body = json.dumps(
                {"id": cid, "revision": revision, "event": event, "value": value},
                ensure_ascii=False,
            ).encode("utf8")
            code, _, data = self.send("/api/act", body)
            return code, json.loads(data)

        self.assertEqual(post(1, "reply", "收到。")[1]["error"], "need_outcome")
        code, state = post(1, "waiting", "在等回复")
        self.assertEqual(code, 200)
        self.assertEqual(state["phase"], "waiting_external")
        self.assertIsNone(state["reply"])
        state = post(2, "question", "对方不愿留姓名怎么办？")[1]
        activities.assist(self.store, cid, state["question_id"], "保持匿名。")
        stale = post(3, "reply", "迟到的旧消息")
        self.assertEqual(stale[0], 409)
        snapshot = json.loads(self.send("/api/inbox")[2])
        current = next(c for c in snapshot["calls"] if c["id"] == cid)
        self.assertEqual(current["phase"], "assisted")
        self.assertEqual(len(current["updates"]), 3)
        self.assertNotIn("pocket_code", current)
        outcome = "匿名笔记" * 2000
        self.assertEqual(post(current["revision"], "reply", outcome)[0], 200)
        self.assertEqual(self.store.collect(cid)["reply"], outcome)
        self.store.finish(cid, "访谈卡已生成")
        final = json.loads(self.send("/api/inbox")[2])
        self.assertEqual(next(c for c in final["calls"] if c["id"] == cid)["phase"], "returned")

    def test_bad_input_does_not_change_state(self):
        for data in (
            b"not-json",
            {},
            [],
            {"id": None, "revision": 1, "event": "reply"},
            {"id": self.c["id"], "revision": True, "event": "reply", "value": 7},
        ):
            self.assertEqual(self.send("/api/act", data)[0], 400)
        self.assertEqual(self.send("/api/act", b"x" * 33000)[0], 413)
        self.assertEqual(
            self.send("/api/act", {}, self.headers | {"Content-Type": "text/plain"})[0], 415
        )
        self.assertEqual(self.store.get(self.c["id"]), self.c)
