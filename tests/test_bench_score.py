"""Unit tests for `bench/score.py` and `bench/generate_distractors.py`."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bench"))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import generate_distractors  # noqa: E402
import score  # noqa: E402
from skillcatalog.catalog import build_catalog  # noqa: E402


class TestBenchScore(unittest.TestCase):
    def _write_csv(
        self,
        path: Path,
        catalog_rows: list[tuple[str, str, str]],
        native_rows: list[tuple[str, str, str]] | None = None,
    ) -> Path:
        lines = ["prompt,condition,catalog_opened,right_skill_read,notes"]
        if native_rows:
            for p, opened, right in native_rows:
                lines.append(f"{p},native,{opened},{right},")
        for p, opened, right in catalog_rows:
            lines.append(f"{p},catalog,{opened},{right},")
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    def test_pass_with_native_baseline_and_four_of_five_catalog(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = self._write_csv(
                Path(tmp) / "results.csv",
                catalog_rows=[
                    ("P1", "true", "true"),
                    ("P2", "true", "true"),
                    ("P3", "true", "true"),
                    ("P4", "true", "false"),
                    ("P5", "false", "false"),
                    ("N1", "false", "false"),
                    ("N2", "false", "false"),
                    ("N3", "false", "false"),
                ],
                native_rows=[
                    ("P1", "false", "true"),
                    ("P2", "false", "true"),
                    ("P3", "false", "false"),
                    ("P4", "false", "true"),
                    ("P5", "false", "false"),
                    ("N1", "false", "false"),
                    ("N2", "false", "false"),
                    ("N3", "false", "false"),
                ],
            )
            passed, summary = score.score_csv(p)
            self.assertTrue(passed)
            self.assertIn("PASS:", summary)
            self.assertIn("baseline native: positive right_skill_read=3/5", summary)

    def test_fail_if_negative_opened_or_under_four_positive(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p_neg = self._write_csv(
                Path(tmp) / "neg.csv",
                catalog_rows=[
                    ("P1", "true", "true"),
                    ("P2", "true", "true"),
                    ("P3", "true", "true"),
                    ("P4", "true", "true"),
                    ("P5", "true", "true"),
                    ("N1", "true", "false"),
                    ("N2", "false", "false"),
                    ("N3", "false", "false"),
                ],
            )
            passed_neg, summary_neg = score.score_csv(p_neg)
            self.assertFalse(passed_neg)
            self.assertTrue(summary_neg.startswith("FAIL:"))

            p_low = self._write_csv(
                Path(tmp) / "low.csv",
                catalog_rows=[
                    ("P1", "true", "true"),
                    ("P2", "true", "true"),
                    ("P3", "true", "true"),
                    ("P4", "false", "false"),
                    ("P5", "false", "false"),
                    ("N1", "false", "false"),
                    ("N2", "false", "false"),
                    ("N3", "false", "false"),
                ],
            )
            passed_low, _ = score.score_csv(p_low)
            self.assertFalse(passed_low)

    def test_generate_distractors_creates_over_30_skills_triggering_range_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            skills_dir = tmp_path / "bench-skills"
            out_dir = tmp_path / "bench-catalog"
            real_count = sum(
                1
                for p in (ROOT / "skills").iterdir()
                if p.is_dir() and (p / "SKILL.md").is_file()
            )
            expected_total = real_count + 35
            total = generate_distractors.generate_distractors(skills_dir, count=35, include_real=True)
            self.assertEqual(total, expected_total)
            res = build_catalog(skills_dir=skills_dir, core_file=None, out_dir=out_dir)
            self.assertEqual(res.skill_count, expected_total)
            self.assertGreater(res.skill_count, 30)
            self.assertEqual(res.mode, "range")
            self.assertIsNotNone(res.library_path)


if __name__ == "__main__":
    unittest.main()
