"""Unit tests for `skillcatalog cost`."""

from __future__ import annotations

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from skillcatalog.catalog import build_catalog  # noqa: E402
from skillcatalog.cli import main as cli_main  # noqa: E402
from skillcatalog.cost import compute_cost  # noqa: E402


class TestCost(unittest.TestCase):
    def test_cost_reports_estimates_for_flat_and_range_modes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skills = root / "skills"
            out = root / "catalog"
            for name in ("alpha", "beta"):
                d = skills / name
                d.mkdir(parents=True)
                (d / "SKILL.md").write_text(
                    f"---\nname: {name}\ndescription: Use when testing {name} workflows.\n---\nBody\n",
                    encoding="utf-8",
                )

            # Before build
            pre = compute_cost(skills, None, out)
            self.assertEqual(pre.total_skills, 2)
            self.assertIsNone(pre.catalog_index_est_tokens)
            self.assertIsNone(pre.library_file_est_tokens)

            # Flat mode: index present, LIBRARY.md absent
            build_catalog(skills, None, out, mode="flat")
            flat_cost = compute_cost(skills, None, out)
            self.assertIsNotNone(flat_cost.catalog_index_est_tokens)
            self.assertIsNone(flat_cost.library_file_est_tokens)

            # Range mode: both index and LIBRARY.md present
            build_catalog(skills, None, out, mode="range")
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main([
                    "cost",
                    "--skills-dir", str(skills),
                    "--out-dir", str(out),
                ])
            self.assertEqual(rc, 0)
            output = buf.getvalue()
            self.assertIn("characters / 4", output)
            self.assertIn("(a) Native always-on", output)
            self.assertIn("(b) Catalog index only", output)
            self.assertIn("(c) Full library file", output)


if __name__ == "__main__":
    unittest.main()
