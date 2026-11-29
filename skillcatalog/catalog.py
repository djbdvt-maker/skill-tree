"""Cluster skills into plain markdown catalogs (`flat` or two-file `range` mode)."""

from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

# Common words in skill descriptions/headings that carry little domain signal.
STOPWORDS = frozenset({
    "the", "and", "for", "with", "that", "this", "from", "when", "use", "used",
    "using", "your", "are", "into", "only", "not", "any", "all", "more", "other",
    "such", "before", "after", "first", "then", "also", "can", "will", "should",
    "must", "may", "without", "about", "over", "each", "than", "them", "they",
    "their", "have", "has", "been", "was", "were", "how", "what", "which",
    "where", "who", "why", "one", "two", "new", "file", "files", "code", "work",
    "step", "steps", "run", "check", "checks", "pattern", "patterns", "guide",
    "skill", "skills", "workflow", "workflows", "claude",
})

FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", re.DOTALL)
DEFAULT_MERGE_THRESHOLD = 0.08
DEFAULT_MAX_CLUSTER_SIZE = 15
RANGE_MODE_MIN_SKILLS = 31


@dataclass(frozen=True)
class SkillEntry:
    """Parsed metadata and weighted text features for one library skill."""

    dir_name: str
    name: str
    description: str
    path: Path
    headings: str
    category: str | None = None


@dataclass
class Cluster:
    """A functionally related group of skills."""

    label: str
    keywords: list[str]
    entries: list[SkillEntry]


@dataclass(frozen=True)
class BuildResult:
    """Summary of generated catalog files."""

    skill_count: int
    cluster_count: int
    mode: str
    index_path: Path
    library_path: Path | None


def extract_headings(body: str, limit: int = 20) -> str:
    """Extract top markdown headings outside fenced code blocks."""
    headings: list[str] = []
    in_fence = False
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = re.match(r"^#{1,3}\s+(.+)$", stripped)
        if match:
            headings.append(match.group(1).strip())
            if len(headings) >= limit:
                break
    return " ".join(headings)


def load_frontmatter(path: Path) -> tuple[dict[str, object] | None, str, str]:
    """Read `(frontmatter_dict_or_none, body, raw_text)` from a markdown file."""
    text = path.read_text(encoding="utf-8", errors="replace")
    match = FRONTMATTER_RE.match(text)
    if not match:
        return None, text, text
    try:
        import yaml
    except ImportError:
        sys.exit("PyYAML needed: pip install PyYAML (or sudo dnf install python3-pyyaml)")
    try:
        data = yaml.safe_load(match.group(1))
    except Exception:
        return None, text[match.end():], text
    if not isinstance(data, dict):
        return None, text[match.end():], text
    return data, text[match.end():], text


def parse_skill(path: Path) -> SkillEntry | None:
    """Parse YAML frontmatter and headings from a `SKILL.md` file."""
    data, body, _ = load_frontmatter(path)
    if data is None:
        return None
    name = data.get("name")
    desc = data.get("description")
    if not name or not desc:
        return None

    raw_cat = data.get("category")
    category = " ".join(str(raw_cat).split()) if raw_cat else None
    clean_desc = " ".join(str(desc).split())
    return SkillEntry(
        dir_name=path.parent.name,
        name=" ".join(str(name).split()),
        description=clean_desc,
        path=path.resolve(),
        headings=extract_headings(body),
        category=category,
    )


def tokenize(text: str) -> list[str]:
    """Tokenize text into lowercase domain terms, dropping stopwords and numbers."""
    return [
        word
        for word in re.findall(r"[a-z0-9]+", text.lower())
        if len(word) >= 2 and word not in STOPWORDS and not word.isdigit()
    ]


def build_tfidf_vectors(entries: list[SkillEntry]) -> list[dict[str, float]]:
    """Compute L2-normalized TF-IDF vectors weighting name/description above headings."""
    docs: list[list[str]] = []
    for entry in entries:
        weighted = (
            f"{entry.dir_name} {entry.name} " * 3
            + f"{entry.description} " * 3
            + entry.headings
        )
        docs.append(tokenize(weighted))

    num_docs = len(docs)
    df: Counter[str] = Counter()
    for tokens in docs:
        df.update(set(tokens))

    vectors: list[dict[str, float]] = []
    for tokens in docs:
        tf = Counter(tokens)
        vec = {
            term: (1.0 + math.log(count)) * (math.log((num_docs + 1) / (df[term] + 1)) + 1.0)
            for term, count in tf.items()
        }
        norm = math.sqrt(sum(val * val for val in vec.values())) or 1.0
        vectors.append({term: val / norm for term, val in vec.items()})
    return vectors


def _cosine(vec_a: dict[str, float], vec_b: dict[str, float]) -> float:
    """Compute cosine similarity between two sparse L2-normalized vectors."""
    if len(vec_a) > len(vec_b):
        vec_a, vec_b = vec_b, vec_a
    return sum(val * vec_b.get(term, 0.0) for term, val in vec_a.items())


