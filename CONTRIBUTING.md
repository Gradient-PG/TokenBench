# Contributing

Communication happens on Discord (in Polish). Code, docs and commit messages are in English.

## How we work

- Tasks are GitHub issues labeled `task`. Each task is done **in a pair**: each person owns one half (A/B) and is the backup for the other half.
- Expected effort: 3–5 h per week. If you can't make it in a given week, say so in the task thread — that's fine, silence is not.
- Every result goes into this repo through a pull request. Nothing lives only on someone's laptop or in a Discord message.

## First-time setup (step by step)

1. Install Python 3.11+ and git. Docker is optional for now.
2. Clone the repo and install it:
   ```bash
   git clone https://github.com/<ORG>/tokenbench.git
   cd tokenbench
   python -m venv .venv
   source .venv/bin/activate        # Windows: .venv\Scripts\activate
   pip install -e ".[dev]"
   pytest                           # should pass
   ```
3. Introduce yourself with a PR: add your GitHub handle to `docs/team.md` (see "Your first PR" below).

## Workflow: branch → PR → review → merge

```bash
git checkout main
git pull
git checkout -b p3/beads-install          # <task-id>/<short-description>
# ... work ...
git add docs/methods/beads.md
git commit -m "P3: describe Beads installation and agent usage"
git push -u origin p3/beads-install
```

Then open a Pull Request on GitHub:
- Title starts with the task ID, e.g. `P3: Beads installation notes`.
- Fill in the PR template.
- Request a review from your pair partner. One approval is enough to merge docs; code needs CI passing too.

**Open your PR early** — a draft PR with half the work is better than a perfect file nobody has seen. Checkpoints are measured by PRs.

## Your first PR

1. Create a branch `onboarding/<your-handle>`.
2. Add a line to `docs/team.md`: `| <name> | @<github-handle> | <task you took> |`.
3. Open a PR. Done — you know the whole workflow now.

## Writing docs for spikes and methods

Use `docs/_template.md`. Keep it short. Every factual claim needs a link and a confidence level (high / medium / low). If something cannot be verified, write that explicitly and propose how we could test it ourselves.

## Code style

- `ruff` for linting and formatting: `ruff check . && ruff format .`
- Tests with `pytest`. New code in `tokenbench/` should come with at least one test.
- No API keys in the repo. Use environment variables (see `.env.example`).
