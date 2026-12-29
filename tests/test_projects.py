import json
import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from humanbell import projects
from humanbell.core import RETENTION_DAYS, Problem, Store, public_result


def step(sid, owner="ai", *after):
    return {"id": sid, "title": f"Step {sid}", "owner": owner, "after": list(after)}


def request(**changes):
    return {
        "action": "查看尺寸和颜色",
        "why": "写介绍时只采用实测内容",
        "expect": "尺寸和颜色是什么？",
        "next_step": "我来改草稿",
        "tiny_action": "只看颜色",
        "tiny_expect": "是什么颜色？",
    } | changes


class ProjectTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.now = 1790000000.0
        self.store = Store(self.path, lambda: self.now)

    def start(self, *steps, key=""):
        return projects.start(self.store, "介绍", "写一份真实的介绍", list(steps), key)

    def ring(self, pid, sid="ask", **changes):
        return self.store.create(**request(project_id=pid, step_id=sid, **changes))[0]

    def respond(self, call, event="reply", value="青色"):
        return self.store.act(call["id"], call["revision"], event, value)

    def test_multiple_handoffs_and_restart_with_partial_observation(self):
        plan = [
            step("finish", "ai", "check", "draft"),
            step("outline"),
            step("ask", "human", "outline"),
            step("draft"),
            step("check", "human", "ask"),
        ]
        p = self.start(*plan, key="project")
        pid = p["id"]
        self.assertEqual(p["ready_ai"], ["outline", "draft"])
        self.assertEqual(p["ready_human"], [])
        with self.assertRaises(Problem):
            self.ring(pid)
        with self.assertRaises(Problem):
            self.ring(pid, "draft")
        with self.assertRaises(Problem):
            projects.record(self.store, pid, "finish", "too early")
        p = projects.record(self.store, pid, "outline", "提纲已完成")
        self.assertEqual(p["ready_human"], ["ask"])
        self.assertEqual(self.start(*plan, key="project"), p)
        c = self.ring(pid, context="提纲已完成", request_key="project:ask")
        public = public_result(c)
        self.assertEqual(public["project_name"], "介绍")
        self.assertEqual(public["project_id"], pid)
        self.assertEqual(public["step_id"], "ask")
        self.assertEqual(public["context"], "提纲已完成")
        self.now += 10
        p = projects.record(self.store, pid, "draft", "完成独立草稿")
        self.assertEqual(p["steps"][2]["state"], "offered")
        tiny = self.respond(self.respond(c, "start"), "shrink")
        self.now += 10
        self.respond(tiny)
        other = Store(self.path, lambda: self.now)
        p = projects.status(other, pid)
        self.assertEqual(p["updated_at"], self.now)
        self.assertEqual(p["needs_follow_up"], ["ask"])
        self.assertEqual(p["ready_human"], [])
        self.assertEqual(p["steps"][2]["state"], "answered")
        self.assertEqual(p["steps"][2]["human_reply"], "青色")
        self.assertEqual(p["steps"][2]["mode"], "tiny")
        self.assertEqual(p["steps"][2]["step"], c["tiny"])
        self.assertEqual(p["steps"][2]["context"], "提纲已完成")
        with self.assertRaises(Problem):
            self.ring(pid, "check")
        for adapted in (True, False):
            with self.assertRaises(Problem):
                projects.record(other, pid, "ask", "跳过", adapted)
        other.finish(c["id"], "已写上青色，尺寸保留为空。")
        p = projects.status(self.store, pid)
        self.assertEqual(p["steps"][2]["state"], "done")
        self.assertEqual(p["steps"][2]["output"], "已写上青色，尺寸保留为空。")
        self.assertEqual(p["ready_human"], ["check"])
        next_call = self.ring(pid, "check")
        self.respond(next_call, value="无误")
        self.store.finish(next_call["id"], "已核对")
        self.assertEqual(projects.status(other, pid)["ready_ai"], ["finish"])
        p = projects.record(other, pid, "finish", "最终稿")
        self.assertEqual(p["status"], "completed")
        self.assertEqual(projects.record(other, pid, "finish", "最终稿"), p)
        self.assertEqual(projects.overview(other), [p])
        self.assertEqual(self.start(*plan, key="project"), p)
        with self.assertRaises(Problem):
            projects.record(other, pid, "finish", "改写")
        with self.assertRaises(Problem):
            projects.cancel(other, pid)
        with self.assertRaises(Problem):
            self.start(step("another"), key="project")

    def test_each_gap_requires_explicit_fallback(self):
        for gap in projects.GAPS:
            with self.subTest(gap=gap):
                p = self.start(step("ask", "human"), step("draft", "ai", "ask"))
                pid = p["id"]
                c = self.ring(pid, ttl_minutes=1)
                if gap == "blocked":
                    self.respond(c, "block", "看不到")
                    self.store.finish(c["id"], "这次不写颜色了。")
                elif gap == "declined":
                    self.respond(c, "decline")
                elif gap == "cancelled":
                    self.store.cancel(c["id"])
                elif gap == "expired":
                    self.now += 60
                elif gap == "missing":
                    self.respond(self.respond(c), "forget")
                p = projects.status(self.store, pid)
                self.assertEqual(p["steps"][0]["state"], gap)
                self.assertEqual(p["blocked"], ["ask"])
                self.assertEqual(p["ready_ai"], [])
                self.assertEqual(p["status"], "active")
                with self.assertRaises(Problem):
                    self.ring(pid, request_key="new:" + gap)
                with self.assertRaises(Problem):
                    projects.record(self.store, pid, "ask", "假设成功")
                with self.assertRaises(Problem):
                    projects.record(self.store, pid, "draft", "跳过", True)
                p = projects.record(self.store, pid, "ask", "省略颜色", True)
                self.assertEqual(p, projects.record(self.store, pid, "ask", "省略颜色", True))
                self.assertEqual(p["steps"][0]["state"], "adapted")
                self.assertEqual(p["blocked"], [])
                self.assertEqual(p["ready_ai"], ["draft"])
                p = projects.record(self.store, pid, "draft", "没有颜色的介绍")
                self.assertEqual(p["status"], "completed_with_gaps")

    def test_one_unfinished_handoff_per_project(self):
        pid = self.start(step("ask", "human"), step("other", "human"), step("ai"))["id"]
        c = self.ring(pid)
        for event, state in (
            ("start", "started"),
            ("snooze", "snoozed"),
            ("wake", "offered"),
            ("reply", "answered"),
        ):
            c = self.respond(c, event)
            p = projects.status(self.store, pid)
            self.assertEqual(p["steps"][0]["state"], state)
            self.assertEqual(p["ready_ai"], ["ai"])
            self.assertEqual(p["ready_human"], [])
            with self.assertRaises(Problem):
                self.ring(pid, "other")
            with self.assertRaises(Problem):
                projects.record(self.store, pid, "ask", "绕过", True)
        replay = self.store.create(**request(project_id=pid, step_id="ask"))
        self.assertEqual(replay, (c, False))
        self.store.finish(c["id"], "已写好")
        self.assertEqual(projects.status(self.store, pid)["ready_human"], ["other"])
        self.assertNotEqual(self.ring(pid, "other")["id"], c["id"])

    def test_cancel_and_forget_are_scoped_to_one_project(self):
        a = self.start(step("ask", "human"), step("do"))["id"]
        b = self.start(step("ask", "human"))["id"]
        c = self.respond(self.ring(a), "snooze")
        other = self.ring(b)
        with self.assertRaises(Problem):
            projects.forget(self.store, a)
        p = projects.cancel(self.store, a)
        self.assertEqual(p["status"], "cancelled")
        self.assertEqual(projects.cancel(self.store, a), p)
        self.assertEqual(p["ready_ai"], [])
        self.assertEqual(p["blocked"], [])
        self.assertEqual(self.store.get(c["id"])["status"], "cancelled")
        self.assertEqual(self.store.get(other["id"]), other)
        with self.assertRaises(Problem):
            projects.record(self.store, a, "do", "too late")
        with self.assertRaises(Problem):
            self.respond(c)
        self.assertEqual(projects.forget(self.store, a), {"forgotten": True})
        with self.assertRaises(Problem):
            self.store.get(c["id"])
        with self.assertRaises(Problem):
            projects.status(self.store, a)
        self.respond(other)
        p = projects.cancel(self.store, b)
        self.assertEqual(p["steps"][0]["human_reply"], "青色")
        self.assertEqual(p["needs_follow_up"], [])
        with self.assertRaises(Problem):
            self.store.finish(other["id"], "too late")
        self.assertIsNone(self.store.get(other["id"])["receipt"])

    def test_erasure_does_not_copy_replies_or_undo_a_delivered_receipt(self):
        pid = self.start(step("ask", "human"), step("next", "ai", "ask"))["id"]
        c = self.respond(self.ring(pid), value="unique private reply")
        self.store.finish(c["id"], "private result")
        with self.store._transaction() as db:
            for table in ("projects", "project_steps"):
                rows = db.execute(f"SELECT * FROM {table}").fetchall()
                self.assertNotIn("unique private reply", repr(rows))
                self.assertNotIn("private result", repr(rows))
        self.assertEqual(self.store.clear_history(), 1)
        p = projects.status(self.store, pid)
        self.assertEqual(p["steps"][0]["state"], "done")
        self.assertEqual(p["ready_ai"], ["next"])
        self.assertIsNone(p["steps"][0]["output"])
        self.assertNotIn("unique private reply", repr(p))
        self.assertNotIn("private result", repr(p))
        projects.record(self.store, pid, "next", "完成")
        self.assertEqual(self.store.clear_history(), 0)
        self.assertEqual(projects.status(self.store, pid)["status"], "completed")

    def test_retention_and_missing_reply(self):
        done = self.start(step("ask", "human"))["id"]
        finished = self.respond(self.ring(done))
        self.store.finish(finished["id"], "完成")
        cancelled = self.start(step("ai"))["id"]
        projects.cancel(self.store, cancelled)
        active = self.start(step("ask", "human"))["id"]
        pending = self.respond(self.ring(active))
        self.now += (RETENTION_DAYS + 1) * 86400
        with self.assertRaises(Problem):
            self.store.finish(pending["id"], "expired data")
        rows = projects.overview(self.store)
        self.assertEqual([p["id"] for p in rows], [active])
        self.assertEqual(rows[0]["steps"][0]["state"], "missing")
        self.assertEqual(rows[0]["blocked"], ["ask"])
        self.assertEqual(rows[0]["updated_at"], self.now)
        for c in (finished, pending):
            with self.assertRaises(Problem):
                self.store.get(c["id"])
        with self.store._transaction() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM project_steps").fetchone(), (1,))

    def test_erasure_surfaces_missing_handoffs_without_reopening_closed_projects(self):
        for bulk in (False, True):
            pid = self.start(step("ask", "human"))["id"]
            reply = self.respond(self.ring(pid))
            self.now += 1
            other = self.start(step("newer"))["id"]
            self.assertEqual(projects.overview(self.store)[0]["id"], other)
            self.now += 1
            if bulk:
                self.assertEqual(self.store.clear_history(), 1)
            else:
                self.respond(reply, "forget")
            latest = projects.overview(self.store)[0]
            self.assertEqual(latest["id"], pid)
            self.assertEqual(latest["updated_at"], self.now)
            self.assertEqual(latest["blocked"], ["ask"])
            self.assertEqual(latest["needs_follow_up"], [])
            with self.assertRaises(Problem):
                self.store.finish(reply["id"], "too late")
            projects.record(self.store, pid, "ask", "缺失观察", adapted=True)
            self.assertEqual(projects.status(self.store, pid)["status"], "completed_with_gaps")

    def test_idempotent_and_conflicting_concurrent_requests(self):
        def start(_):
            return self.start(step("ask", "human"), step("other", "human"), key="shared")["id"]

        with ThreadPoolExecutor(max_workers=6) as pool:
            ids = list(pool.map(start, range(12)))
            self.assertEqual(len(set(ids)), 1)
            pid = ids[0]
            spec = request(project_id=pid, step_id="ask", request_key="shared:ask")
            results = list(pool.map(lambda _: self.store.create(**spec), range(12)))
            self.assertEqual(sum(created for _, created in results), 1)
            self.assertEqual(len({call["id"] for call, _ in results}), 1)
        for change in ({"step_id": "other"}, {"context": "改写"}, {"request_key": "new"}):
            with self.assertRaises(Problem):
                self.store.create(**(spec | change))
        self.assertEqual(len(self.store.snapshot()["calls"]), 1)

    def test_parallel_human_branches_and_concurrent_ai_results(self):
        pid = self.start(step("a", "human"), step("b", "human"), step("c"))["id"]

        def run(key):
            try:
                if key in ("a", "b"):
                    self.ring(pid, key)
                else:
                    projects.record(self.store, pid, "c", key)
                return True
            except Problem:
                return False

        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(run, ["a", "b", "first", "second"]))
        self.assertEqual(sum(results[:2]), 1)
        self.assertEqual(sum(results[2:]), 1)
        p = projects.status(self.store, pid)
        self.assertEqual(p["steps"][2]["output"], "first" if results[2] else "second")
        self.assertEqual(len(self.store.snapshot()["calls"]), 1)

    def test_binding_rolls_back_if_call_insert_fails(self):
        pid = self.start(step("ask", "human"))["id"]
        with self.store._transaction() as db:
            db.execute("""CREATE TRIGGER reject_call BEFORE INSERT ON calls
                BEGIN SELECT RAISE(ABORT, 'test failure'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.ring(pid)
        self.assertEqual(projects.status(self.store, pid)["ready_human"], ["ask"])
        self.assertEqual(self.store.snapshot()["calls"], [])

    def test_receipt_and_completion_share_one_transaction(self):
        pid = self.start(step("ask", "human"))["id"]
        reply = self.respond(self.ring(pid))
        with self.store._transaction() as db:
            db.execute("""CREATE TRIGGER reject_completion BEFORE UPDATE OF status ON projects
                BEGIN SELECT RAISE(ABORT, 'test failure'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.finish(reply["id"], "actual result")
        self.assertEqual(self.store.get(reply["id"]), reply)
        self.assertEqual(projects.status(self.store, pid)["needs_follow_up"], ["ask"])

    def test_finish_racing_project_cancellation_has_one_winner(self):
        pid = self.start(step("ask", "human"))["id"]
        reply = self.respond(self.ring(pid))

        def run(action):
            try:
                if action == "finish":
                    self.store.finish(reply["id"], "finished")
                else:
                    projects.cancel(self.store, pid)
                return "ok"
            except Problem as exc:
                return exc.code

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(run, ["finish", "cancel"]))
        self.assertCountEqual(results, ["ok", "closed"])
        finished = results[0] == "ok"
        self.assertEqual(self.store.get(reply["id"])["receipt"], "finished" if finished else None)
        state = projects.status(self.store, pid)["status"]
        self.assertEqual(state, "completed" if finished else "cancelled")

    def test_validation_and_reverse_order_graph(self):
        invalid = [
            [],
            [step("a")] * 2,
            [step("a", "ai", "a")],
            [step("a", "ai", "b"), step("b", "human", "a")],
            [step("a", "ai", "unknown")],
            [step("a", "ai", "b", "b"), step("b")],
            [step("bad", "other")],
            [step("")],
            [step("a") | {"state": "done"}],
            [step("a") | {"after": "b"}],
            [None],
            [step(str(i)) for i in range(49)],
        ]
        for steps in invalid:
            with self.subTest(steps=steps), self.assertRaises(Problem):
                self.start(*steps)
        self.assertEqual(projects.overview(self.store), [])
        p = self.start(*(step(str(i), "ai", str(i - 1)) for i in range(47, 0, -1)), step("0"))
        self.assertEqual(p["ready_ai"], ["0"])
        for change in (
            {"project_id": p["id"]},
            {"step_id": "0"},
            {"project_id": "  ", "step_id": "  "},
            {"context": "a" * 401},
            {"project_id": p["id"], "step_id": "missing"},
        ):
            with self.assertRaises(Problem):
                self.store.create(**request(**change))
        for value in ("", "a" * 4001, None):
            with self.assertRaises(Problem):
                projects.record(self.store, p["id"], "0", value)
        with self.assertRaises(Problem):
            projects.record(self.store, p["id"], "0", "a", adapted=1)
        self.assertEqual(self.store.snapshot()["calls"], [])

    def test_recent_projects_are_bounded_and_sorted_by_activity(self):
        ids = [self.start(step("task"))["id"] for _ in range(projects.OVERVIEW_LIMIT + 1)]
        self.assertEqual([p["id"] for p in projects.overview(self.store)], ids[:0:-1])
        self.now += 1
        projects.record(self.store, ids[0], "task", "完成")
        self.assertEqual(projects.overview(self.store)[0]["id"], ids[0])

    def test_upgrade_preserves_v1_call_data_spec_and_retries(self):
        spec = request(request_key="original")
        call = self.respond(self.store.create(**spec)[0])
        for key in ("project_name", "project_id", "step_id", "context"):
            call.pop(key, None)
        with self.store._transaction() as db:
            db.execute("DROP TABLE project_steps")
            db.execute("DROP TABLE projects")
            db.execute("UPDATE calls SET data=?", (json.dumps(call),))
            raw_spec = json.loads(db.execute("SELECT spec FROM calls").fetchone()[0])
            self.assertEqual(set(raw_spec), {"why", "next_step", "step", "tiny", "ttl_minutes"})
        other = Store(self.path, lambda: self.now)
        self.assertEqual(other.create(**spec), (call, False))
        self.assertEqual(public_result(other.get(call["id"]))["project_id"], "")
        self.assertEqual(other.finish(call["id"], "完成")["reply"], "青色")
        self.assertEqual(projects.overview(other), [])
