# Findings

## Run 001: missing pie, 20-character chain

Data: [`runs/001-missing-pie/`](runs/001-missing-pie/). Qwen3 4B (Q4_K_M),
seed 1588420454, mishear 0.05, temperature 0.9 for telling (0.7 for recall).
Replay:

```sh
cp -r docs/runs/001-missing-pie runs/
docker compose run --rm cli show runs/001-missing-pie -v
```

### What happened

| Hops | State of the rumor |
| --- | --- |
| 1-4 | Intact and mutating well: pie, mayor's dog, red paws. By hop 4 the dog is *named* Red Paws. |
| 5-6 | Pie fades. Felix adds a revenge plot; the retelling of it mentions burning the baker's oven. |
| 7 | Every original fact is gone. It is now about Hollis nodding at a clockwork table. |
| 8-19 | Drifts through vague mood ("quiet tensions", a town ghost) and never recovers. |

Word overlap with the original fell from about 22% (hops 1-3) to 4% (hop 7),
so the cheap metric did flag the collapse.

### Likely causes (hypotheses, not yet tested by A/B)

1. **The recall prompt asks for the wrong thing.** It puts the model in
   character and asks for a third-person sentence, so it narrates the
   *listener's reaction* ("Clara absorbed the cryptic message...") and not the
   news. The next speaker passes that on, and the subject of the rumor becomes
   the previous listener. This is the main suspect.
2. **Speakers parrot their memory.** At hops 3, 6 and 7 `told` largely repeats
   the previous memory word for word, narration included.
3. **Traits replace content** instead of colouring it (goats, longing, omens).
   Greta *describes* being confused rather than mixing up names in the news.
4. Mishearing at 5% does not appear to be a significant factor.

### Worth keeping

The early hops show the intended effect, and specific mutations (a dog called
Red Paws, a baker-hating handyman) are the kind of thing we want more of.

## Prompt version 2 (results pending)

Changes aimed at causes 1-3 above:

- `recall` asks for the news as believed, is no longer in character, gets no
  names of speaker or listener, and includes one unrelated example.
- `tell` asks for a fresh retelling about the events only.
- Traits are framed as a bias on the facts.

Scenario, mishear rate and temperatures are unchanged. `meta.json` now records
`prompt_version` (absent means 1).

Watch for: the example leaking into rumors (geese, vicar, library), memories
staying too faithful, and whether personalities still show.
