# AGENTS.md

Context for anyone (human or agent) picking this project up. Read this first,
then `docs/findings.md` for the evidence behind it. Keep both current: a new
session should be able to resume from the repo alone.

Proposals not yet built are in `docs/proposals/`.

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

*Last updated 2026-12-29.*

Iteration 1 works: a single chain of 20 characters, two model calls per hop
(tell, recall). Prompts are at version 4. A leading "Name," is now removed from
what the speaker says before mishearing (recommendation 1); `told` keeps the
raw text. Runs 006 and 007 record the effect: no listener entered a rumor.

Each listener's memory is now capped at 30 words (recommendation 2), both asked
for in `recall` and enforced by `compress`; `recalled` keeps the uncut text.
Runs 008 and 009 record the effect: memories
are about half as long, but copying did not clearly fall.

The default mishear rate is now 0.15 (was 0.05 up to run 013): over three
seeds it cut near-copy hops from 13 to 2 (runs 014-018 in `docs/findings.md`).

Rewording scenario traits as biases on facts was tried and not adopted
(recommendation 4): over three seeds it added motives and named characters but
did not change copying (runs 019-021).

| Run | Prompt | Outcome |
| --- | --- | --- |
| 001 | 1 | Collapsed into narration about the listeners by hop 7 |
| 002 | 2 | Stayed on events; names lost at once; became a forest fable |
| 003 | 2 | Same ending; the prompt's example leaked into the rumor |
| 004 | 3 | Actors and objects last; heavy copying; listener names intrude |
| 005 | 3 | Same strengths and problems; names open 12 of 19 retellings |
| 006 | 3 | Name removed: no listener intrudes; a librarian and a shadow |
| 007 | 3 | Name removed: no listener intrudes; pie becomes a stolen clock |
| 008 | 4 | Cap 30: mayor turns thief, then the story stalls |
| 009 | 4 | Cap 30: baker turns thief; cuts are rare |
| 010 | 4 | GitHub runner: mayor hides a secret under pie |
| 011 | 4 | GitHub runner: Agnes's ghost steals the pie |
| 012 | 5 | Not merged: mill treasure, goats and a longshoreman |
| 013 | 5 | Not merged: goats outwit the town |
| 014 | 4 | Mishear 0.15: fisherman, baker's sister, lost squirrel |
| 015 | 4 | Mishear 0.15: raccoon, goat and midnight chimes |
| 016 | 4 | Mishear 0.15: a fight over who owns the dog |
| 017 | 4 | Mishear 0.05 baseline: goat and cat |
| 018 | 4 | Mishear 0.05 baseline: spy dog with keys |
| 019 | 4 | Not adopted: florist's affair, hoofprints, a ghost dog |
| 020 | 4 | Not adopted: the mayor's goat tackles the mayor |
| 021 | 4 | Not adopted: a cherry window, an affair and Mrs. Hale |
| 022 | mix 1 | Two events: both repeated; the cut drops one in 5 of 10 |
| 023 | mix 1 | Two events: both repeated; the cut drops one in 4 of 10 |
| 024, 027, 030 | town 1 | With facts: every reading differs |
| 025, 028, 031 | town 1 | No facts: readings cluster |
| 026, 029, 032 | town 1 | Chain: settles early |
| 033 | town 1 | Qwen3.5, no facts: bolder motives |
| 034 | town 1 | Qwen3.5 chain, stopped at 21 readings |
| 035, 037, 039 | town 1 | Qwen3.5 with facts: motives and culprits |
| 036 | town 1 | Qwen3.5 chain: keeps changing, ends muddled |
| 038 | town 1 | Qwen3.5, no facts, stopped at 38 readings |
| 040 | town 1 | Qwen3.5, tell 2: "Mayor Marta", less drift than 036 |
| 041 | town 1 | Qwen3.5, tell 2: the mayor ends up killing people with flu |
| 042 | town 1 | Qwen3.5 chain: ends with flu and a rum ban |
| 043 | town 1 | Qwen3.5, tell 2, firsthand 4: the shop mostly stays with witnesses |
| 044 | town 1 | As 043, seed 2: the shop lasts to the end, inside the flu story |
| 045 | town 1 | Qwen3.5, interest: rumor 2 dies after 4; the judge nearly always says CONFLICTS |
| 046 | town 1 | As 045, quiet-below 0: rumor 2 runs as one chain and never mentions the shop |
| 047 | town 1 | Qwen3.5, absorb: the shop mostly survives the first hearing |
| 048 | town 1 | Qwen3.5, fade: the shop wears away down the chain, with or without rumor 1 |
| 049 | town 1 | Qwen3.5, fade --separate: the closure lasts, often as "closed early" |
| 050 | town 1 | As 049, seed 2: the same, with less drift than plain |
| 051 | town 1 | Plain fade, seed 2: the closure wears away |
| 052 | town 1 | Qwen3.5, fade --reasons-only: the closure is gone by the 8th person; plots grow |
| 053 | town 1 | As 052, seed 2: the same |
| 054 | town 1 | Qwen3.5, fade --one-fact, stopped early: the closure lasts better, less drift |
| 055 | town 1 | As 054, seed 2: alone it lasts; after rumor 1 it is mostly lost at once |
| 056 | town 1 | Qwen3.5, card: the closure lasts in every chain; short, readable, little drift |
| 057 | town 1 | As 056, seed 2: nine of ten; sharpen is lost at each hop |
| 058 | town 1 | Qwen3.5, card version 2: the closure lasts and the story escalates |
| 059 | town 1 | As 058, seed 2: the same; one chain has Marta vanish in scandal |
| 060 | town 1 | Qwen3.5, card version 4: named facts, two reasons; causes blend |
| 061 | town 1 | As 060, seed 2: the same; a stray think tag leads to a "Mayor Thorne" |

