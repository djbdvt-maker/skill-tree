#!/usr/bin/env python3
"""Thin wrapper preserving `python3 tools/build_catalog.py` for `skill` and `skill-core`."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from skillcatalog.catalog import (  # noqa: E402, F401
    DEFAULT_MAX_CLUSTER_SIZE,
    DEFAULT_MERGE_THRESHOLD,
    Cluster,
    SkillEntry,
    build_catalog as _pkg_build_catalog,
    cluster_skills,
    parse_skill,
    render_catalogs,
    render_flat_catalog,
)
from skillcatalog.cli import main as _cli_main  # noqa: E402


def build_catalog(root: Path = ROOT, mode: str | None = None) -> tuple[int, int, Path, Path | None]:
    """Compatibility helper matching the legacy `(count, num_clusters, out_index, out_library)` shape."""
    res = _pkg_build_catalog(
        skills_dir=root / "skills",
        core_file=root / "core.txt",
        out_dir=root / "catalog",
        mode=mode,
    )
    return res.skill_count, res.cluster_count, res.index_path, res.library_path


def main() -> int:
    """Invoke `skillcatalog build` anchored to this repository root."""
    return _cli_main([
        "build",
        "--skills-dir",
        str(ROOT / "skills"),
        "--core-file",
        str(ROOT / "core.txt"),
        "--out-dir",
        str(ROOT / "catalog"),
        *sys.argv[1:],
    ])


if __name__ == "__main__":
    raise SystemExit(main())
