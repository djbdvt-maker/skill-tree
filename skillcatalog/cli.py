"""Command-line interface for `skillcatalog`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from skillcatalog.audit import run_audit
from skillcatalog.catalog import (
    DEFAULT_MAX_CLUSTER_SIZE,
    DEFAULT_MERGE_THRESHOLD,
    build_catalog,
)
from skillcatalog.cost import run_cost


def build_parser() -> argparse.ArgumentParser:
    """Construct the CLI argument parser for `skillcatalog`."""
    parser = argparse.ArgumentParser(
        prog="skillcatalog",
        description="Cluster agent skills into plain-file catalogs, audit them, and estimate token cost.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_build = sub.add_parser("build", help="Generate clustered catalog files.")
    p_build.add_argument("--skills-dir", type=Path, default=Path("skills"))
    p_build.add_argument("--core-file", type=Path, default=Path("core.txt"))
    p_build.add_argument("--out-dir", type=Path, default=Path("catalog"))
    p_build.add_argument("--threshold", type=float, default=DEFAULT_MERGE_THRESHOLD)
    p_build.add_argument("--max-cluster-size", type=int, default=DEFAULT_MAX_CLUSTER_SIZE)
    p_build.add_argument("--mode", choices=("flat", "range"), default=None)

    p_audit = sub.add_parser("audit", help="Statically audit skills for errors, warnings, and hints.")
    p_audit.add_argument("--skills-dir", type=Path, default=Path("skills"))
    p_audit.add_argument("--json", action="store_true", dest="as_json")

    p_cost = sub.add_parser("cost", help="Estimate token costs for native vs. catalog loading.")
    p_cost.add_argument("--skills-dir", type=Path, default=Path("skills"))
    p_cost.add_argument("--core-file", type=Path, default=Path("core.txt"))
    p_cost.add_argument("--out-dir", type=Path, default=Path("catalog"))
    return parser


def _configure_utf8_stdout() -> None:
    """Avoid cp1252 UnicodeEncodeError on Windows terminals while leaving StringIO mocks untouched."""
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    """CLI entry point returning an integer exit status."""
    _configure_utf8_stdout()
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "build":
        res = build_catalog(
            skills_dir=args.skills_dir,
            core_file=args.core_file,
            out_dir=args.out_dir,
            threshold=args.threshold,
            max_cluster_size=args.max_cluster_size,
            mode=args.mode,
        )
        idx_tok = len(res.index_path.read_text(encoding="utf-8")) // 4
        if res.library_path is not None:
            lib_tok = len(res.library_path.read_text(encoding="utf-8")) // 4
            print(
                f"Wrote {res.skill_count} skills in {res.cluster_count} cluster(s) [{res.mode}]: "
                f"{res.index_path} (~{idx_tok} tokens) -> {res.library_path} (~{lib_tok} tokens)"
            )
        else:
            print(
                f"Wrote {res.skill_count} skills in {res.cluster_count} cluster(s) [{res.mode}]: "
                f"{res.index_path} (~{idx_tok} tokens)"
            )
        return 0

    if args.command == "audit":
        return run_audit(skills_dir=args.skills_dir, as_json=args.as_json)

    if args.command == "cost":
        return run_cost(skills_dir=args.skills_dir, core_file=args.core_file, out_dir=args.out_dir)

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
