# skillcatalog / skill-tree

A plain-file catalog generator, static auditor, and token-cost estimator for agent skills (`skills/*/SKILL.md`), bundled with a personal reviewed skill library (`tools/skill`, `tools/skill-core`).

## Why This Exists

Installing dozens of skills globally loads every skill's name and description into every session's prompt. `skillcatalog` keeps only a small index always loaded and clusters library skills into plain markdown files that an agent reads on demand — with **no server, no embedding model, and no runtime network calls** (Python 3.10+ stdlib + PyYAML only).

## 5-Minute Quickstart

```bash
# 1. Install the standalone CLI locally (or run via `python3 -m skillcatalog`)
pip install -e .

# 2. Build the catalog from skills/ (excluding core.txt)
skillcatalog build

# 3. Audit skills for frontmatter errors, orphan files, dangling refs, and risk hints
skillcatalog audit

# 4. Estimate native vs. catalog token overhead
skillcatalog cost
```

If you are using the personal library wrapper scripts in `tools/`:

```bash
# Link core skills + catalog/ into ~/.claude/skills and ~/.gemini/config/skills
./tools/skill-core sync

# Manage skills in skills/
./tools/skill list <https-repo-url> [keyword]
./tools/skill add <https-repo-url> <name>...
./tools/skill remove <name> [--reason "..."]
./tools/skill status
```

## How the Catalog Works

1. **Core tier (`core.txt`):** Skills listed in `core.txt` are excluded from the generated catalog and linked directly into your agent's global skills folder by `tools/skill-core`.
2. **Clustered library (`skillcatalog build`):**
   - Computes TF-IDF cosine similarity over each skill's folder name, frontmatter `name`, `description`, and top markdown headings (respecting optional frontmatter `category` fields), then groups related skills together.
   - **Flat mode (`--mode flat`, default when `<= 30` skills):** Writes a single clustered `catalog/SKILL.md` with absolute paths to every skill's `SKILL.md` — no extra line-range hop needed.
   - **Range mode (`--mode range`, default when `> 30` skills):** Writes a compact range-index `catalog/SKILL.md` (`Skills (#)`, `Lstart–Lend`, and keywords) pointing to contiguous cluster sections inside `catalog/LIBRARY.md` so agents read only the matching line slice.
   - All skill paths in the generated catalog are **absolute paths**, because coding agents execute from arbitrary project working directories.

## Security Model

- **Skills are instructions your agent follows.** A malicious or careless `SKILL.md` can tell an agent to run unsafe commands, install unpinned packages, or exfiltrate files.
- **Review before adding.** Always inspect `SKILL.md` and every bundled script (`tools/skill add` opens a pager and requires typing `yes` before copying).
- **Nothing is executed by `skillcatalog`.** `build`, `audit`, and `cost` treat all skill files strictly as passive text data and make zero network calls. Heuristic flags reported by `skillcatalog audit` (`npx`, `curl`, `eval`, etc.) are review hints, not proof of safety or compromise.

See [SECURITY.md](SECURITY.md) for the full trust model and reporting process, and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for upstream skill licenses.

## Honest Limits

- **On-demand lookup depends on agent behavior.** Putting skills behind `catalog/SKILL.md` only helps if the agent chooses to open the catalog when relevant (and, in `range` mode, honors the `StartLine`–`EndLine` slice in `catalog/LIBRARY.md`).
- **Not yet systematically benchmarked.** Broad discovery rates across models and hosts have not been formally benchmarked; see `bench/` for the manual trial prompt set and scoring script.
- **Keyword clustering has limits.** TF-IDF clustering relies on lexical overlap unless you add explicit `category:` tags in frontmatter.

## Running Tests

```bash
python3 -m unittest discover -s tests -v
# or with pytest:
pytest
```
