"""Static audit checks for skill directories (`skillcatalog audit`)."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from skillcatalog.catalog import load_frontmatter

RISK_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("npx", re.compile(r"\bnpx\b")),
    ("npm install -g", re.compile(r"\bnpm\s+install\s+-g\b")),
    ("pip install", re.compile(r"\bpip(?:3)?\s+install\b")),
    ("--break-system-packages", re.compile(r"--break-system-packages\b")),
    ("curl", re.compile(r"\bcurl\b")),
    ("wget", re.compile(r"\bwget\b")),
    ("sudo", re.compile(r"\bsudo\b")),
    ("eval", re.compile(r"\beval\s*(?:\(|\b)")),
    ("base64", re.compile(r"\bbase64\b")),
)

WHEN_TO_USE_RE = re.compile(
    r"\b(?:when\s+to\s+(?:use|activate)|use\s+(?:when|for|this)|when\b)",
    re.IGNORECASE,
)
FENCED_BLOCK_RE = re.compile(r"(```|~~~).*?\1", re.DOTALL)
MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)\s]+)\)")
ENV_PATH_RE = re.compile(r"\$\{?([A-Za-z_][A-Za-z0-9_]*)\}?(?:/|\b)")
ASSET_REF_RE = re.compile(
    r"(?<![A-Za-z0-9_./-])((?:references|scripts|assets|examples)/[A-Za-z0-9_./-]+\.[A-Za-z0-9]+|\.\./[A-Za-z0-9_./-]+)"
)
SIBLING_SKILL_RE = re.compile(
    r"(?:`([a-z0-9]+(?:-[a-z0-9]+)+)`\s+skill|^[*-]\s+`([a-z0-9]+(?:-[a-z0-9]+)+)`\s+[—-])",
    re.MULTILINE,
)

RISK_DISCLAIMER = (
    "Note: Risk flags are heuristic hints for manual review, not proof of malicious behavior."
)


@dataclass(frozen=True)
class RiskMatch:
    """A single heuristic risk pattern match with file/line context."""

    flag: str
    file: str
    line: int
    snippet: str


@dataclass
class SkillAudit:
    """Static audit result for a single skill directory."""

    skill: str
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    dangling_refs: list[str] = field(default_factory=list)
    orphan_files: list[str] = field(default_factory=list)
    external_deps: list[str] = field(default_factory=list)
    risk_flags: list[str] = field(default_factory=list)
    risk_matches: list[RiskMatch] = field(default_factory=list)


def _strip_fences(text: str) -> str:
    return FENCED_BLOCK_RE.sub("", text)


def _find_dangling_refs(skill_dir: Path, body_no_fences: str) -> list[str]:
    dangling: list[str] = []
    seen: set[str] = set()

    for target in MD_LINK_RE.findall(body_no_fences):
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        clean = target.split("#", 1)[0].strip()
        if not clean or clean.startswith("/"):
            continue
        if not (skill_dir / clean).exists() and clean not in seen:
            seen.add(clean)
            dangling.append(clean)

    for ref in ASSET_REF_RE.findall(body_no_fences):
        clean = ref.rstrip(".,:;)")
        if clean.startswith("../"):
            if clean not in seen:
                seen.add(clean)
                dangling.append(clean)
            continue
        if not (skill_dir / clean).exists() and clean not in seen:
            seen.add(clean)
            dangling.append(clean)

    return sorted(dangling)


def _find_orphan_files(skill_dir: Path, raw_skill_text: str) -> list[str]:
    orphans: list[str] = []
    for path in sorted(skill_dir.rglob("*")):
        if not path.is_file():
            continue
        if "__pycache__" in path.parts:
            continue
        rel = path.relative_to(skill_dir).as_posix()
        if rel in {"SKILL.md", "LICENSE"}:
            continue
        if rel not in raw_skill_text and path.name not in raw_skill_text:
            orphans.append(rel)
    return orphans


def _find_external_deps(
    skill_dir: Path,
    all_skill_names: set[str],
    body: str,
    body_no_fences: str,
) -> list[str]:
    deps: list[str] = []
    seen: set[str] = set()

    # Detect $VAR paths such as $ECC_ROOT/scripts/... or $HOME/.claude/...
    for line in body.splitlines():
        for match in re.finditer(r"\$\{?([A-Za-z_][A-Za-z0-9_]*)\}?/[A-Za-z0-9_./-]+", line):
            token = match.group(0)
            if token not in seen:
                seen.add(token)
                deps.append(f"env path: {token}")

    for m in SIBLING_SKILL_RE.finditer(body_no_fences):
        sibling = m.group(1) or m.group(2)
        if sibling and sibling != skill_dir.name and sibling not in all_skill_names:
            item = f"missing sibling skill: {sibling}"
            if item not in seen:
                seen.add(item)
                deps.append(item)

    return deps


def _find_risk_flags(skill_dir: Path, max_per_flag: int = 2) -> tuple[list[str], list[RiskMatch]]:
    flags: set[str] = set()
    matches: list[RiskMatch] = []
    per_flag_counts: dict[str, int] = {}

    for path in sorted(skill_dir.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        if path.name == "LICENSE":
            continue
        rel = path.relative_to(skill_dir).as_posix()
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        for lineno, raw_line in enumerate(lines, start=1):
            for label, pattern in RISK_PATTERNS:
                if pattern.search(raw_line):
                    flags.add(label)
                    count = per_flag_counts.get(label, 0)
                    if count < max_per_flag:
                        snippet = " ".join(raw_line.strip().split())
                        if len(snippet) > 100:
                            snippet = snippet[:97] + "..."
                        matches.append(RiskMatch(flag=label, file=rel, line=lineno, snippet=snippet))
                        per_flag_counts[label] = count + 1
    return sorted(flags), matches


def audit_skill(skill_dir: Path, all_skill_names: set[str]) -> SkillAudit:
    """Audit a single skill directory without executing any scripts inside it."""
    result = SkillAudit(skill=skill_dir.name)
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        result.errors.append("missing SKILL.md")
        return result

    data, body, raw_text = load_frontmatter(skill_md)
    if data is None:
        result.errors.append("invalid or missing YAML frontmatter")
    else:
        raw_name = data.get("name")
        if not raw_name:
            result.errors.append("missing frontmatter 'name'")
        elif " ".join(str(raw_name).split()) != skill_dir.name:
            result.errors.append(
                f"frontmatter name '{raw_name}' does not match folder '{skill_dir.name}'"
            )

        raw_desc = data.get("description")
        if not raw_desc or not str(raw_desc).strip():
            result.errors.append("missing frontmatter 'description'")
        else:
            clean_desc = " ".join(str(raw_desc).split())
            if len(clean_desc) > 400:
                result.warnings.append(
                    f"description over 400 chars ({len(clean_desc)} chars)"
                )
            if not WHEN_TO_USE_RE.search(clean_desc):
                result.warnings.append("description missing a 'when to use' cue")

    est_tokens = len(raw_text) // 4
    if est_tokens > 5000:
        result.warnings.append(
            f"SKILL.md over 5,000 estimated tokens (~{est_tokens} est. tokens)"
        )

    body_no_fences = _strip_fences(body)
    result.dangling_refs = _find_dangling_refs(skill_dir, body_no_fences)
    result.orphan_files = _find_orphan_files(skill_dir, raw_text)
    result.external_deps = _find_external_deps(skill_dir, all_skill_names, body, body_no_fences)
    result.risk_flags, result.risk_matches = _find_risk_flags(skill_dir)
    return result


def audit_skills(skills_dir: Path) -> list[SkillAudit]:
    """Audit all skill directories under `skills_dir`."""
    resolved = skills_dir.resolve()
    if not resolved.exists():
        return []
    dirs = sorted(p for p in resolved.iterdir() if p.is_dir() and not p.name.startswith("."))
    all_names = {d.name for d in dirs}
    return [audit_skill(d, all_names) for d in dirs]


def format_audit_table(results: list[SkillAudit]) -> str:
    """Format audit findings as a readable table plus detail lines."""
    lines = [
        f"{'skill':24} {'err':>3} {'warn':>4} {'dang':>4} {'orph':>4} {'ext':>3}  risk hints",
        "-" * 74,
    ]
    for r in results:
        risks = ", ".join(r.risk_flags) if r.risk_flags else "-"
        lines.append(
            f"{r.skill[:24]:24} {len(r.errors):>3} {len(r.warnings):>4} "
            f"{len(r.dangling_refs):>4} {len(r.orphan_files):>4} {len(r.external_deps):>3}  {risks}"
        )

    details: list[str] = []
    for r in results:
        items = (
            [f"ERROR: {e}" for e in r.errors]
            + [f"WARN: {w}" for w in r.warnings]
            + [f"DANGLING: {d}" for d in r.dangling_refs]
            + [f"ORPHAN: {o}" for o in r.orphan_files]
            + [f"EXT_DEP: {x}" for x in r.external_deps]
            + [f"HINT ({m.flag}) {m.file}:{m.line}: {m.snippet}" for m in r.risk_matches]
        )
        if items:
            details.append(f"\n[{r.skill}]")
            details.extend(f"  - {item}" for item in items)

    lines.extend(details)
    lines.append("")
    lines.append(RISK_DISCLAIMER)
    return "\n".join(lines)


def run_audit(skills_dir: Path, as_json: bool = False) -> int:
    """Execute audit and print table or JSON; exit non-zero only on errors."""
    results = audit_skills(skills_dir)
    error_count = sum(len(r.errors) for r in results)

    if as_json:
        payload = {
            "skills": [asdict(r) for r in results],
            "summary": {
                "skill_count": len(results),
                "error_count": error_count,
                "warning_count": sum(len(r.warnings) for r in results),
            },
            "note": RISK_DISCLAIMER,
        }
        print(json.dumps(payload, indent=2))
    else:
        print(format_audit_table(results))

    return 1 if error_count > 0 else 0
