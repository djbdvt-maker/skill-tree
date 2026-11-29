#!/usr/bin/env python3
"""Score discovery benchmark trials comparing `native` vs. `catalog` conditions."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

POSITIVE_IDS = {"P1", "P2", "P3", "P4", "P5"}
NEGATIVE_IDS = {"N1", "N2", "N3"}
TRUTHY = {"1", "true", "yes", "y"}
FALSY = {"0", "false", "no", "n", "", "n/a", "na"}


def _parse_bool(raw: str, field: str, prompt_id: str) -> bool:
    norm = raw.strip().lower()
    if norm in TRUTHY:
        return True
    if norm in FALSY:
        return False
    raise ValueError(f"Invalid boolean {raw!r} for {field} on prompt {prompt_id}")


def score_csv(csv_path: Path) -> tuple[bool, str]:
    """Return `(passed, summary_lines)` for a benchmark CSV file."""
    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        required = {"prompt", "condition", "catalog_opened", "right_skill_read", "notes"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise ValueError(f"CSV must contain columns: {', '.join(sorted(required))}")
        rows = list(reader)

    buckets: dict[str, dict[str, int]] = {}
    for row in rows:
        pid = (row.get("prompt") or "").strip()
        cond = (row.get("condition") or "").strip().lower()
        if cond not in {"native", "catalog"}:
            raise ValueError(f"Invalid condition {cond!r} on prompt {pid}; expected 'native' or 'catalog'")
        opened = _parse_bool(row.get("catalog_opened") or "", "catalog_opened", pid)
        right = _parse_bool(row.get("right_skill_read") or "", "right_skill_read", pid)

        stats = buckets.setdefault(
            cond,
            {"pos_total": 0, "pos_opened": 0, "pos_right": 0, "neg_total": 0, "neg_opened": 0},
        )
        if pid in POSITIVE_IDS or pid.startswith("P"):
            stats["pos_total"] += 1
            if opened:
                stats["pos_opened"] += 1
            if right:
                stats["pos_right"] += 1
        elif pid in NEGATIVE_IDS or pid.startswith("N"):
            stats["neg_total"] += 1
            if opened:
                stats["neg_opened"] += 1
        else:
            raise ValueError(f"Unrecognized prompt ID {pid!r}; expected P1-P5 or N1-N3")

    if "catalog" not in buckets:
        raise ValueError("CSV must include rows for condition='catalog'")

    for cond, stats in buckets.items():
        if stats["pos_total"] != 5 or stats["neg_total"] != 3:
            raise ValueError(
                f"Condition {cond!r}: expected 5 positive and 3 negative prompts, "
                f"got {stats['pos_total']} and {stats['neg_total']}"
            )

    cat = buckets["catalog"]
    passed = cat["pos_opened"] >= 4 and cat["neg_opened"] == 0
    status = "PASS" if passed else "FAIL"

    lines = [
        f"{status}: catalog positive opened={cat['pos_opened']}/{cat['pos_total']} "
        f"(right_skill_read={cat['pos_right']}/{cat['pos_total']}), "
        f"negative opened={cat['neg_opened']}/{cat['neg_total']}"
    ]
    if "native" in buckets:
        nat = buckets["native"]
        lines.append(
            f"baseline native: positive right_skill_read={nat['pos_right']}/{nat['pos_total']}"
        )
    return passed, "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    csv_path = Path(args[0]) if args else Path(__file__).resolve().parent / "results.csv"
    if not csv_path.is_file():
        print(f"error: CSV file not found: {csv_path}", file=sys.stderr)
        return 2
    try:
        passed, summary = score_csv(csv_path)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(summary)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
