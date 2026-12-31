# Proposal: new strategies

Status: ideas from a review of the docs, code and recorded runs, 2026-12-28,
with a second review by another agent folded in. The rumor card (A) and one fact
per listener were built later. One fact per listener has since been removed, as
have some other things mentioned below (see "Removed" in `AGENTS.md`).

## What seems to hold the output back

1. **The listener's notebook competes with the news.** `interpret` passes every
   fact and earlier reading, and asks the model to use what it knows. In plain
   `fade` (runs 048, 051), at positions 1-2 about a third of a reading's content
   words came from what was heard, a third only from the listener's memory and a
   third were new (positions 7-8: 0.51, 0.16, 0.33). This is a rough word count,
   but it fits the late readings that string unrelated facts together.
2. **Nothing sharpens.** Rumor research describes three processes: leveling
   (detail drops), sharpening (a few details are kept and stressed) and
   assimilation (the story bends to the teller).
   [Allport and Postman](https://en.wikipedia.org/wiki/Rumor). We have leveling
   (the word cap) and plenty of assimilation, but little to pick out a detail
   and make it grow.
3. **Gossip is hedged.** 1087 of 2496 recorded `town` and `fade` readings
   contain "likely", "possibly", "might", "seems" or a similar word.
4. **The small model is a weak judge.** In runs 045 and 046 it never answered
   SAME. Prefer code for measuring, and test any model judgement on pairs with
   known answers.

## Incremental changes

Each is its own PR.

| Change | How | Judge it by | Risk |
| --- | --- | --- | --- |
| Scorecard | A command over saved runs: copy rate, hedge rate, share of words from heard / memory / neither, names present. No model. | Agrees with the hand sorting | Word counts are crude |
| One fact per listener | Code picks the fact closest to the news with the embedder in `interest.py`. Earlier readings are listed as "rumors you heard", not as knowledge. Ask for one thing to change. | Fewer memory-only words; hand reading | Fewer surprising links |
| Smarter mishearing (`run`) | Drop only content words; sometimes swap a name or object for another from the story instead of "..." | Drift and readability on two seeds | Swaps can read as nonsense |
| [DRY sampling](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) | `dry_multiplier` through `extra_body`, window covering the whole prompt, allowed length about 4 so names pass | Near-copy hops | Check that the chat endpoint honors it; may mangle repeated names |
| Strip hedges | Code deletes "likely", "possibly" and similar | Hedge rate | A few sentences will need repair |
| Forced format | `response_format` JSON schema for `--separate`, where 73 and 83 of 240 replies skipped the labels | No unsplit replies | Constraint may flatten the wording |
| Best of three | Sample three, code keeps the one that keeps the subject, adds something and copies least | Scorecard | Three times the calls |

## Prompt chains and agents

**A. Rumor card.** Carry slots, not prose: who, did what, to whom, where, why,
how bad. The model fills the card from what was heard (JSON schema). Code then
applies one operation: drop a slot (level), escalate one (sharpen) or replace
one with something from the listener's fact (assimilate). The model says the
card as gossip. Every change is logged, so drift is traceable, and the model no
longer has to invent the mutation and keep the story straight in one call. Risk:
stories may feel mechanical, and extraction may lose nuance.

**B. Several guesses, code picks.** Ask a listener for five explanations with a
probability for each, and have code take an unlikely one. This is
[Verbalized Sampling](https://arxiv.org/pdf/2510.01171), reported to raise
diversity on larger models, with more capable models gaining more. It may do
little at 4B, so probe it first with repeated readings, as `absorb` does.

**C. Decide, then speak.** Before telling, the character picks from a fixed
list: whom to tell, which slot to stress, or to keep quiet. Code shuffles the
options. This could replace the `--interest` judge. Risk: the model may favor
one choice whatever the character.

**D. Which would you repeat?** For two candidate rumors, a character picks the
one they would pass on; ask twice with the order swapped and ignore
disagreements. Test against known pairs before relying on it.

## Starting over

**1. A town that runs for days.** A simulation in code: a relationship graph,
places, meetings, and people who are unaware, spreading or bored of a rumor (the
[Daley-Kendall model](https://en.wikipedia.org/wiki/Rumor_spread_in_social_network)).
Rumors are cards with a strength for each holder; new mundane events arrive
daily. The model only voices lines and fills cards. Output is a town newspaper.
Large build; needs resumable runs.

**2. Rumor breeding.** A population of rumors. The model mutates one at a time,
code splices cards from two parents, and repetition votes (D) decide which
survive. Uses any amount of running time. It comes close to the scored mutation
that `AGENTS.md` steers away from, and may converge on one kind of story.

**3. Document completion with a base model.** No instructions: the prompt is an
unfinished page of village talk and the model continues it.
[Qwen3.5-4B-Base](https://huggingface.co/qwen/qwen3.5-4b-base) is published; a
trustworthy GGUF still needs finding. Instruction tuning tends to reduce
diversity, so this may drift more freely. Risk: rambling, and copying from the
page. This extends recommendation 5.

## Social structure and memory (from the second review)

Much of this is also in the fuller town version in `AGENTS.md`.

**Memory slots and forced merges** (that review's first choice). Each person
holds 3-4 items. Code scores them by recency, juiciness and stake, then drops or
fuses the weakest. Related versions are merged into one memory. Look for actors
and motives with no single parent, fewer near copies and change after hops
10-12. Juiciness still needs a definition. Asking harder for a merge may not be
enough: the `mix` prompt already asked for "one piece of news" and got both
events repeated. Merging rumor cards (A) in code would avoid relying on it.

**Relationship graph.** Edges such as friend, rival or same trade carry a trust
score that sets whether someone is told and how much is misheard. Look for
lineages that split and meet again, and an effect of trust on which facts last.
This is the graph that rewrite 1 needs.

**Consequences.** When enough people believe something, inject a notice, an
accusation or a counter-rumor. Logging the threshold crossings and adding one
reactive event is enough to start.

**Measurement.** Alongside the scorecard: after each hop, record actor, act,
motive, place and time, keeping new names as well as original ones (the gap that
deferred recommendation 3). Draw the family tree and list the hops that added
the most. Rumor cards would supply these fields directly.

**Cheap experiments.** Mundane seed events; noise that rises along the chain,
including swapped roles; more 3-7B models, base and instruct. It also suggests
stronger trait wording, but rewording traits was tried and not adopted (runs
019-021), so that needs a different angle.

Open questions: should eviction be scored by code or the model, how hard should
merges be forced, and should trust affect accuracy, willingness to tell or both?

## Background

- People tend to pass on negative content better than neutral
  ([Acerbi 2022](https://link.springer.com/article/10.1007/s12110-022-09423-1)),
  and ChatGPT-3 showed similar biases in transmission chains
  ([Acerbi and Stubbersfield](https://iris.unitn.it/retrieve/bc44ccd7-b2a9-4908-8320-a54c7613fc9f/acerbi-stubbersfield-2023-large-language-models-show-human-like-content-biases-in-transmission-chain-experiments.pdf)).
  A sharpening step that favors social, threatening detail would follow this.
- Allport and Postman's rule of thumb is that rumor strength grows with
  [importance times ambiguity](https://deepblue.lib.umich.edu/bitstream/handle/2027.42/85319/emirose.pdf),
  which `--interest` already follows.

## Suggested next efforts

1. **One fact per listener**, with the scorecard first. Small, and aimed at the
   clearest problem.
2. **A rumor card probe (A)**: one short chain, compared with `fade` on the same
   two seeds. If it works it is the base for both larger rewrites.

The second review would start with memory slots and merges instead. That is the
larger change; the card probe is a cheap way to find out whether merging in code
works before building slots around it.
