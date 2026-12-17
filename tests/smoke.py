"""Offline checks in a temporary home. Does not create chats or open a browser."""
from pathlib import Path
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

BASE = Path(__file__).resolve().parents[1]


class PortableSuite(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="codex-portable-")
        self.addCleanup(temp.cleanup)
        self.user = Path(temp.name).resolve() / "演示 用户"
        self.home = self.user / ".codex"
        self.skills = self.home / "skills"
        self.project = self.user / "预约 工具"
        self.env = dict(os.environ, HOME=str(self.user), USERPROFILE=str(self.user),
                        CODEX_HOME=str(self.home), PYTHONUTF8="1", PATH="")

    def command(self, script, *args, expected=0):
        run = subprocess.run([sys.executable, "-B", "-X", "utf8", str(script), *map(str, args)],
                             env=self.env, capture_output=True, encoding="utf-8")
        self.assertEqual(run.returncode, expected, run.stdout + run.stderr)
        return run.stdout

    def install(self, *args, **options):
        return self.command(BASE / "install.py", *args, **options)

    def test_install_and_start(self):
        self.install("--dry-run")
        self.assertFalse(self.home.exists())
        self.install("--check", expected=1)
        self.assertFalse(self.home.exists())
        self.install()
        self.assertIn("19/19", self.install("--check"))
        self.assertEqual(len(list(self.skills.glob("*/SKILL.md"))), 15)
        self.assertEqual(len(list((self.home / "project-start-addons").glob("*/SKILL.md"))), 4)
        refs = self.skills / "awesome-design-md/references"
        links = set(re.findall(r"\]\((design-md/[^)]+/DESIGN\.md)\)", (refs / "catalog.md").read_text("utf-8")))
        self.assertEqual(len(links), 134)
        self.assertEqual(links, {p.relative_to(refs).as_posix() for p in refs.rglob("DESIGN.md")})
        self.command(self.skills / "project-init/scripts/init_project.py",
                     "--target", self.project, "--name", "会议室", "--mode", "standard")
        self.assertTrue((self.project / "AGENTS.md").is_file())
        control = self.skills / "project-start/scripts/control.py"
        def ctl(*args, **options):
            return self.command(control, "--root", self.project, *args, **options)
        ctl("init", "--name", "会议室", "--goal", "多角色预约管理后台")
        self.assertIn("prd-builder", ctl("brief", "pm", "--round", "S1-R01"))
        ctl("brief", "dev", "--round", "S1-R01", expected=1)
        state = json.loads((self.project / "progress/主控/state.json").read_text("utf8"))
        self.assertEqual(state["rounds"][-1]["tag"], "S1-R01")
        # Simulate a locally edited skill and check that reinstallation preserves it.
        marker = self.skills / "grill-me/SKILL.md"
        marker.write_text("local version", encoding="utf8")
        self.install()
        self.assertEqual(marker.read_text("utf8"), "local version")
        self.assertIn("grill-me", self.install("--check", expected=1))

    def test_agents_directory(self):
        self.install("--agents")
        self.assertIn("19/19", self.install("--agents", "--check"))
        self.assertTrue((self.user / ".agents/skills/project-start/SKILL.md").is_file())
        self.assertFalse(self.skills.exists())


if __name__ == "__main__":
    unittest.main()
