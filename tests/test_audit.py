"""Unit tests for `skillcatalog audit`."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from skillcatalog.audit import audit_skills, run_audit  # noqa: E402


class TestAudit(unittest.TestCase):
    def test_errors_cause_nonzero_exit_and_detect_bad_frontmatter(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skills = Path(tmp) / "skills"
            bad_name = skills / "folder-a"
            bad_name.mkdir(parents=True)
            (bad_name / "SKILL.md").write_text(
                "---\nname: wrong-name\n---\n\nBody\n",
                encoding="utf-8",
            )
            bad_yaml = skills / "folder-b"
            bad_yaml.mkdir(parents=True)
            (bad_yaml / "SKILL.md").write_text("No frontmatter here.\n", encoding="utf-8")

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = run_audit(skills, as_json=True)
            self.assertEqual(rc, 1)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["summary"]["error_count"], 3)
            self.assertIn("heuristic hints", payload["note"].lower())

    def test_warnings_dangling_orphans_ext_deps_and_risk_hints_exit_zero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skills = Path(tmp) / "skills"
            sdir = skills / "my-skill"
            sdir.mkdir(parents=True)
            (sdir / "orphan.md").write_text("unused\n", encoding="utf-8")
            long_desc = "Checks security settings across repositories. " * 11  # > 400 chars, no when-to-use cue
            body = (
                "See [missing doc](references/missing.md) and `$ECC_ROOT/scripts/run.sh`.\n"
                "Also check the `other-skill` skill.\n"
                "Run `npx -y foo` or `curl https://example.com` and `eval(x)`.\n"
                + ("filler line\n" * 2000)  # > 5000 est tokens
            )
            (sdir / "SKILL.md").write_text(
                f"---\nname: my-skill\ndescription: {long_desc}\n---\n\n{body}",
                encoding="utf-8",
            )

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = run_audit(skills, as_json=False)
            self.assertEqual(rc, 0)
            out = buf.getvalue()
            self.assertIn("heuristic hints", out.lower())

            items = audit_skills(skills)
            self.assertEqual(len(items), 1)
            item = items[0]
            self.assertEqual(item.errors, [])
            self.assertEqual(len(item.warnings), 3)
            self.assertEqual(item.dangling_refs, ["references/missing.md"])
            self.assertEqual(item.orphan_files, ["orphan.md"])
            self.assertIn("env path: $ECC_ROOT/scripts/run.sh", item.external_deps)
            self.assertIn("missing sibling skill: other-skill", item.external_deps)
            self.assertEqual(item.risk_flags, ["curl", "eval", "npx"])
            self.assertTrue(any(m.flag == "curl" and m.file == "SKILL.md" and "curl" in m.snippet for m in item.risk_matches))
            self.assertIn("HINT (curl) SKILL.md:", out)

    def test_cli_audit_handles_non_utf8_stdout_without_crashing(self) -> None:
        from skillcatalog.cli import main as cli_main

        with tempfile.TemporaryDirectory() as tmp:
            skills = Path(tmp) / "skills"
            sdir = skills / "unicode-hint"
            sdir.mkdir(parents=True)
            (sdir / "SKILL.md").write_text(
                "---\nname: unicode-hint\ndescription: Use when checking shell hints.\n---\n\n"
                "Hint: curl example -> arrow \u2192 em-dash \u2014 done.\n",
                encoding="utf-8",
            )
            raw_buf = io.BytesIO()
            wrapped = io.TextIOWrapper(raw_buf, encoding="cp1252")
            with redirect_stdout(wrapped):
                rc = cli_main(["audit", "--skills-dir", str(skills)])
            wrapped.flush()
            self.assertEqual(rc, 0)
            self.assertIn("HINT (curl)", raw_buf.getvalue().decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
