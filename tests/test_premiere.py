"""Exercise the offline project example with synthetic responses in a temporary store."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from examples import premiere
from humanbell import projects
from humanbell.core import Store
from humanbell.desktop import Desktop


class PremiereTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.store = Store(self.folder)
        box = Desktop(self.store)
        self.addCleanup(box.close)
        box.pulse()

    def drive(self, project_id=None):
        with contextlib.redirect_stdout(io.StringIO()):
            return premiere.run(self.store, self.folder, project_id, timeout=0)

    def active(self):
        return next(c for c in self.store.snapshot()["calls"] if c["status"] == "offered")

    def test_builder_resumes_two_calls_and_escapes_titles(self):
        self.drive()
        a = self.active()
        pid = a["project_id"]
        state = projects.status(self.store, pid)
        self.assertEqual(state["steps"][2]["state"], "done")
        self.assertEqual(a["step_id"], "pick")
        self.store.act(a["id"], a["revision"], "reply", "<example> 演示 🎬")
        self.drive(pid)
        b = self.active()
        self.assertEqual(b["step_id"], "sound")
        self.assertEqual(b["project_id"], pid)
        self.store.act(b["id"], b["revision"], "reply", "留着")
        exported = self.drive(pid)
        markup = exported.read_text(encoding="utf8")
        self.assertIn("data:audio/wav;base64,", markup)
        self.assertIn("&lt;example&gt; 演示 🎬", markup)
        self.assertNotIn("<example>", markup)
        self.assertEqual(self.drive(pid), exported)
        self.assertEqual(projects.status(self.store, pid)["status"], "completed")
        self.assertEqual(len(self.store.snapshot()["calls"]), 2)
        self.assertFalse("data:audio/" in premiere.compose("安静", False))

    def test_decline_preserves_choice(self):
        self.drive()
        c = self.active()
        self.store.act(c["id"], c["revision"], "decline")
        self.drive(c["project_id"])
        self.assertEqual(self.store.get(c["id"])["status"], "declined")
        self.assertEqual(projects.status(self.store, c["project_id"])["status"], "cancelled")
        self.assertFalse(list(self.folder.glob("*.html")))
