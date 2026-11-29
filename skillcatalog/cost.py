"""Token-cost estimation subcommand (`skillcatalog cost`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from skillcatalog.catalog import collect_library_entries, load_core_names, load_frontmatter


@dataclass(frozen=True)
class CostReport:
    """Estimated token counts using the `chars // 4` heuristic."""

    total_skills: int
    core_skills: int
    library_skills: int
    native_est_tokens: int
    core_est_tokens: int
    catalog_always_on_est_tokens: int | None
    catalog_when_opened_est_tokens: int | None
    library_file_est_tokens: int | None
    break_even_open_pct: float | None


def estimate_tokens(text: str) -> int:
    """Rough token estimate (`characters // 4`, not an exact model tokenizer)."""
    return len(text) // 4


def compute_cost(skills_dir: Path, core_file: Path | None, out_dir: Path) -> CostReport:
    """Compute native always-on, catalog always-on, on-open cost, and break-even rate."""
    all_entries = collect_library_entries(skills_dir.resolve(), core_file=None)
    core_names = load_core_names(core_file)

    native_chars = sum(len(e.name) + len(e.description) for e in all_entries)
    core_entries = [e for e in all_entries if e.dir_name in core_names]
    core_chars = sum(len(e.name) + len(e.description) for e in core_entries)
    native_tok = native_chars // 4
    core_tok = core_chars // 4

    resolved_out = out_dir.resolve()
    idx_path = resolved_out / "SKILL.md"
    lib_path = resolved_out / "LIBRARY.md"

    cat_always_tok: int | None = None
    cat_open_tok: int | None = None
    if idx_path.is_file():
        idx_text = idx_path.read_text(encoding="utf-8")
        cat_open_tok = estimate_tokens(idx_text)
        fm, _, _ = load_frontmatter(idx_path)
        if fm:
            cat_name = " ".join(str(fm.get("name", "")).split())
            cat_desc = " ".join(str(fm.get("description", "")).split())
            cat_always_tok = (len(cat_name) + len(cat_desc)) // 4
        else:
            cat_always_tok = 0

    lib_tok = estimate_tokens(lib_path.read_text(encoding="utf-8")) if lib_path.is_file() else None

    break_even: float | None = None
    if cat_always_tok is not None and cat_open_tok and cat_open_tok > 0:
        # Compare native always-on vs. (core + catalog always-on + p * catalog_when_opened).
        always_delta = native_tok - (core_tok + cat_always_tok)
        break_even = (always_delta / cat_open_tok) * 100.0

    return CostReport(
        total_skills=len(all_entries),
        core_skills=len(core_entries),
        library_skills=len(all_entries) - len(core_entries),
        native_est_tokens=native_tok,
        core_est_tokens=core_tok,
        catalog_always_on_est_tokens=cat_always_tok,
        catalog_when_opened_est_tokens=cat_open_tok,
        library_file_est_tokens=lib_tok,
        break_even_open_pct=break_even,
    )


def format_cost(report: CostReport) -> str:
    """Format token-cost estimates and break-even analysis."""
    always_str = (
        f"~{report.catalog_always_on_est_tokens} estimated tokens"
        if report.catalog_always_on_est_tokens is not None
        else "not built yet (run `skillcatalog build`)"
    )
    opened_str = (
        f"~{report.catalog_when_opened_est_tokens} estimated tokens"
        if report.catalog_when_opened_est_tokens is not None
        else "not built yet (run `skillcatalog build`)"
    )
    lib_str = (
        f"~{report.library_file_est_tokens} estimated tokens (sliced per cluster when opened)"
        if report.library_file_est_tokens is not None
        else "N/A (flat mode or not built)"
    )

    lines = [
        "Token Cost Estimate (heuristic: characters / 4, not exact tokenizer output):",
        f"  Skills scanned: {report.total_skills} total ({report.core_skills} core, {report.library_skills} library)",
        f"  (a) Native always-on (all skills' name + description):   ~{report.native_est_tokens} estimated tokens",
        f"  (b) Catalog always-on (catalog/SKILL.md frontmatter):    {always_str}"
        + (f" (+ ~{report.core_est_tokens} core)" if report.core_est_tokens else ""),
        f"  (c) Catalog cost when opened (catalog/SKILL.md full):    {opened_str}",
        f"  (d) Full library file (catalog/LIBRARY.md):              {lib_str}",
    ]

    if report.break_even_open_pct is not None:
        if report.break_even_open_pct <= 0:
            lines.append(
                "  Break-even: ~0% — native always-on is already cheaper than or equal to catalog always-on."
            )
        elif report.break_even_open_pct >= 100:
            lines.append(
                f"  Break-even: {report.break_even_open_pct:.1f}% — catalog saves tokens even if opened in every session."
            )
        else:
            lines.append(
                f"  Break-even: ~{report.break_even_open_pct:.1f}% of sessions "
                "(catalog saves tokens if opened less often than this; otherwise native is cheaper)."
            )
    return "\n".join(lines)


def run_cost(skills_dir: Path, core_file: Path | None, out_dir: Path) -> int:
    """Compute and print token-cost estimates."""
    report = compute_cost(skills_dir=skills_dir, core_file=core_file, out_dir=out_dir)
    print(format_cost(report))
    return 0
