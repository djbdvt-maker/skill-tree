# skill-tree

A personal, git-backed skill library and two-tier loader for **Claude Code** and **Antigravity**.

## Architecture

- **Core tier (`core.txt`)**: Always-on skills symlinked directly into `~/.claude/skills/` and `~/.gemini/config/skills/` by `tools/skill-core`. Keep this small to minimize per-session token cost.
- **Library tier (`skills/`)**: On-demand skills indexed by `tools/build_catalog.py` into two generated files (both gitignored):
  - `catalog/LIBRARY.md` — all non-core skills clustered by TF-IDF similarity.
  - `catalog/SKILL.md` — compact range index (`Skills (#)` and `Lstart–Lend` line ranges) so agents slice only the matching cluster.

## Prerequisites

- `git`, `bash`, `python3`, `PyYAML` (`sudo dnf install python3-pyyaml` or `pip install pyyaml`)

## Commands

```bash
# Manage upstream skills
skill list <repo-url> [keyword]
skill add <repo-url> <name>... [--no-push]
skill update [--no-push]
skill remove <name>... [--no-push]
skill audit [name]
skill status

# Manage core vs catalog symlinks
skill-core list
skill-core add <name>...
skill-core remove <name>...
skill-core sync
skill-core report
```

Mark locally edited skills as `own   -` in `sources.txt` so `skill update` skips them.

## Tests

```bash
python3 -m unittest discover -s tests -v
```
