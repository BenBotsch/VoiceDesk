# AGENTS.md

## Commands

- Set up: `uv sync --frozen --group tts`
- Test: `uv run pytest`
- Lint: `uv run ruff check . && uv run ruff format --check . && uv run mypy`
- Check generated tables: `uv run voicedesk report --check`
- Measure again: `uv run voicedesk evaluate --split test --decider rules --input typed`

## Rules

- Work directly on `develop`. Ask before every push. `main` only receives releases.
- Write Conventional Commits in English. Never add a `Co-Authored-By` trailer or a tool signature.
- Never edit numbers in `results/` or `README.md` by hand. They come from runs.
- Tune prompts and rules on the `dev` cases only. Look at a wrong `test` case to describe it, not
  to fix it.
- A changed rule in `company/` needs the same change in `src/voicedesk/policy.py` and a test.
- Everything in `company/` is invented. Never add data of real people or companies.
- Piper is under the GPL. Call it as a command and never import it.

## Pitfalls

- The orders are written around 2026-12-15 (`voicedesk.evaluate.TODAY`). Another day changes the
  expected decisions.
- `models/` and `speech/` are not versioned. `speech/clean/` is reused, so delete a file there after
  changing the text of its case.