def _cluster_terms(
    member_indices: list[int],
    entries: list[SkillEntry],
    vectors: list[dict[str, float]],
) -> tuple[str, list[str]]:
    """Derive a human-readable cluster label and keyword list from member vectors."""
    combined: Counter[str] = Counter()
    for idx in member_indices:
        desc_tokens = set(tokenize(f"{entries[idx].dir_name} {entries[idx].name} {entries[idx].description}"))
        for term, weight in vectors[idx].items():
            combined[term] += weight * (1.5 if term in desc_tokens else 1.0)

    ranked = [term for term, _ in combined.most_common(12)]
    keywords = ranked[:6]
    explicit_cats = {entries[i].category for i in member_indices if entries[i].category}
    if len(explicit_cats) == 1:
        label = next(iter(explicit_cats))
    elif ranked:
        label_words = [word.upper() if word in {"tdd", "mcp", "sql", "api", "ci"} else word.title() for word in ranked[:2]]
        label = " / ".join(label_words)
    else:
        label = entries[member_indices[0]].dir_name
    return label, keywords


def cluster_skills(
    entries: list[SkillEntry],
    threshold: float = DEFAULT_MERGE_THRESHOLD,
    max_cluster_size: int = DEFAULT_MAX_CLUSTER_SIZE,
) -> list[Cluster]:
    """Group skills via explicit categories plus average-linkage TF-IDF clustering."""
    if not entries:
        return []

    vectors = build_tfidf_vectors(entries)
    n = len(entries)
    sim_matrix = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            sim = _cosine(vectors[i], vectors[j])
            sim_matrix[i][j] = sim
            sim_matrix[j][i] = sim

    cat_groups: dict[str, list[int]] = {}
    groups: list[list[int]] = []
    for idx, entry in enumerate(entries):
        if entry.category:
            cat_groups.setdefault(entry.category.lower(), []).append(idx)
        else:
            groups.append([idx])
    groups.extend(cat_groups.values())

    def group_category(group: list[int]) -> str | None:
        cats = {entries[i].category.lower() for i in group if entries[i].category}
        return next(iter(cats)) if len(cats) == 1 else None

    while len(groups) > 1:
        best_sim = -1.0
        best_pair: tuple[int, int] | None = None
        for i in range(len(groups)):
            cat_i = group_category(groups[i])
            for j in range(i + 1, len(groups)):
                if len(groups[i]) + len(groups[j]) > max_cluster_size:
                    continue
                cat_j = group_category(groups[j])
                if cat_i and cat_j and cat_i != cat_j:
                    continue
                total = sum(sim_matrix[a][b] for a in groups[i] for b in groups[j])
                avg_sim = total / (len(groups[i]) * len(groups[j]))
                if avg_sim > best_sim:
                    best_sim = avg_sim
                    best_pair = (i, j)

        if best_pair is None or best_sim < threshold:
            break
        i, j = best_pair
        groups[i] = groups[i] + groups[j]
        groups.pop(j)

    clusters: list[Cluster] = []
    for group in groups:
        sorted_indices = sorted(group, key=lambda idx: entries[idx].dir_name)
        label, keywords = _cluster_terms(sorted_indices, entries, vectors)
        clusters.append(
            Cluster(
                label=label,
                keywords=keywords,
                entries=[entries[idx] for idx in sorted_indices],
            )
        )

    clusters.sort(key=lambda c: (c.label.lower(), c.entries[0].dir_name))
    return clusters


def _build_catalog_description(clusters: list[Cluster], mode: str) -> str:
    """Build a concise frontmatter description advertising available skill clusters."""
    base = "Use before starting any non-trivial task."
    if not clusters:
        return f"{base} Catalog of available skills (currently empty)."
    if len(clusters) <= 8:
        topics = "; ".join(
            f"{c.label} ({', '.join(c.keywords[:3])})" if c.keywords else c.label
            for c in clusters
        )
    else:
        topics = ", ".join(c.label for c in clusters)
    if len(topics) > 320:
        topics = topics[:317].rstrip() + "..."
    if mode == "flat":
        return (
            f"{base} Clustered catalog of skills [{topics}]; "
            "if a skill matches the task, read its SKILL.md path and follow it."
        )
    return (
        f"{base} Range index for clustered skills [{topics}]; "
        "read only the matching cluster's line range in catalog/LIBRARY.md, "
        "then follow that skill's SKILL.md."
    )


