#!/usr/bin/env python3
"""Tests for the iTerm agent status hook, its Claude/Codex wiring, the Herdr profile and the toolbelt panel.

Stdlib only, no network, no iTerm needed:

    python3 -m unittest discover -s tests -v

The hook is installed on every platform, so it must do nothing outside an iTerm tab.
Inside one it must target its own tab (iTerm's cc-status targeted the active tab).
"""
import asyncio
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
HOOK = REPO / "config" / "claude" / "hooks" / "agent-status"
SETTINGS_TEMPLATE = REPO / "config" / "claude" / "settings.json"
CODEX_HOOKS = REPO / "config" / "codex" / "hooks.json"
PANELS = REPO / "config" / "iterm2" / "herdr_panels.py"
PROFILE = REPO / "config" / "iterm2" / "herdr-profile.py"
MERGE_SCRIPT = REPO / "scripts" / "merge-claude-settings.py"
HOOK_CMD = "__HOME__/.claude/hooks/agent-status"


def load(path, name):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


class PlanTests(unittest.TestCase):
    """Hook event -> (status, detail, turn_open)."""

    def setUp(self):
        self.plan = load(HOOK, "agent_status").plan

    def test_turn_lifecycle(self):
        self.assertEqual(self.plan({"hook_event_name": "UserPromptSubmit"})[0], "working")
        self.assertEqual(self.plan({"hook_event_name": "Stop"}), ("done", "", False))

    def test_permission_needs_the_user(self):
        self.assertEqual(self.plan({"hook_event_name": "PermissionRequest", "tool_name": "Bash"})[0], "waiting")
        self.assertEqual(self.plan({"hook_event_name": "Notification", "notification_type": "permission_prompt"})[0], "waiting")
        self.assertIsNone(self.plan({"hook_event_name": "Notification", "notification_type": "idle_prompt"})[0])

    def test_codex_command_becomes_the_detail(self):
        status, detail, _ = self.plan({"hook_event_name": "PreToolUse", "tool_name": "shell",
                                       "tool_input": {"command": ["git", "status"]}})
        self.assertEqual((status, detail), ("working", "git status"))

    def test_codex_interrupt_is_idle(self):
        self.assertEqual(self.plan({"hook_event_name": "Interrupt"})[0], "idle")

    def test_exit_clears_but_clear_does_not(self):
        self.assertEqual(self.plan({"hook_event_name": "SessionEnd", "reason": "prompt_input_exit"})[0], "")
        self.assertIsNone(self.plan({"hook_event_name": "SessionEnd", "reason": "clear"})[0])


class HookProcessTests(unittest.TestCase):
    """Run the hook as Claude/Codex would, with a fake it2 that records its calls."""

    def run_hook(self, payload, iterm_session=None, args=()):
        with tempfile.TemporaryDirectory() as home:
            calls = Path(home) / "calls"
            it2 = Path(home) / ".config" / "iterm2" / "it2"
            it2.parent.mkdir(parents=True)
            it2.write_text(f'#!/bin/sh\necho "$@" >> "{calls}"\n')
            it2.chmod(0o755)
            env = {"HOME": home, "PATH": os.environ.get("PATH", "/usr/bin:/bin")}
            if iterm_session:
                env["ITERM_SESSION_ID"] = iterm_session
            result = subprocess.run([sys.executable, "-I", str(HOOK), *args], input=json.dumps(payload),
                                    env=env, capture_output=True, text=True, timeout=20)
            self.assertEqual(result.returncode, 0, result.stderr)
            return calls.read_text() if calls.exists() else ""

    def test_outside_iterm_it_does_nothing(self):
        self.assertEqual(self.run_hook({"hook_event_name": "UserPromptSubmit", "cwd": "/repo"}), "")

    def test_inside_iterm_it_targets_its_own_tab(self):
        calls = self.run_hook({"hook_event_name": "Stop"}, iterm_session="w0t1p0:ABC-123")
        self.assertIn("set-status --session ABC-123 --status done", calls)

    def test_codex_outside_its_daemon_reports_and_marks_codex(self):
        calls = self.run_hook({"hook_event_name": "UserPromptSubmit", "cwd": "/repo"},
                              iterm_session="w0t1p0:ABC-123", args=("--agent", "codex"))
        self.assertIn("--status working", calls)
        # set-var is fire-and-forget, so it may land after the hook exits; the status call is synchronous.


