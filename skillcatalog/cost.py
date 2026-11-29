"""Token-cost estimation subcommand (`skillcatalog cost`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from skillcatalog.catalog import collect_library_entries, load_core_names


@dataclass(frozen=True)
class CostReport:
    """Estimated token counts using the `chars // 4` heuristic."""

    total_skills: int
    core_skills: int
    library_skills: int
    native_est_tokens: int
    core_est_tokens: int
    catalog_index_est_tokens: int | None
    library_file_est_tokens: int | None


def estimate_tokens(text: str) -> int:
    """Rough token estimate (`characters // 4`, not an exact model tokenizer)."""
    return len(text) // 4


def compute_cost(skills_dir: Path, core_file: Path | None, out_dir: Path) -> CostReport:
    """Compute native, index-only, and full-library token estimates."""
    all_entries = collect_library_entries(skills_dir.resolve(), core_file=None)
    core_names = load_core_names(core_file)

    native_chars = sum(len(e.name) + len(e.description) for e in all_entries)
    core_entries = [e for e in all_entries if e.dir_name in core_names]
    core_chars = sum(len(e.name) + len(e.description) for e in core_entries)

    resolved_out = out_dir.resolve()
    idx_path = resolved_out / "SKILL.md"
    lib_path = resolved_out / "LIBRARY.md"

    idx_tok = estimate_tokens(idx_path.read_text(encoding="utf-8")) if idx_path.is_file() else None
    lib_tok = estimate_tokens(lib_path.read_text(encoding="utf-8")) if lib_path.is_file() else None

    return CostReport(
        total_skills=len(all_entries),
        core_skills=len(core_entries),
        library_skills=len(all_entries) - len(core_entries),
        native_est_tokens=native_chars // 4,
        core_est_tokens=core_chars // 4,
        catalog_index_est_tokens=idx_tok,
        library_file_est_tokens=lib_tok,
    )


def format_cost(report: CostReport) -> str:
    """Format token-cost estimates with explicit heuristic disclaimers."""
    idx_str = (
        f"~{report.catalog_index_est_tokens} estimated tokens"
        if report.catalog_index_est_tokens is not None
        else "not built yet (run `skillcatalog build`)"
    )
    lib_str = (
        f"~{report.library_file_est_tokens} estimated tokens"
        if report.library_file_est_tokens is not None
        else "N/A (flat mode or not built)"
    )
    lines = [
        "Token Cost Estimate (heuristic: characters / 4, not exact tokenizer output):",
        f"  Skills scanned: {report.total_skills} total ({report.core_skills} core, {report.library_skills} library)",
        f"  (a) Native always-on (all skills' name + description): ~{report.native_est_tokens} estimated tokens",
        f"  (b) Catalog index only (catalog/SKILL.md):             {idx_str}",
        f"  (c) Full library file (catalog/LIBRARY.md):            {lib_str}",
    ]
    return "\n".join(lines)


def run_cost(skills_dir: Path, core_file: Path | None, out_dir: Path) -> int:
    """Compute and print token-cost estimates."""
    report = compute_cost(skills_dir=skills_dir, core_file=core_file, out_dir=out_dir)
    print(format_cost(report))
    return 0
