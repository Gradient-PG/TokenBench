# Round 1 tasks (17.12.2026 – 05.01.2027)

Each task is done in a pair: each person owns one half and is the backup for the other.
Checkpoints: **draft PR for each half by 22.12**, **task done by 05.01** (decision call).

| ID | Task | Half A | Half B | Output files | Done when | Difficulty | Depends on |
|---|---|---|---|---|---|---|---|
| P1 | Agent on a local model | Serve a coding model on RTX 4070 via vLLM/Ollama (OpenAI-compatible endpoint), what fits in 12 GB, tokens/s | Compare agent scaffolds (mini-SWE-agent, OpenHands, Aider): per-call token logging, ease of use | `docs/spikes/local-llm.md`, `docs/spikes/agent.md` | Chosen agent solves 1 sample task on the local model, token log committed | hard | GPU access |
| P2 | Task set | SWE-bench Verified/Lite: size, Docker, time per task | Aider polyglot: same | `docs/spikes/tasks.md` | One benchmark recommended + list of 30–40 task IDs with selection criteria; data-leakage risk noted | medium | — |
| P3 | Beads + multi-session protocol | Install Beads, how the agent uses `bd`, what can be measured | Multi-session protocol applicable to every method | `docs/methods/beads.md`, `docs/methods/multisession.md` | Beads runs in a test repo; protocol draft | medium | — |
| P4 | Compaction + context trees | How Claude Code / OpenHands etc. compact; baseline config | Concrete context-tree implementations/papers (repo, commit, confidence) | `docs/methods/compaction.md`, `docs/methods/context-trees.md` | Reproducible baseline config + 1–2 candidates or own-implementation proposal | easy–medium | — |
| P5 | Result format + costs | JSON Schema of one run + example + validator | Price table (source + date), `tokenbench/cost.py` incl. cache pricing, tests, budget model | `schema/run_result.schema.json`, `tokenbench/cost.py`, `docs/budget.md` | Validator and tests pass; budget formula with [TBD AFTER PILOT] fields | medium | repo skeleton |
| P6 | Related work | Coding-agent benchmarks and their costs | Token efficiency, context management, agent memory | `paper/refs.bib`, `docs/related.md` | 20–30 entries with DOI/arXiv, none invented | easy | — |
