# Security Policy

## Trust Model

- **Skills are untrusted until reviewed.** A skill is natural-language prompt instructions (and sometimes helper scripts) that an AI coding agent will read and follow. Treating third-party skills like executable dependencies is essential.
- **Static inspection only.** `skillcatalog` (`build`, `audit`, `cost`) never executes scripts, commands, or MCP servers referenced inside `skills/`, and makes zero network requests at runtime.
- **Interactive review gate.** `tools/skill add` displays all files, executable scripts, static audit warnings, and pattern hints in your pager and requires typing `yes` before copying a skill into `skills/`.
- **Audit hints are not guarantees.** `skillcatalog audit` surfaces common signals (e.g., `npx`, `pip install`, `--break-system-packages`, `curl`, `wget`, `sudo`, `eval`, `base64`, `$VAR` external paths, dangling links) to guide manual review. A clean `audit` output does **not** prove a skill is safe.

## Reporting Issues

If you discover a security issue in `skillcatalog`, `tools/`, or an included skill:

1. Avoid posting sensitive credentials or live exploit details in public issues.
2. Open a private GitHub Security Advisory on the repository (or contact the repository maintainer directly) with reproduction steps and affected file paths.