class WiringTests(unittest.TestCase):
    def test_claude_template_runs_the_hook_on_status_events(self):
        hooks = json.loads(SETTINGS_TEMPLATE.read_text())["hooks"]
        for event in ("SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse",
                      "PermissionRequest", "Stop", "SessionEnd"):
            commands = [h["command"] for g in hooks[event] for h in g["hooks"]]
            self.assertIn(HOOK_CMD, commands, event)

    def test_codex_hooks_run_the_hook_as_codex(self):
        hooks = json.loads(CODEX_HOOKS.read_text())["hooks"]
        self.assertIn("Interrupt", hooks)
        for event, groups in hooks.items():
            for group in groups:
                for hook in group["hooks"]:
                    self.assertEqual(hook["command"], HOOK_CMD + " --agent codex", event)

    def test_merge_replaces_old_and_iterm_installer_hooks(self):
        merge = load(MERGE_SCRIPT, "merge_claude_settings")
        group = lambda cmd: {"hooks": [{"type": "command", "command": cmd}]}
        current = group("/home/me/.claude/hooks/agent-status")
        user = group("notify-send done")
        live = {"Stop": [group("/Users/me/.config/iterm2/agent-status"), user],
                "PreToolUse": [group("/Users/me/.config/iterm2/cc-status")]}
        merged = merge.merge_hooks(live, {"Stop": [current], "PreToolUse": [current]})
        self.assertEqual(merged["Stop"], [user, current])
        self.assertEqual(merged["PreToolUse"], [current])


class ProfileTests(unittest.TestCase):
    def test_hotkey_uses_unmodified_iso_section_key(self):
        generator = load(PROFILE, "herdr_profile")
        profile, = generator.build(generator.PAL)["Profiles"]
        self.assertTrue(profile["Has Hotkey"])
        self.assertEqual(profile["HotKey Key Code"], 10)
        self.assertEqual(profile["HotKey Modifier Flags"], 0)
        self.assertEqual(profile["HotKey Characters"], "§")
        self.assertEqual(profile["HotKey Characters Ignoring Modifiers"], "§")


class PanelGuardTests(unittest.TestCase):
    """The panel serves file listings and previews on 127.0.0.1: keep it inside the folder."""

    @classmethod
    def setUpClass(cls):
        sys.modules.setdefault("iterm2", types.ModuleType("iterm2"))  # only used once running in iTerm
        cls.panels = load(PANELS, "herdr_panels")

    def test_paths_cannot_leave_the_folder(self):
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / "a.txt").write_text("x")
            os.symlink("/etc", Path(root) / "out")
            self.assertIsNotNone(self.panels.inside(root, "a.txt"))
            self.assertIsNone(self.panels.inside(root, "../etc/passwd"))
            self.assertIsNone(self.panels.inside(root, "out/passwd"))

    def test_only_local_host_names_are_served(self):
        port = self.panels.PORT
        self.assertTrue(self.panels.host_ok({"host": f"127.0.0.1:{port}"}))
        self.assertFalse(self.panels.host_ok({"host": f"attacker.example:{port}"}))
        self.assertFalse(self.panels.host_ok({}))

    def test_git_marks_roll_up_to_folders_and_keep_deleted_entries(self):
        with tempfile.TemporaryDirectory() as root:
            git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=root,
                                            check=True, capture_output=True)
            for f in ("mixed/keep.txt", "mixed/gone.txt", "old/x.txt", "old/sub/y.txt"):
                (Path(root) / f).parent.mkdir(parents=True, exist_ok=True)
                (Path(root) / f).write_text("1")
            git("init", "-q")
            git("add", ".")
            git("commit", "-qm", "init")
            (Path(root) / "mixed/keep.txt").write_text("2")
            (Path(root) / "mixed/gone.txt").unlink()
            subprocess.run(["rm", "-r", str(Path(root) / "old")], check=True)
            (Path(root) / "new").mkdir()
            (Path(root) / "new/z.txt").write_text("1")
            self.panels.marks_cache.clear()
            marks, dirs = asyncio.run(self.panels.git_marks(root))
            self.assertEqual(marks, {"mixed/keep.txt": "M", "mixed/gone.txt": "D", "mixed": "M",
                                     "old/x.txt": "D", "old/sub/y.txt": "D", "old/sub": "D", "old": "D",
                                     "new/z.txt": "A", "new": "A"})
            gone = self.panels.deleted_children(marks, dirs)
            self.assertEqual(gone[""], [{"name": "old", "dir": True}])
            self.assertEqual(gone["mixed"], [{"name": "gone.txt", "dir": False}])
            self.assertEqual(sorted(g["name"] for g in gone["old"]), ["sub", "x.txt"])

    def test_a_conflict_marks_its_folders_u(self):
        marks, dirs = self.panels.roll_up({"a/b/c": "U", "a/d": "A"})
        self.assertEqual((marks["a"], marks["a/b"], dirs), ("U", "U", {"a", "a/b"}))


if __name__ == "__main__":
    unittest.main()
