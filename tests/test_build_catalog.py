"""Unit tests for tools/build_catalog.py."""

from __future__ import annotations

import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import build_catalog  # noqa: E402


def _write_skill(root: Path, folder: str, name: str, description: str, body: str = "", category: str | None = None) -> Path:
    skill_dir = root / "skills" / folder
    skill_dir.mkdir(parents=True, exist_ok=True)
    cat_line = f"category: {category}\n" if category else ""
    content = f"---\nname: {name}\ndescription: {description}\n{cat_line}---\n\n{body}\n"
    path = skill_dir / "SKILL.md"
    path.write_text(content, encoding="utf-8")
    return path


class TestBuildCatalog(unittest.TestCase):
    def test_frontmatter_with_horizontal_rule_in_body(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            md = _write_skill(
                root,
                "demo",
                "demo",
                "Check security authentication and secrets.",
                body="```bash\n# --- comment inside code fence\n```\n\n## Section One\n\n---\n\n## Section Two",
            )
            entry = build_catalog.parse_skill(md)
            self.assertIsNotNone(entry)
            assert entry is not None
            self.assertEqual(entry.name, "demo")
            self.assertIn("Section One", entry.headings)
            self.assertNotIn("comment inside code fence", entry.headings)

    def test_clustering_groups_similar_skills_and_writes_exact_ranges(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_skill(root, "pytest-guide", "pytest-guide", "Python unit testing with pytest fixtures and coverage.")
            _write_skill(root, "tdd-cycle", "tdd-cycle", "Test-driven development red green refactor testing with coverage.")
            _write_skill(root, "sec-audit", "sec-audit", "Security vulnerability audit for auth and SQL injection.")
            _write_skill(root, "sec-scan", "sec-scan", "Security vulnerability scan for MCP servers and secrets.")
            _write_skill(root, "graph-map", "graph-map", "Knowledge graph builder for codebase architecture and communities.")

            count, num_clusters, out_idx, out_lib = build_catalog.build_catalog(root, mode="range")
            self.assertEqual(count, 5)
            self.assertEqual(num_clusters, 3)
            assert out_lib is not None

            idx_text = out_idx.read_text(encoding="utf-8")
            lib_lines = out_lib.read_text(encoding="utf-8").splitlines()

            rows = re.findall(
                r"^\|\s*(.+?)\s*\|\s*(\d+)–(\d+)\s*\((\d+)\)\s*\|\s*L(\d+)–L(\d+)\s*\|",
                idx_text,
                re.M,
            )
            self.assertEqual(len(rows), 3)

            # Verify contiguous skill numbering (1..5) and exact line ranges in LIBRARY.md.
            expected_start = 1
            seen_groups: list[set[str]] = []
            for label, s_idx, e_idx, cnt, s_line, e_line in rows:
                si, ei, c = int(s_idx), int(e_idx), int(cnt)
                sl, el = int(s_line), int(e_line)
                self.assertEqual(si, expected_start)
                self.assertEqual(ei - si + 1, c)
                expected_start = ei + 1

                sliced = lib_lines[sl - 1 : el]
                self.assertTrue(sliced[0].startswith("## "), f"{label} slice did not start at heading: {sliced[0]!r}")
                item_names = {
                    m.group(1)
                    for line in sliced
                    if (m := re.match(r"^\d+\.\s+\*\*([^*]+)\*\*", line))
                }
                self.assertEqual(len(item_names), c)
                seen_groups.append(item_names)

            self.assertEqual(expected_start, 6)
            self.assertIn({"pytest-guide", "tdd-cycle"}, seen_groups)
            self.assertIn({"sec-audit", "sec-scan"}, seen_groups)
            self.assertIn({"graph-map"}, seen_groups)

    def test_explicit_categories_never_merge_and_core_excluded(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_skill(root, "alpha", "alpha", "Database query optimization.", category="Databases")
            _write_skill(root, "beta", "beta", "Database query optimization.", category="Analytics")
            _write_skill(root, "core-one", "core-one", "Always on skill.")
            (root / "core.txt").write_text("core-one\n", encoding="utf-8")

            count, num_clusters, out_idx, out_lib = build_catalog.build_catalog(root, mode="range")
            self.assertEqual(count, 2)
            self.assertEqual(num_clusters, 2)
            assert out_lib is not None
            self.assertNotIn("core-one", out_lib.read_text(encoding="utf-8"))
            self.assertIn("Databases", out_idx.read_text(encoding="utf-8"))
            self.assertIn("Analytics", out_idx.read_text(encoding="utf-8"))

    def test_empty_library_after_core_exclusion(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_skill(root, "only-core", "only-core", "Core skill.")
            (root / "core.txt").write_text("only-core\n", encoding="utf-8")

            count, num_clusters, out_idx, out_lib = build_catalog.build_catalog(root, mode="range")
            self.assertEqual(count, 0)
            self.assertEqual(num_clusters, 0)
            assert out_lib is not None
            self.assertIn("_No non-core skills available._", out_idx.read_text(encoding="utf-8"))
            self.assertIn("_No non-core skills in library._", out_lib.read_text(encoding="utf-8"))

    def test_real_repo_skills_cluster_cleanly(self) -> None:
        from skillcatalog.catalog import build_catalog as pkg_build

        skill_names = {
            p.name
            for p in (ROOT / "skills").iterdir()
            if p.is_dir() and (p / "SKILL.md").is_file()
        }
        core_names = {
            line.strip()
            for line in (ROOT / "core.txt").read_text(encoding="utf-8").splitlines()
            if line.strip()
        }

        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            res_all = pkg_build(
                skills_dir=ROOT / "skills",
                core_file=tmp_root / "empty-core.txt",
                out_dir=tmp_root / "catalog-all",
                mode="range",
            )
            self.assertEqual(res_all.skill_count, len(skill_names))
            assert res_all.library_path is not None

            lib_all_text = res_all.library_path.read_text(encoding="utf-8")
            for name in skill_names:
                self.assertIn(f"**{name}**", lib_all_text)

            res = pkg_build(
                skills_dir=ROOT / "skills",
                core_file=ROOT / "core.txt",
                out_dir=tmp_root / "catalog",
                mode="range",
            )
            self.assertEqual(res.skill_count, len(skill_names - core_names))
            assert res.library_path is not None

            idx_text = res.index_path.read_text(encoding="utf-8")
            lib_lines = res.library_path.read_text(encoding="utf-8").splitlines()
            groups = []
            for _, _, _, _, s_line, e_line in re.findall(
                r"^\|\s*(.+?)\s*\|\s*(\d+)–(\d+)\s*\((\d+)\)\s*\|\s*L(\d+)–L(\d+)\s*\|",
                idx_text,
                re.M,
            ):
                sliced = lib_lines[int(s_line) - 1 : int(e_line)]
                groups.append({
                    m.group(1)
                    for line in sliced
                    if (m := re.match(r"^\d+\.\s+\*\*([^*]+)\*\*", line))
                })

            self.assertIn({"mcp-dependency-review", "security-review"}, groups)
            self.assertIn({"python-testing", "tdd-workflow"}, groups)
            self.assertIn({"graphify"}, groups)

            parsed_catalog = build_catalog.parse_skill(res.index_path)
            self.assertIsNotNone(parsed_catalog)
            assert parsed_catalog is not None
            self.assertIn("Coverage / TDD", parsed_catalog.description)
            self.assertIn("Graphify / Query", parsed_catalog.description)
            self.assertIn("Review / Security", parsed_catalog.description)

    def test_auto_mode_uses_flat_up_to_30_and_range_above_30(self) -> None:
        from skillcatalog.catalog import build_catalog as pkg_build
        from skillcatalog.cli import main as cli_main

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skills_dir = root / "skills"
            out_dir = root / "catalog"
            for idx in range(30):
                _write_skill(root, f"skill-{idx:02d}", f"skill-{idx:02d}", f"Testing skill number {idx}.")

            res_flat = pkg_build(skills_dir=skills_dir, core_file=None, out_dir=out_dir)
            self.assertEqual(res_flat.mode, "flat")
            self.assertIsNone(res_flat.library_path)
            self.assertFalse((out_dir / "LIBRARY.md").exists())
            flat_text = res_flat.index_path.read_text(encoding="utf-8")
            self.assertIn(str((skills_dir / "skill-00" / "SKILL.md").resolve()), flat_text)

            # Adding the 31st skill flips the auto default to range mode.
            _write_skill(root, "skill-30", "skill-30", "Testing skill number 30.")
            rc = cli_main([
                "build",
                "--skills-dir", str(skills_dir),
                "--core-file", str(root / "missing-core.txt"),
                "--out-dir", str(out_dir),
                "--threshold", "0.2",
                "--max-cluster-size", "10",
            ])
            self.assertEqual(rc, 0)
            self.assertTrue((out_dir / "LIBRARY.md").exists())

            # Explicit --mode flat removes stale LIBRARY.md.
            rc2 = cli_main([
                "build",
                "--skills-dir", str(skills_dir),
                "--out-dir", str(out_dir),
                "--mode", "flat",
            ])
            self.assertEqual(rc2, 0)
            self.assertFalse((out_dir / "LIBRARY.md").exists())


if __name__ == "__main__":
    unittest.main()