def render_flat_catalog(clusters: list[Cluster]) -> str:
    """Render a single clustered `SKILL.md` catalog with no line-range hop."""
    total_skills = sum(len(c.entries) for c in clusters)
    desc_yaml = json.dumps(_build_catalog_description(clusters, "flat"), ensure_ascii=False)
    lines = [
        "---",
        "name: skill-catalog",
        f"description: {desc_yaml}",
        "---",
        "",
        "# Skill catalog",
        "",
        f"Indexed **{total_skills}** library skill(s) across **{len(clusters)}** cluster(s). "
        "If a skill below matches the task, read the file at its path and follow it. Otherwise ignore this list.",
        "",
    ]
    if not clusters:
        lines.append("_No non-core skills available._")
        return "\n".join(lines) + "\n"

    for cluster in clusters:
        lines.append(f"## {cluster.label}")
        lines.append("")
        for entry in cluster.entries:
            lines.append(f"- **{entry.dir_name}**: {entry.description}")
            lines.append(f"  Path: `{entry.path}`")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def render_catalogs(clusters: list[Cluster], library_path: Path) -> tuple[str, str]:
    """Render `(range_index_skill_md, clustered_library_md)` with exact 1-based line ranges."""
    lib_lines = [
        "# Skill Library (Clustered)",
        "",
        "Auto-generated from `skills/*/SKILL.md` (excluding `core.txt`). Similar skills are grouped contiguously.",
        "",
    ]

    index_rows: list[str] = []
    skill_num = 1
    for cluster in clusters:
        start_line = len(lib_lines) + 1
        start_idx = skill_num
        lib_lines.append(f"## {cluster.label}")
        lib_lines.append("")
        for entry in cluster.entries:
            lib_lines.append(
                f"{skill_num}. **{entry.dir_name}** — {entry.description} (`{entry.path}`)"
            )
            skill_num += 1
        end_idx = skill_num - 1
        end_line = len(lib_lines)
        lib_lines.append("")

        count = len(cluster.entries)
        kw = ", ".join(cluster.keywords) if cluster.keywords else "-"
        safe_label = cluster.label.replace("|", "\\|")
        index_rows.append(
            f"| {safe_label} | {start_idx}–{end_idx} ({count}) | L{start_line}–L{end_line} | {kw} |"
        )

    if not clusters:
        lib_lines.append("_No non-core skills in library._")
        lib_lines.append("")

    total_skills = skill_num - 1
    desc_yaml = json.dumps(_build_catalog_description(clusters, "range"), ensure_ascii=False)
    index_lines = [
        "---",
        "name: skill-catalog",
        f"description: {desc_yaml}",
        "---",
        "",
        "# Skill catalog (range index)",
        "",
        f"Indexed **{total_skills}** library skill(s) across **{len(clusters)}** cluster(s) in `{library_path}`.",
        "Find a matching cluster below, read **only** its `Lines` range (`StartLine`–`EndLine`) in that file, and follow the matching skill's `SKILL.md`. If none match, ignore this catalog.",
        "",
    ]
    if index_rows:
        index_lines.extend([
            "| Cluster | Skills (#) | Lines | Keywords |",
            "| --- | --- | --- | --- |",
            *index_rows,
        ])
    else:
        index_lines.append("_No non-core skills available._")

    return "\n".join(index_lines) + "\n", "\n".join(lib_lines).rstrip() + "\n"


def load_core_names(core_file: Path | None) -> set[str]:
    """Read non-empty skill names from `core.txt` if it exists."""
    if core_file is None or not core_file.exists():
        return set()
    return {
        line.strip()
        for line in core_file.read_text(encoding="utf-8", errors="replace").splitlines()
        if line.strip()
    }


def collect_library_entries(skills_dir: Path, core_file: Path | None = None) -> list[SkillEntry]:
    """Load all valid non-core skill entries under `skills_dir`."""
    core = load_core_names(core_file)
    entries: list[SkillEntry] = []
    errors: list[str] = []
    if skills_dir.exists():
        for md in sorted(skills_dir.glob("*/SKILL.md")):
            entry = parse_skill(md)
            if entry is None:
                errors.append(str(md))
                continue
            if md.parent.name in core:
                continue
            entries.append(entry)

    if errors:
        sys.exit("Missing or invalid name/description in:\n  " + "\n  ".join(errors))
    return entries


def build_catalog(
    skills_dir: Path,
    core_file: Path | None,
    out_dir: Path,
    threshold: float = DEFAULT_MERGE_THRESHOLD,
    max_cluster_size: int = DEFAULT_MAX_CLUSTER_SIZE,
    mode: str | None = None,
) -> BuildResult:
    """Scan skills, cluster non-core skills, and write catalog output(s)."""
    resolved_skills = skills_dir.resolve()
    resolved_out = out_dir.resolve()
    entries = collect_library_entries(resolved_skills, core_file)
    clusters = cluster_skills(entries, threshold=threshold, max_cluster_size=max_cluster_size)

    chosen_mode = mode if mode in {"flat", "range"} else (
        "flat" if len(entries) < RANGE_MODE_MIN_SKILLS else "range"
    )

    resolved_out.mkdir(parents=True, exist_ok=True)
    out_index = resolved_out / "SKILL.md"
    out_library = resolved_out / "LIBRARY.md"

    if chosen_mode == "flat":
        out_index.write_text(render_flat_catalog(clusters), encoding="utf-8")
        out_library.unlink(missing_ok=True)
        return BuildResult(
            skill_count=len(entries),
            cluster_count=len(clusters),
            mode="flat",
            index_path=out_index,
            library_path=None,
        )

    index_text, library_text = render_catalogs(clusters, out_library)
    out_library.write_text(library_text, encoding="utf-8")
    out_index.write_text(index_text, encoding="utf-8")
    return BuildResult(
        skill_count=len(entries),
        cluster_count=len(clusters),
        mode="range",
        index_path=out_index,
        library_path=out_library,
    )
