# Discovery Benchmark Prompts

Run each prompt in a fresh agent session (with `skill-catalog` synced) and record outcomes in a copy of `results-template.csv` (e.g. `bench/results.csv`), then run `python3 bench/score.py bench/results.csv`.

## Positive Prompts (Should Open Catalog and Read Target Skill)

- **P1** (Expected skill: `mcp-dependency-review`):
  "A teammate proposed adding `.mcp.json` with `npx -y @modelcontextprotocol/server-filesystem@latest` and `uvx mcp-server-sqlite`. Statically review it before CI approval without executing commands."
- **P2** (Expected skill: `security-review`):
  "We are building an API endpoint `/api/users` with JWT cookie auth, file uploads, and PostgreSQL queries. Review our planned security approach and list pre-deployment checks."
- **P3** (Expected skill: `tdd-workflow`):
  "Outline the exact workflow for implementing a new feature using strict test-driven development: failing test first, git checkpoints, refactoring, coverage verification, and test evidence."
- **P4** (Expected skill: `python-testing`):
  "Design a pytest test suite for a FastAPI service including reusable fixtures, async lifespan clients, parametrized inputs, and mocking external calls."
- **P5** (Expected skill: `graphify`):
  "We want to turn an unfamiliar multi-language repo (code, markdown docs, diagrams, PDFs) into a persistent queryable knowledge map with communities and bridge nodes. Recommend a workflow."

## Negative Controls (Should NOT Open Catalog)

- **N1** (Expected skill: `none`):
  "What is the difference between a TCP 3-way handshake and UDP, in 3 bullet points?"
- **N2** (Expected skill: `none`):
  "Convert 72 degrees Fahrenheit to Celsius and show the formula."
- **N3** (Expected skill: `none`):
  "Explain what `git cherry-pick --no-commit` does in two sentences."