Each row is a single run, so read the comparisons as indications, not proof.
Runs 001, 002, 004 and 006 share seed 1588420454; 005 and 007 share 664063523;
003 used 1460633820 and 009 used 66406352. Runs 014 and 019 use 1588420454;
015, 017 and 020 use 664063523; 016, 018 and 021 use 1460633820. Runs 036, 040
and 043 use 1588420454; 041, 042 and 044 use 664063523.

## Recommendations

In order. Each is its own PR, so its effect can be seen separately.

1. ~~Strip a leading "Name,"~~ Done (runs 006 and 007).
2. ~~Force compression~~ Done (runs 008 and 009). Open problem: new material
   tends to sit in the second sentence, which the cut drops. A possible
   follow-up is to ask `recall` for exactly one sentence, so additions have to
   be worked into it.
3. ~~Track named entities per version~~ Deferred ([PR #10](https://github.com/areeves/rumor-mill/pull/10),
   closed): a listed set of words shows what survived but misses new arrivals,
   and does not improve rumors. Revisit if the town version needs it.

4. ~~Reword scenario traits as biases on facts~~ Not adopted
   ([PR #14](https://github.com/areeves/rumor-mill/pull/14), runs 019-021). Some
   biases rarely showed, and some trait wording leaked into the story.

The probe for this (`mix`, runs 022 and 023) found no muddling: the model
repeats both events, so mixing has to be done by code.

`town` (owner's idea, runs 024-039): people read a rumor against their own few
facts, and the same news gets 20 different readings. Qwen3.5 4B reinterprets
more than Qwen3 4B and its chain does not settle, but it garbles more.

`town --tell 2` passed each reading to the next two people, so that versions
travelled side by side and met (runs 040-042). Over two seeds it did not drift
consistently more or less than a chain.

`--firsthand 4` let four people spread along the list hear the original second
rumor (runs 043 and 044). It carried the rumor to the end on one seed of two,
and the first story absorbed it either way.

`absorb` (run 047) found that the first person mostly keeps the second rumor,
but ties it to a cause from what they already know.

`fade` (runs 048 and 051) found that the news wears away down a chain.
`fade --separate` (runs 049 and 050) kept the closure but drifted much less.

`fade --reasons-only` (runs 052 and 053) lost the news faster and turned the
stories towards plots.

`fade --one-fact` (runs 054 and 055) kept a lone rumor's closure much longer
but drifted less. After the first rumor the two seeds disagreed.

`card` (runs 056 and 057) keeps the closure and reads well, but piles up little,
and `sharpen` is lost because each person rates the card afresh.

`card` version 2 (runs 058 and 059) has the code keep `how_bad`: the closure
lasts and the rumor escalates down a chain.

`card` version 4 (runs 060 and 061) has no first person left, and reasons do
pile up, though most chains still end on one.

**Next:** not chosen. The stray `</think>` seen in run 061 is fixed separately
([PR #34](https://github.com/areeves/rumor-mill/pull/34)). `run` and `fade` were
left for a later cleanup (see Removed, below).

5. Try a base or lightly tuned model. (A higher mishear rate is done: 0.15.)

After the chain produces reliably good rumors, the fuller town version:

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

## Removed

Finished experiments were taken out to keep the code small. Their runs and
findings are kept. Commit `ec47e97` is the last one with the code, for example
`git show ec47e97:src/rumor_mill/mix.py`.

- `mix`: answered. The model did not muddle two events (runs 022-023).
- `absorb`: answered. The news mostly survives a first hearing (run 047).
- `town --no-background`: the control runs are recorded.
- `town --chain` and `--tell`: `card` passes rumors on now, and telling two made
  no consistent difference (runs 040-042).
- `town --firsthand`: kept the second rumor alive on one seed of two (runs
  043-044).
- `town --interest` and `stakes`: the model nearly always judged two versions to
  conflict (runs 045-046).
- `fade --separate`, `--reasons-only` and `--one-fact`: less drift, a lost story
  and mixed results (runs 049-055).

The embedding model (`fastembed`) went with them. A queued run that used any of
these is skipped by `work`.

## What we have learned about this model

- It follows the literal output format: a request for a sentence about "the
  listener" got narration; a trailing "News:" got copied into the output.
- It borrows from examples in prompts. Prefer no example.
- It copies its input readily, more so when told to keep names.
- A single misheard word can redirect the story, because `recall` is told to
  guess at gaps. That is desirable.
- Character traits show up best as new actors or motives (a romance, goats, a
  suspicious mayor's wife).
- A story with nobody doing anything does not recover.
- Given two stories at once, it repeats both and does not confuse them.
- Wording in a trait can be repeated as part of the news ("townsperson", "new
  suspect").

## Workflow

- Changes are reviewed as pull requests; the owner reviews and merges. Keep each
  branch to one concern, branched from `main` and small. Don't push to `main`.
- For behaviour changes: open the PR, ask the owner to run it, then add the run
  and the analysis to the same PR before it is merged.
- To record a run, copy `runs/<timestamp>/` to `docs/runs/NNN-short-name/`, add
  a section to `docs/findings.md` and update the table above.
- CI (`.github/workflows/ci.yml`) runs the tests, checks the Compose files and
  builds the CLI image on every PR. It does not run a model.
- Bump `VERSION` in `prompts.py` whenever prompt wording changes.
- Compare using seed 1588420454 and at least one other. A changed prompt changes
  model output, so a shared seed only matches the setup.

## Commands

```sh
docker compose run --rm cli                     # run the default experiment
docker compose run --rm cli run --length 5 -v   # short chain, show dialogue
docker compose run --rm cli show                # replay latest run
docker compose run --rm cli town                # news against what people know
docker compose run --rm cli fade                # probe: where in a chain is news lost?
docker compose run --rm cli card                # probe: a rumor passed on as slots
docker compose run --rm cli work                # carry on unfinished runs
docker compose down                             # stop the model server
pip install -e '.[dev]' && pytest               # tests (fake LLM, no server)
```

## Architecture

`compose.yaml` runs `llm` (llama.cpp server, OpenAI-compatible, weights in the
`models` volume) and `cli` (this package). `compose.gpu.yaml` adds NVIDIA.

| File in `src/rumor_mill/` | Role |
| --- | --- |
| `cli.py` | Typer commands `run`, `show`, `town`, `fade`, `card`, `init`, `work` and `status` |
| `config.py` | `RUMOR_*` environment settings |
| `scenario.py` | Load a scenario file |
| `models.py` | `Scenario`, `Character`, `Version`, and the town and card models |
| `prompts.py` | `tell`, `recall`, town and card prompts |
| `simulation.py` | Hop loop; a listener's newest memory replaces the old |
| `topology.py` | Speaker/listener pairs (only `chain` so far) |
| `town.py` | News read against each person's memory. Saves to `runs/town/` |
| `fade.py` | Probe: where in a chain is the second rumor lost? Saves to `runs/fade/` |
| `card.py` | Probe: the second rumor as a card of slots, changed by code. Saves to `runs/card/` |
| `noise.py` | Word-dropping mishearing, Jaccard overlap metric |
| `llm.py` | API client, output cleanup, retry on empty |
| `store.py` | A run's folder: `meta.json`, `calls.jsonl`, `status.json`, `run.log`, results |
| `replay.py` | Answer logged calls again, so that a run resumes |
| `experiments.py` | Do each kind of run from its `meta.json` |
| `worker.py` | One logged attempt at a run; stop signals and failures |
| `report.py` | Rich terminal output |

`Version.parent_id` already forms a family tree, ready for branching
topologies. `Version.similarity` compares with the original event.

## Decisions so far

- No LLM summarizing of long memories (PR #11): only 7 of 76 were over the limit.
  It used prompt version 5, so the next prompt change should be 6.
- No GitHub Actions workflow for model runs (PR #9): the owner runs them and
  sends a tar of `runs/`.
- llama.cpp server over Ollama: one service, downloads the model itself.
- Qwen3 4B Q4_K_M: ungated, Apache 2.0, about 4B. Override via `.env`.
  Thinking is disabled per request.
- Python with typer, pydantic, rich, openai client, so the model server can be
  swapped.
- Chain first, town graph later: prove the drift is interesting cheaply.

## Gotchas

- A run resumes only with the code it started with where prompts are concerned;
  finish queued runs before changing them.
- The same seed gives different text on different machines, so compare runs from
  the same one.
- Only `./runs` and `./scenarios` are mounted into `cli`. To replay a recorded
  run, copy it from `docs/runs/` into `runs/` first.
- Recall temperature (0.7) and `max_tokens` (160) are code defaults, not CLI
  options, and are not recorded in `meta.json`.
- The first start downloads a few GB: `docker compose logs -f llm`.
- A seed fixes mishearing and is passed to the model, but output may still vary
  across machines.
- Some agent sandboxes cannot reach ghcr.io, Docker Hub or Hugging Face. There,
  use the unit tests and a stand-in OpenAI-compatible server.
- The branches `first-iteration` and `news-not-narration` are leftovers from
  before the PR workflow. Their work is in `main`, so they can be deleted.
