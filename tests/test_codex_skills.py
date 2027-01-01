#!/usr/bin/env python3
"""Tests for where scripts/setup-codex.sh puts skills. Runs it in a throwaway home with a stub codex.

    python3 -m unittest discover -s tests -v
"""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SHARED = ["azure-ad-sso", "code-flow", "liberis-brand", "pr-merge-ready", "tracey"]
CODEX_ONLY = ["deliver", "tmux-deliver-agent"]


class CodexSkillsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.claude = self.home / ".claude" / "skills"
        self.agents = self.home / ".agents" / "skills"
        self.codex = self.home / ".codex" / "skills"
        for name in SHARED:
            self.skill(self.claude / name, "claude")
        stub = self.home / "bin" / "codex"
        stub.parent.mkdir()
        stub.write_text("#!/bin/sh\n")
        stub.chmod(0o755)

    def skill(self, folder, text):
        folder.mkdir(parents=True)
        (folder / "SKILL.md").write_text(text)

    def install(self):
        env = {"HOME": str(self.home), "PATH": f"{self.home / 'bin'}:{os.environ['PATH']}"}
        subprocess.run(["bash", str(REPO / "scripts" / "setup-codex.sh")], env=env, check=True,
                       capture_output=True, text=True, timeout=30)

    def replaced(self):
        return sorted((self.home / ".agents").glob("replaced-*/*/SKILL.md"))

    def test_skills_go_to_the_agents_folder(self):
        self.install()
        for name in SHARED:
            self.assertEqual(os.readlink(self.agents / name), str(self.claude / name))
        for name in CODEX_ONLY:
            self.assertFalse((self.agents / name).is_symlink())
            self.assertEqual((self.agents / name / "SKILL.md").read_bytes(),
                             (REPO / "config" / "codex" / "skills" / name / "SKILL.md").read_bytes())
        self.assertEqual(self.replaced(), [])

    def test_old_install_is_removed_and_other_skills_stay(self):
        self.codex.mkdir(parents=True)
        for name in SHARED:
            (self.codex / name).symlink_to(self.claude / name)
        for name in CODEX_ONLY:
            self.skill(self.codex / name, "old copy")
        self.skill(self.codex / ".system", "built in")
        self.skill(self.agents / "decide-ticket", "imported")
        self.install()
        self.assertEqual([p.name for p in self.codex.iterdir()], [".system"])
        self.assertEqual((self.agents / "decide-ticket" / "SKILL.md").read_text(), "imported")
        self.assertEqual((self.claude / "tracey" / "SKILL.md").read_text(), "claude")

    def test_a_real_folder_is_moved_aside_once(self):
        self.skill(self.agents / "tracey", "imported")
        self.install()
        self.install()
        self.assertEqual(os.readlink(self.agents / "tracey"), str(self.claude / "tracey"))
        self.assertEqual([p.read_text() for p in self.replaced()], ["imported"])

    def test_a_skill_claude_links_from_the_agents_folder_is_kept(self):
        (self.claude / "tracey" / "SKILL.md").unlink()
        (self.claude / "tracey").rmdir()
        self.skill(self.agents / "tracey", "the only copy")
        (self.claude / "tracey").symlink_to(self.agents / "tracey")
        self.install()
        self.assertEqual((self.claude / "tracey" / "SKILL.md").read_text(), "the only copy")


if __name__ == "__main__":
    unittest.main()
