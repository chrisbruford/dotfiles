#!/usr/bin/env python3
"""Tests for install.sh cloud mode (Claude Code cloud sessions on claude.ai/code).

Stdlib only, no network: every external command install.sh reaches is a stub
on PATH that logs its arguments.

    python3 -m unittest discover -s tests -v

In a cloud session the harness owns the git identity and commit signing, and
Claude runs commands in bash and starts language servers from its own PATH,
which never reads ~/.zshrc. Cloud mode applies only the Claude Code config and
the tools its plugins need, and links those tools onto a PATH directory.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
INSTALL = REPO / "install.sh"

STUBS = {
    "git": "",
    "sudo": "",
    "usermod": "",
    "chsh": "",
    "apt-get": "",
    "brew": "",  # macOS takes the brew path where Linux takes apt-get
    "defaults": "",
    "pipx": textwrap.dedent(
        """\
        if [ "$*" = "install tldr" ]; then
          mkdir -p "$HOME/.local/bin"
          printf '#!/bin/sh\\n' > "$HOME/.local/bin/tldr"
          chmod +x "$HOME/.local/bin/tldr"
        fi
        """
    ),
    "curl": "",
    "claude": "",
    "zsh": "",
    "node": 'if [ "$1" = "-v" ]; then echo v22.0.0; fi',
    "npm": textwrap.dedent(
        """\
        prefix=""
        while [ $# -gt 0 ]; do
          if [ "$1" = "--prefix" ]; then prefix="$2"; fi
          shift
        done
        if [ -n "$prefix" ]; then
          mkdir -p "$prefix/bin"
          for tool in typescript-language-server tsserver pyright-langserver; do
            printf '#!/bin/sh\\n' > "$prefix/bin/$tool"
            chmod +x "$prefix/bin/$tool"
          done
        fi
        """
    ),
    "dotnet": textwrap.dedent(
        """\
        if [ "$1 $2" = "tool install" ]; then
          mkdir -p "$HOME/.dotnet/tools/.store"
          printf '#!/bin/sh\\n' > "$HOME/.dotnet/tools/csharp-ls"
          chmod +x "$HOME/.dotnet/tools/csharp-ls"
        fi
        """
    ),
}


class InstallRun:
    """Runs install.sh against a temp HOME with stubbed commands."""

    def __init__(self, test):
        tmp = tempfile.TemporaryDirectory()
        test.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.home = root / "home"
        self.bin_dir = root / "bin"
        self.stub_dir = root / "stubs"
        self.log_dir = root / "logs"
        self.path = os.pathsep.join(
            [str(self.stub_dir), os.path.dirname(sys.executable), "/usr/bin", "/bin"]
        )
        for d in (self.home, self.bin_dir, self.stub_dir, self.log_dir):
            d.mkdir()
        for name, body in STUBS.items():
            self.stub(name, body)

    def stub(self, name, body):
        stub = self.stub_dir / name
        stub.write_text(
            f'#!/bin/bash\necho "$*" >> "{self.log_dir}/{name}.log"\n{body}\n'
        )
        stub.chmod(0o755)

    def run(self, *args, extra_env=None):
        env = {
            "HOME": str(self.home),
            "PATH": self.path,
            "SHELL": "/bin/bash",
            "DOTFILES_BIN_DIR": str(self.bin_dir),
        }
        env.update(extra_env or {})
        return subprocess.run(
            ["bash", str(INSTALL), *args],
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )

    def calls(self, name):
        log = self.log_dir / f"{name}.log"
        return log.read_text().splitlines() if log.exists() else []


class CloudModeTests(unittest.TestCase):
    def setUp(self):
        self.install = InstallRun(self)

    def assert_cloud_install(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        home = self.install.home

        # The harness owns git identity and signing; personal shell setup is skipped.
        self.assertEqual(self.install.calls("git"), [])
        for name in ("sudo", "usermod", "chsh", "apt-get", "brew", "pipx", "curl"):
            self.assertEqual(self.install.calls(name), [], name)
        for dotfile in (".zshrc", ".zsh_aliases", ".p10k.zsh", ".bashrc"):
            self.assertFalse((home / dotfile).exists(), dotfile)

        # The Claude Code config and plugins are applied.
        self.assertTrue((home / ".claude" / "CLAUDE.md").is_file())
        self.assertTrue((home / ".claude" / "skills").is_dir())
        settings = json.loads((home / ".claude" / "settings.json").read_text())
        self.assertIn("spec-deliver@spec-deliver", settings["enabledPlugins"])
        installs = self.install.calls("claude")
        self.assertIn(
            "plugin install spec-deliver --marketplace chrisbruford/spec-deliver -y",
            installs,
        )

    def test_cloud_flag_applies_only_claude_config_and_tools(self):
        self.assert_cloud_install(self.install.run("--cloud"))

    def test_claude_code_remote_turns_on_cloud_mode(self):
        self.assert_cloud_install(self.install.run(extra_env={"CLAUDE_CODE_REMOTE": "true"}))

    def test_language_servers_are_linked_onto_path(self):
        result = self.install.run("--cloud")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        home = self.install.home
        expected = {
            "typescript-language-server": home / ".npm-global" / "bin" / "typescript-language-server",
            "pyright-langserver": home / ".npm-global" / "bin" / "pyright-langserver",
            "csharp-ls": home / ".dotnet" / "tools" / "csharp-ls",
        }
        for name, target in expected.items():
            link = self.install.bin_dir / name
            self.assertTrue(link.is_symlink(), name)
            self.assertEqual(Path(os.readlink(link)), target)
        self.assertFalse((self.install.bin_dir / ".store").exists())

    def test_existing_binary_on_path_is_not_replaced(self):
        existing = self.install.bin_dir / "tsserver"
        existing.write_text("#!/bin/sh\necho system\n")

        result = self.install.run("--cloud")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(existing.is_symlink())
        self.assertIn("echo system", existing.read_text())


class DefaultModeTests(unittest.TestCase):
    def setUp(self):
        self.install = InstallRun(self)
        custom = self.install.home / ".oh-my-zsh" / "custom"
        (custom / "themes" / "powerlevel10k").mkdir(parents=True)
        (custom / "plugins" / "zsh-autosuggestions").mkdir(parents=True)

    def test_default_mode_still_sets_identity_and_shell(self):
        install = self.install
        result = install.run()

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("config --global user.name Chris Bruford", install.calls("git"))
        self.assertTrue((install.home / ".zshrc").is_file())
        self.assertIn("# dotfiles: exec zsh", (install.home / ".bashrc").read_text())
        self.assertEqual(list(install.bin_dir.iterdir()), [])

    def test_default_mode_installs_tldr_only_when_missing(self):
        install = self.install
        tldr_is_missing = shutil.which("tldr", path=install.path) is None

        for _ in range(2):
            result = install.run()
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

        expected_calls = ["install tldr"] if tldr_is_missing else []
        self.assertEqual(install.calls("pipx"), expected_calls)
        self.assertEqual(
            (install.home / ".local" / "bin" / "tldr").is_file(), tldr_is_missing
        )

    def test_macos_bootstraps_homebrew_once_and_uses_it_in_setup(self):
        install = self.install
        prefix = install.home / "Homebrew prefix"
        install.path = os.pathsep.join([str(install.stub_dir), "/usr/bin", "/bin"])
        (install.stub_dir / "python3").symlink_to(sys.executable)
        (install.stub_dir / "brew").unlink()
        install.stub("uname", "echo Darwin")
        install.stub(
            "curl",
            textwrap.dedent(
                """\
                cat <<'INSTALLER'
                mkdir -p "$HOMEBREW_PREFIX/bin"
                printf '#!/bin/bash\\nexit 0\\n' > "$HOMEBREW_PREFIX/bin/brew"
                chmod +x "$HOMEBREW_PREFIX/bin/brew"
                INSTALLER
                """
            ),
        )
        install.stub(
            "node",
            'command -v brew > "$HOME/brew-path"\necho v22.0.0',
        )

        for _ in range(2):
            result = install.run(extra_env={"HOMEBREW_PREFIX": str(prefix)})
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(
                (install.home / "brew-path").read_text().strip(),
                str(prefix / "bin" / "brew"),
            )

        self.assertEqual(
            install.calls("curl"),
            ["-fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh"],
        )


class ArgumentTests(unittest.TestCase):
    def test_unknown_argument_is_refused(self):
        install = InstallRun(self)

        result = install.run("--clod")

        self.assertEqual(result.returncode, 2)
        self.assertIn("--clod", result.stderr)
        self.assertEqual(install.calls("git"), [])


if __name__ == "__main__":
    unittest.main()
