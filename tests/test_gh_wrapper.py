#!/usr/bin/env python3
"""Tests for config/bin/gh: the personal token is used only for chrisbruford/* repos.

A stub "real" gh after the wrapper on PATH prints the GH_TOKEN it got.
"""
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
WRAPPER = REPO / "config" / "bin" / "gh"

REAL_GH = """#!/bin/bash
if [[ "$1 $2 $3 $4" == "auth token --user chrisbruford" ]]; then echo personal-token; exit 0; fi
echo "token=${GH_TOKEN:-none}"
"""


class GhWrapperTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        wrap_dir, real_dir = self.tmp / "wrap", self.tmp / "real"
        wrap_dir.mkdir()
        real_dir.mkdir()
        (wrap_dir / "gh").write_bytes(WRAPPER.read_bytes())
        (real_dir / "gh").write_text(REAL_GH)
        for p in (wrap_dir / "gh", real_dir / "gh"):
            p.chmod(0o755)
        self.env = {"PATH": f"{wrap_dir}:{real_dir}:/usr/bin:/bin", "HOME": str(self.tmp)}
        self.cwd = self.tmp

    def run_gh(self, *args, env=None, cwd=None):
        out = subprocess.run(["gh", *args], env={**self.env, **(env or {})}, cwd=cwd or self.cwd,
                             capture_output=True, text=True, check=True)
        return out.stdout.strip()

    def git_repo(self, url):
        repo = self.tmp / "repo"
        repo.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=repo, check=True, env=self.env)
        subprocess.run(["git", "remote", "add", "origin", url], cwd=repo, check=True, env=self.env)
        return repo

    def test_personal_targets_get_personal_token(self):
        for args in (["pr", "list", "-R", "chrisbruford/dotfiles"],
                     ["pr", "list", "--repo=ChrisBruford/dotfiles"],
                     ["pr", "view", "https://github.com/chrisbruford/dotfiles/pull/1"],
                     ["api", "repos/chrisbruford/dotfiles/pulls"]):
            with self.subTest(args=args):
                self.assertEqual(self.run_gh(*args), "token=personal-token")

    def test_other_targets_keep_default(self):
        for args in (["pr", "list", "-R", "jigsawtechltd/ems"],
                     ["pr", "create", "-R", "jigsawtechltd/ems", "--body", "see https://github.com/chrisbruford/x"],
                     ["api", "user"]):
            with self.subTest(args=args):
                self.assertEqual(self.run_gh(*args), "token=none")

    def test_origin_remote_decides_when_no_repo_arg(self):
        self.assertEqual(self.run_gh("pr", "list", cwd=self.git_repo("git@github.com:chrisbruford/dotfiles.git")),
                         "token=personal-token")

    def test_work_origin_keeps_default(self):
        self.assertEqual(self.run_gh("pr", "list", cwd=self.git_repo("git@github.com:jigsawtechltd/ems.git")),
                         "token=none")

    def test_explicit_token_is_kept(self):
        self.assertEqual(self.run_gh("pr", "list", "-R", "chrisbruford/x", env={"GH_TOKEN": "mine"}), "token=mine")


if __name__ == "__main__":
    unittest.main()
