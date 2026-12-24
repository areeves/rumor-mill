# AGENTS.md

Context for anyone (human or agent) picking this project up.

## Goal

A thought experiment: what mildly interesting results can a small (about 4B)
local LLM produce given a well-built process and lots of running time? Quality
is expected to be modest. Language applications are preferred over code
generation, because they are harder to brute force with scored mutation.

The chosen experiment is a **rumor mill**: characters pass news along and it
distorts. Success means amusing, traceable drift, not accuracy.

## Guiding design

- Code owns the process; the model only fills narrow blanks.
- State lives outside the model. Each call sees only what it needs.
- Where possible, code enforces or measures things, not the model.
- Only what the listener *remembers* is carried forward. No call sees the
  original event except the witness's first retelling.

## Current state

Iteration 1: a single chain of 20 characters, two model calls per hop
(tell, recall). It has run end to end with a real model. The result collapses
into mood narration around hop 7. See `docs/findings.md`.

## Workflow

Changes are reviewed as pull requests. Keep each branch to one concern and small
enough to review in one sitting. Don't push to `main` directly. Put run results
for behaviour changes in the PR description.

## Commands

```sh
docker compose run --rm cli                     # run the default experiment
docker compose run --rm cli run --length 5 -v   # short chain, show dialogue
docker compose run --rm cli show                # replay latest run
docker compose down                             # stop the model server
pip install -e '.[dev]' && pytest               # tests (fake LLM, no server)
```

## Architecture

`compose.yaml` runs `llm` (llama.cpp server, OpenAI-compatible, weights in the
`models` volume) and `cli` (this package). `compose.gpu.yaml` adds NVIDIA.

| File in `src/rumor_mill/` | Role |
| --- | --- |
| `cli.py` | Typer commands `run` and `show` |
| `config.py` | `RUMOR_*` environment settings |
| `scenario.py` | Load a scenario file |
| `models.py` | `Scenario`, `Character`, `Version` |
| `prompts.py` | `tell` and `recall` prompts |
| `simulation.py` | Hop loop; a listener's newest memory replaces the old |
| `topology.py` | Speaker/listener pairs (only `chain` so far) |
| `noise.py` | Word-dropping mishearing, Jaccard overlap metric |
| `llm.py` | API client, output cleanup, retry on empty |
| `store.py` | `runs/<timestamp>/meta.json` and `versions.jsonl` |
| `report.py` | Rich terminal output |

`Version.parent_id` already forms a family tree, ready for branching
topologies. `Version.similarity` compares with the original event.

## Decisions so far

- llama.cpp server over Ollama: one service, downloads the model itself.
- Qwen3 4B Q4_K_M: ungated, Apache 2.0, about 4B. Override via `.env`.
  Thinking is disabled per request.
- Python with typer, pydantic, rich, openai client, so the model server can be
  swapped.
- Chain first, town graph later: prove the drift is interesting cheaply.

## Next steps

Fix drift quality before adding features. Change one thing at a time and
compare with the same seed, over several seeds.

1. Rewrite `recall` to ask for the news itself, as believed ("who did what"),
   with no mention of speaker, listener or feelings. Consider one or two
   examples in the prompt.
2. Have `tell` pass on the news only, in fresh words.
3. Express traits as a bias on facts (Ned makes things bigger), not as
   personality to perform.
4. Optionally have code reject and retry a memory that mentions the speaker or
   listener by name (careful: they may legitimately enter the rumor).
5. Maybe lower the recall temperature. Also try a base or lightly tuned model.

Then, the fuller town version:

- Relationship graph with trust; code picks who talks to whom.
- Limited memory slots per character, so dull items drop out.
- Speakers favor recent and juicy items; colliding half-stories can merge.
- Consequences, e.g. a town meeting when enough people believe something.
- A separate pass answering fixed questions per version (who, what, where, how
  bad) to chart when details flipped.
- Seed mundane events, which leave more room to grow than serious ones.

Related ideas not being pursued yet: a simulated town newspaper, an invented
language's history, an in-world encyclopedia with rival scholars, a solvable
mystery generator, translation refinement by pairwise voting.

## Gotchas

- Only `./runs` and `./scenarios` are mounted into `cli`.
- The first start downloads a few GB: `docker compose logs -f llm`.
- A seed fixes mishearing and is passed to the model, but output may still vary
  across machines.
- Some agent sandboxes cannot reach ghcr.io, Docker Hub or Hugging Face. There,
  use the unit tests and a stand-in OpenAI-compatible server.
