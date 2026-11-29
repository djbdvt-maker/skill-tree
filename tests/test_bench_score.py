"""Unit tests for `bench/score.py`."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bench"))

import score  # noqa: E402


class TestBenchScore(unittest.TestCase):
    def _write_csv(self, path: Path, rows: list[tuple[str, str, str]]) -> Path:
        lines = ["prompt,catalog_opened,right_skill_read,notes"]
        for p, opened, right in rows:
            lines.append(f"{p},{opened},{right},")
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    def test_pass_at_four_of_five_positive_and_zero_negative(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = self._write_csv(
                Path(tmp) / "results.csv",
                [
                    ("P1", "true", "true"),
                    ("P2", "true", "true"),
                    ("P3", "true", "true"),
                    ("P4", "true", "false"),
                    ("P5", "false", "false"),
                    ("N1", "false", "false"),
                    ("N2", "false", "false"),
                    ("N3", "false", "false"),
                ],
            )
            passed, summary = score.score_csv(p)
            self.assertTrue(passed)
            self.assertTrue(summary.startswith("PASS:"))

    def test_fail_if_negative_opened_or_under_four_positive(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p_neg = self._write_csv(
                Path(tmp) / "neg.csv",
                [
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
                [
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


if __name__ == "__main__":
    unittest.main()
