# TokenBench

**Benchmarking token-reduction methods for AI coding agents.**

TokenBench measures how much context-management techniques actually save when used by coding agents — in tokens, in task success, and in money. We compare standard context compaction with newer, largely untested approaches such as external agent memory (e.g. [Beads](https://github.com/steveyegge/beads)) and context trees, under one reproducible harness.

> Status: **early setup** (Dec 2026). Nothing here is a result yet.

Project of the [Gradient](https://github.com/) student research group, Gdańsk University of Technology.

## Research questions

1. How many input / output / cached tokens does each method save relative to a no-management baseline?
2. Does the saving come at the cost of task success rate?
3. What is the net cost per solved task (USD) under current API pricing, including prompt caching?

## Repository layout

```
tokenbench/        Python package: harness, runners, metrics, cost calculation
tests/             Unit tests (pytest)
schema/            JSON Schema of the unified result format
configs/           Experiment configs (agent, model, method, task set)
results/           Run outputs (small JSON only; large logs go elsewhere, see results/README.md)
docs/
  spikes/          Short technical investigations (agent, tasks, local LLM)
  methods/         One file per token-reduction method
  related.md       Related work notes
  venues.md        Candidate publication venues
  budget.md        API budget model
paper/             Paper sources (LaTeX) and refs.bib
```

## Quick start

```bash
git clone https://github.com/<ORG>/tokenbench.git
cd tokenbench
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest
```

If `pytest` passes, your setup works. Next: read [CONTRIBUTING.md](CONTRIBUTING.md).

## Principles

- **One harness, one way to run.** Every experiment is launched the same way by every member.
- **One result format.** Every run produces a JSON file valid against `schema/run_result.schema.json`.
- **No invented numbers.** Every price has a source and a date; every claim in the paper traces to a file in `results/`.
- **Pinned versions.** Each method is pinned to a specific repo and commit (or our own documented implementation).

## License

MIT — see [LICENSE](LICENSE).
