# rumor-mill

Watch a rumor mutate as characters played by a small local LLM pass it along.

The most promising experiment is `card`: each listener's model sorts what it
heard into slots (who, did what, why...), the code changes one of them, and the
model tells it again. Ten chains of eight people take about half an hour on the
machine the recorded runs came from.

**Coming back to this?** Start with "Where to resume" in [AGENTS.md](AGENTS.md).
[Findings](docs/findings.md) holds the evidence from each run.

## Run it

Needs Docker with Compose.

```sh
docker compose run --rm cli card
```

The first run downloads the llama.cpp image and about 2.7 GB of model weights
(Qwen3.5 4B, Q4_K_M). To watch the download: `docker compose logs -f llm`.

The model server keeps running afterwards. Stop it with `docker compose down`.

## Commands

```sh
docker compose run --rm cli card                  # a rumor passed on as slots, one change each
docker compose run --rm cli town                  # same news, different knowledge
docker compose run --rm cli fade                  # where in a chain is new news lost?
docker compose run --rm cli run --length 5 -v     # the first experiment: a chain with mishearing
docker compose run --rm cli show                  # replay the latest `run`
docker compose run --rm cli --help
```

With no command, `docker compose run --rm cli` does `run`.

A seed is passed to the model, though output can still vary between machines and
builds.

## Long runs

Every run can be stopped and carried on. Its folder holds the settings, each
model call as it was answered, the results and `run.log`: what was printed,
each call's duration, warnings and errors.

```sh
docker compose run --rm --no-deps cli init fade --seed 42   # create, don't run; prints the ID
docker compose run --rm cli work                            # do every unfinished run, oldest first
docker compose run --rm cli work <ID>                       # or just one
docker compose run --rm --no-deps cli status                # how far each has got
docker compose --profile worker up -d worker                # keep working, also after restarts
docker compose --profile worker logs -f worker
docker compose --profile worker down                        # stop the worker and the model
```

`init` takes the same options as `run`, `town`, `fade` and `card`, which still
create and do a run in one go. A run resumes by answering its calls from
`calls.jsonl` until they run out. It must use the same model, and the same code:
if a prompt differs from the logged one, the run is marked failed. A run that
fails three times with no progress is also given up on; `work --retry-failed`
tries again. An unreachable model server does not count.

If `run.log` says an attempt "ended without saying why", the process was killed
or Docker or the machine stopped. The model server's own log is
`docker compose logs llm`.

Each run is saved under `runs/`, in a folder named for when it was made. To change the model or file
ownership, copy `.env.example` to `.env`. For an NVIDIA GPU:

```sh
docker compose -f compose.yaml -f compose.gpu.yaml run --rm cli
```

The llama.cpp image is pinned to build 13719, the one in use when the project was
set down. To try another, set `LLAMA_TAG` in `.env` (the GPU file names its own
tag).

## Layout

| File | What to change there |
| --- | --- |
| `scenarios/*.yaml` | The event and the characters |
| `src/rumor_mill/scenario.py` | Scenario loading |
| `src/rumor_mill/card.py` | The card and the changes made to it |
| `src/rumor_mill/prompts.py` | How people tell and remember |
| `src/rumor_mill/topology.py` | Who talks to whom |
| `src/rumor_mill/simulation.py` | Memory rules |
| `src/rumor_mill/noise.py` | Mishearing and drift metric |
| `src/rumor_mill/llm.py` | Model API (any OpenAI-compatible server) |

"Overlap" is the share of words a version has in common with the original. It is
a rough signal: a faithful paraphrase also scores low.

## Tests

```sh
pip install -e '.[dev]'
pytest
```
