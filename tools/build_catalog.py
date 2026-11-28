#!/usr/bin/env python3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"
OUT = ROOT / "catalog" / "SKILL.md"
core_file = ROOT / "core.txt"
core = {l.strip() for l in core_file.read_text().splitlines() if l.strip()} if core_file.exists() else set()

def frontmatter(path):
    t = path.read_text(encoding="utf-8", errors="replace")
    parts = t.split("---", 2)
    if not t.startswith("---") or len(parts) < 3:
        return None
    try:
        import yaml
    except ImportError:
        sys.exit("PyYAML needed: sudo dnf install python3-pyyaml")
    try:
        d = yaml.safe_load(parts[1])
    except Exception:
        return None
    return d if isinstance(d, dict) else None

entries, errors = [], []
for md in sorted(SKILLS.glob("*/SKILL.md")):
    fm = frontmatter(md)
    if not fm or not fm.get("name") or not fm.get("description"):
        errors.append(str(md.relative_to(ROOT)))
        continue
    if md.parent.name in core:
        continue
    desc = " ".join(str(fm["description"]).split())
    entries.append((md.parent.name, desc, md))

if errors:
    sys.exit("Missing or invalid name/description in:\n  " + "\n  ".join(errors))

lines = [
    "---",
    "name: skill-catalog",
    "description: Use before starting any non-trivial task. Lists extra skills available on demand; if one matches the task, read its SKILL.md first and follow it.",
    "---",
    "",
    "# Skill catalog",
    "",
    "If a skill below matches the task, read the file at its path and follow it. Otherwise ignore this list.",
    "",
]
for name, desc, md in entries:
    lines.append(f"- **{name}**: {desc}\n  Path: `{md}`")

text = "\n".join(lines) + "\n"
OUT.parent.mkdir(exist_ok=True)
OUT.write_text(text, encoding="utf-8")
print(f"Wrote {len(entries)} skills (~{len(text)//4} tokens) to {OUT}")
