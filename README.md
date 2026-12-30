# rumor-mill

Watch a rumor mutate as characters played by a small local LLM pass it along.

This first iteration is a single chain of 20 townsfolk. The first one witnesses
an event. Each hop makes two model calls:

1. **Tell:** the speaker retells their memory in their own voice.
2. **Recall:** the listener writes down, in a sentence or two, what they took from
   it, cut to at most 30 words.

Only that memory is carried forward, so distortion accumulates.

This is an experiment in progress. See [findings](docs/findings.md) for how runs
have gone, and [AGENTS.md](AGENTS.md) for current state, recommendations and
design.

## Run it

Needs Docker with Compose.

```sh
docker compose run --rm cli
```

The first run downloads the llama.cpp image and about 2.5 GB of model weights
(Qwen3 4B, Q4_K_M). To watch the download: `docker compose logs -f llm`.
On CPU, expect the 38 model calls to take several minutes.

The model server keeps running afterwards. Stop it with `docker compose down`.

## Options

```sh
docker compose run --rm cli run --length 5 -v     # short chain, show dialogue
docker compose run --rm cli run --mishear 0.05    # lose fewer words (default 0.15)
docker compose run --rm cli run --memory-words 20 # remember even less
docker compose run --rm cli run --seed 42         # reuse a seed
docker compose run --rm cli show                  # replay the latest run
docker compose run --rm cli mix                   # do two stories muddle together?
docker compose run --rm cli town                  # same news, different knowledge
docker compose run --rm cli town --tell 2         # each reading goes to two more
docker compose run --rm cli town --tell 2 --firsthand 4  # four hear later rumors directly
docker compose run --rm cli town --interest              # interest decides how many are told
docker compose run --rm cli absorb                       # is new news swallowed by old?
docker compose run --rm cli fade                         # where in a chain is new news lost?
docker compose run --rm cli fade --separate              # keep news apart from reasons
docker compose run --rm cli fade --reasons-only          # pass on only the guesses
docker compose run --rm cli fade --one-fact              # each listener uses one relevant fact
docker compose run --rm cli card                         # pass it on as slots, one change each
docker compose run --rm --no-deps cli stakes             # who cares about each rumor (no LLM)
docker compose run --rm cli --help
```

A seed fixes which words are misheard and is passed to the model, though model
output can still vary between machines and builds.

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

`init` takes the same options as `run`, `mix`, `town`, `absorb`, `fade` and
`card`, which
still create and do a run in one go. A run resumes by answering its calls from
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

## Layout

| File | What to change there |
| --- | --- |
| `scenarios/*.yaml` | The event and the characters |
| `src/rumor_mill/scenario.py` | Scenario loading |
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
