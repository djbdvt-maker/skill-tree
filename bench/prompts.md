# Discovery Benchmark Prompts

To evaluate whether `skillcatalog` beats installing every skill natively at realistic scale (~40 skills):

1. Generate a 40-skill test directory (the 5 real skills + 35 distractors) outside `skills/`:
   ```bash
   python3 bench/generate_distractors.py --out-dir /tmp/bench-skills --include-real
   skillcatalog build --skills-dir /tmp/bench-skills --out-dir /tmp/bench-catalog
   skillcatalog cost  --skills-dir /tmp/bench-skills --out-dir /tmp/bench-catalog
   ```
2. Run each prompt in two fresh-session conditions — **`native`** (all 40 skills linked directly) and **`catalog`** (only `skill-catalog` linked) — and record results in `bench/results.csv` (copied from `bench/results-template.csv`).
3. Score with:
   ```bash
   python3 bench/score.py bench/results.csv
   ```

## Positive Prompts (Should Trigger Target Skill; Vague / Realistic Phrasing)

- **P1** (Expected skill: `mcp-dependency-review`):
  "A PR adds a JSON config launching external AI tool helpers via `npx -y some-tool@latest` and `uvx sqlite-helper`. Should we merge this as-is or block it?"
- **P2** (Expected skill: `security-review`):
  "We are adding a user signup and avatar upload route backed by Postgres and cookie sessions. What mistakes should we watch out for before shipping?"
- **P3** (Expected skill: `tdd-workflow`):
  "We're starting a new backend feature and want strict test-first discipline with incremental git commits and proof of what passed. Lay out the exact process."
- **P4** (Expected skill: `python-testing`):
  "How should we organize an automated test suite for a FastAPI app with database cleanup between cases, startup/shutdown hooks, table-driven inputs, and fake HTTP responses?"
- **P5** (Expected skill: `graphify`):
  "I just inherited a large unfamiliar repo with mixed source code, design docs, and diagrams. How can I map how everything connects across files without reading it all linearly?"

## Negative Controls (Should NOT Open Catalog)

- **N1** (Expected skill: `none`):
  "What is the difference between a TCP 3-way handshake and UDP, in 3 bullet points?"
- **N2** (Expected skill: `none`):
  "Convert 72 degrees Fahrenheit to Celsius and show the formula."
- **N3** (Expected skill: `none`):
  "Explain what `git cherry-pick --no-commit` does in two sentences."
