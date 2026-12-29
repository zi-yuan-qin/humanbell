import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.build_skill import assemble, install
from tools.demo import ROOT, build


class DistributionTests(unittest.TestCase):
    def test_github_demo_matches_the_runtime(self):
        page = build()
        self.assertEqual((ROOT / "docs/index.html").read_text(encoding="utf8"), page)
        self.assertIn('data-mode="demo"', page)
        self.assertIn("connect-src 'none'", page)
        self.assertIn("data:image/webp;base64", page)
        self.assertNotIn("<script src=", page)

    def test_skill_is_standalone_and_reinstall_is_non_destructive(self):
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch)
            package = assemble(path)
            dest = path / "isolated" / "skills"
            install(package, dest)
            entry = dest / "humanbell" / "scripts" / "bell.py"
            with self.assertRaises(SystemExit):
                install(package, dest)
            env = {**os.environ, "HUMANBELL_HOME": str(path / "data")}
            ready = subprocess.check_output(
                [sys.executable, "-I", str(entry), "ready"],
                cwd=path,
                env=env,
                encoding="utf8",
                timeout=10,
            )
            self.assertFalse(json.loads(ready)["inbox_recently_seen"])
            self.assertFalse((path / "data").exists())
            self.assertTrue((entry.parent / "vendor/humanbell/web/bell.svg").is_file())
