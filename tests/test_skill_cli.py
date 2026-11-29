"""Tests for `tools/skill` remove and rejection-log warning behavior."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@unittest.skipIf(sys.platform == "win32", "tools/skill is a POSIX bash script")
class TestSkillCli(unittest.TestCase):
    def _init_temp_repo(self, tmp: Path) -> Path:
        repo = tmp / "repo"
        (repo / "tools").mkdir(parents=True)
        (repo / "skills" / "demo-skill").mkdir(parents=True)
        shutil.copy2(ROOT / "tools" / "skill", repo / "tools" / "skill")
        shutil.copy2(ROOT / "tools" / "skill-core", repo / "tools" / "skill-core")
        shutil.copy2(ROOT / "tools" / "build_catalog.py", repo / "tools" / "build_catalog.py")
        shutil.copytree(ROOT / "skillcatalog", repo / "skillcatalog")
        (repo / "skills" / "demo-skill" / "SKILL.md").write_text(
            "---\nname: demo-skill\ndescription: Use when testing removal.\n---\nBody\n",
            encoding="utf-8",
        )
        (repo / "sources.txt").write_text(
            "demo-skill   https://github.com/example/repo   abc1234\n",
            encoding="utf-8",
        )
        (repo / "core.txt").write_text("demo-skill\n", encoding="utf-8")
        (repo / ".gitignore").write_text("catalog/SKILL.md\ncatalog/LIBRARY.md\n__pycache__/\n", encoding="utf-8")

        env = {**os.environ, "HOME": str(tmp / "home")}
        (tmp / "home").mkdir()
        subprocess.run(["git", "init", "-q"], cwd=repo, check=True, env=env)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True, env=env)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True, env=env)
        subprocess.run(["git", "add", "."], cwd=repo, check=True, env=env)
        subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True, env=env)
        return repo

    def test_remove_with_confirmation_updates_files_and_commits_locally(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = self._init_temp_repo(tmp_path)
            env = {**os.environ, "HOME": str(tmp_path / "home"), "PAGER": "cat"}

            # Abort on non-'yes' confirmation
            aborted = subprocess.run(
                [str(repo / "tools" / "skill"), "remove", "demo-skill", "--reason", "redundant"],
                cwd=repo,
                input="no\n",
                text=True,
                capture_output=True,
                env=env,
            )
            self.assertEqual(aborted.returncode, 0)
            self.assertTrue((repo / "skills" / "demo-skill").exists())

            # Confirm removal
            res = subprocess.run(
                [str(repo / "tools" / "skill"), "remove", "demo-skill", "--reason", "redundant"],
                cwd=repo,
                input="yes\n",
                text=True,
                capture_output=True,
                env=env,
            )
            self.assertEqual(res.returncode, 0, msg=res.stderr)
            self.assertFalse((repo / "skills" / "demo-skill").exists())
            self.assertEqual((repo / "sources.txt").read_text(encoding="utf-8").strip(), "")
            self.assertEqual((repo / "core.txt").read_text(encoding="utf-8").strip(), "")
            rej = (repo / "rejected.txt").read_text(encoding="utf-8")
            self.assertRegex(rej, r"^demo-skill \| \d{4}-\d{2}-\d{2} \| redundant$")
            self.assertTrue((repo / "catalog" / "SKILL.md").is_file())
            self.assertNotIn("pushed.", res.stdout)

            log = subprocess.run(
                ["git", "log", "-1", "--pretty=%s"],
                cwd=repo,
                capture_output=True,
                text=True,
                check=True,
                env=env,
            )
            self.assertEqual(log.stdout.strip(), "remove demo-skill")

    def test_add_warns_when_skill_in_rejected_txt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = self._init_temp_repo(tmp_path)
            (repo / "rejected.txt").write_text(
                "other-skill | 2026-11-29 | already dropped\n",
                encoding="utf-8",
            )
            cache = tmp_path / "cache"
            upstream = cache / "example.com__org__repo"
            (upstream / "skills" / "other-skill").mkdir(parents=True)
            (upstream / "skills" / "other-skill" / "SKILL.md").write_text(
                "---\nname: other-skill\ndescription: Use when testing add.\n---\nBody\n",
                encoding="utf-8",
            )
            env = {
                **os.environ,
                "HOME": str(tmp_path / "home"),
                "SKILL_CACHE": str(cache),
                "PAGER": "cat",
            }
            subprocess.run(["git", "init", "-q"], cwd=upstream, check=True, env=env)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=upstream, check=True, env=env)
            subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=upstream, check=True, env=env)
            subprocess.run(["git", "add", "."], cwd=upstream, check=True, env=env)
            subprocess.run(["git", "commit", "-q", "-m", "upstream"], cwd=upstream, check=True, env=env)
            subprocess.run(["git", "fetch", "-q", ".", "HEAD"], cwd=upstream, check=True, env=env)

            # Use a fake `git` wrapper only for `fetch` so no network call is attempted.
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            real_git = shutil.which("git")
            fake_git = bin_dir / "git"
            fake_git.write_text(
                f"#!/usr/bin/env bash\nif [ \"${{3:-}}\" = \"fetch\" ]; then exit 0; fi\nexec {real_git} \"$@\"\n",
                encoding="utf-8",
            )
            fake_git.chmod(0o755)
            env["PATH"] = f"{bin_dir}:{env['PATH']}"

            res = subprocess.run(
                [str(repo / "tools" / "skill"), "add", "https://example.com/org/repo", "other-skill"],
                cwd=repo,
                input="no\n",
                text=True,
                capture_output=True,
                env=env,
            )
            self.assertEqual(res.returncode, 0, msg=res.stderr)
            self.assertIn("WARNING: 'other-skill' was previously rejected", res.stderr)


if __name__ == "__main__":
    unittest.main()
