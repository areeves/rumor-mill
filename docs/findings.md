# Findings

Some commands and options used below have since been removed: `mix`, `absorb`,
`stakes`, `town`'s `--chain`, `--tell`, `--firsthand`, `--interest` and
`--no-background`, and `fade`'s `--separate`, `--reasons-only` and `--one-fact`.
Commit `ec47e97` is the last one that has them.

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

## Prompt version 2

Changes aimed at causes 1-3 above:

- `recall` asks for the news as believed, is no longer in character, gets no
  names of speaker or listener, and includes one unrelated example.
- `tell` asks for a fresh retelling about the events only.
- Traits are framed as a bias on the facts.

Scenario, mishear rate and temperatures are unchanged. `meta.json` now records
`prompt_version` (absent means 1).

## Run 002: prompt version 2, same setup

Data: [`runs/002-missing-pie-v2/`](runs/002-missing-pie-v2/). Seed 1588420454.
One run, so treat the conclusions as provisional.

**Fixed:** every memory is about events. No slide into narrating the listener,
and the prompt's example (geese, vicar) did not leak.

**Fact survival** (last hop of the first unbroken stretch that mentions it):

| Fact | Lasted to hop |
| --- | --- |
| Marta, the mayor | 0 |
| Tuesday, the pie | 1 |
| red paws | 3 |
| a dog | 15 |

**Good mutations, several matching a character's bias:**

- Hop 2: "pie" is misheard, and the gap becomes a cherry *tree* and squirrels.
- Hop 5: Edna (grudge against the baker) brings the baker back as the dog's owner.
- Hop 6: Greta turns up a fox that looks like a dog. It takes over the story.
- Hop 9: goats appear with Jasper the goat farmer, and become wolves at hop 10.
- Hop 12: Mabel makes the fox ghostly.

**Problems:**

- Names and places vanish almost at once, so town gossip turns into a generic
  forest fable.
- Long stretches (for example hops 10-14) are nearly verbatim copies.
- Overlap sits around 7-11% from hop 3 on, so it no longer tells versions apart.

**Revised view on mishearing:** it matters here. With the recall prompt guessing
at gaps, a single lost word ("pie") redirected the whole story.

## Run 003: prompt version 2, random seed

Data: [`runs/003-missing-pie-v2-new-seed/`](runs/003-missing-pie-v2-new-seed/).
Seed 1460633820.

- **Better start:** Marta, the mayor and Tuesday last to hop 3 (run 002 lost the
  names at hop 1).
- **Pie to cherry again:** "pie" is misheard around hop 3 and not recovered.
- **The prompt example leaked.** Geese appear at hop 5, in Felix's memory, with
  nothing about them in what he was told. The `recall` example is "a whole flock
  of the vicar's geese", and Felix exaggerates numbers. They last to hop 8.
- **Best mutation:** Ines (romance) gives the thieving geese a romance with the
  dog, and Jasper turns the geese into goats.
- **Dead end:** from hop 11 the actors become "a group of animals", then an
  unnamed ancient force. With nobody doing anything, it never recovers.
- **Output bug:** the last memory starts with "News:", copied from the prompt.

Across runs 002 and 003, both end in mystical scenery with the town gone.

## Prompt version 3

- Removed the `recall` example and the trailing "News:" cue; a leading "News:"
  is also stripped from output.
- Both prompts require who did what, and allow people and places to be swapped
  but not dropped.

Scenario, mishear rate and temperatures are unchanged.

## Run 004: prompt version 3

Data: [`runs/004-missing-pie-v3/`](runs/004-missing-pie-v3/). Seed 1588420454.
One run.

**Much better:** the dog and pie last all 19 hops and the mayor 18 (Marta 11).
People do things at every hop, and no banned phrase or "News:" appears. The
story grows a scheming mayor's wife (hop 10), a cursing tree ghost (hop 13) and
ends with a suspect stealing a cherry from another.

**Problems:**

- **Listener names enter the rumor.** Speakers often open with "Bert, ..." and
  `recall` treats Bert as part of the story. Bert, Mabel and Tilda become actors
  this way. Funny, but an accident of formatting.
- **Heavy copying.** Several hops repeat the memory almost word for word (for
  example 4-7 and 14-15). A sentence duplicated at hop 3 survives to hop 7.
- **Listener bias becomes a character:** "the clockmaker suspects", "the farmer
  suspects". This one is arguably a feature.
- A literal "..." from mishearing reached a memory at hop 9.

## Run 005: prompt version 3, random seed

Data: [`runs/005-missing-pie-v3-new-seed/`](runs/005-missing-pie-v3-new-seed/).
Seed 664063523.

- The dog and the cherry last all 19 hops; pie to hop 14, the mayor only to 5.
- **Exaggeration works:** Felix turns it into three pies eaten in a row, and the
  number survives to the end. Mabel's paw print turns ghostly.
- **Listener names dominate.** 12 of 19 retellings open with the listener's name.
  Marta becomes Bert at hop 1, and at hop 6 "Greta, the mayor's dog stole..."
  loses "dog" to mishearing, so Greta becomes the thief.
- **Copying again:** hops 16-19 are nearly identical.

This strengthens recommendations 1 and 2 across a second seed. Stripping names
will also remove a source of new actors, so watch whether rumors get duller.

## Listener name removed from what is heard

A leading "Name," is stripped before mishearing. Prompts stay at version 3 and
the settings match runs 004 and 005, using the same two seeds. The output still
differs from the first hop, so these are not exact A/B pairs.

| Run | Seed | `told` opens "Name," | Memory names its listener | Near-copy hops |
| --- | --- | --- | --- | --- |
| 004 (before) | 1588420454 | 6 of 19 | 3 | 8 |
| 005 (before) | 664063523 | 12 of 19 | 6 | 6 |
| 006 (after) | 1588420454 | 5 of 19 | 0 | 4 |
| 007 (after) | 664063523 | 9 of 19 | 0 | 2 |

"Near-copy" means the word sequence is at least 90% like the previous memory
(Python `difflib`). Speakers still address the listener; `told` keeps it.

## Run 006: name removed, seed 1588420454

Data: [`runs/006-missing-pie-strip-name/`](runs/006-missing-pie-strip-name/).

- **Best mutation:** at hop 4 "dog" is misheard, so the mayor becomes the thief
  and keeps the dog's jaws and tail. The baker gets a snout.
- "Marta" is misheard at hop 3 and replaced by a librarian, who lasts to the end.
- A clockmaker's drawer and ledger arrive (hops 7-10), then the ghost of the
  town's first mayor (hop 12). The thief ends up as the clockmaker's shadow.
- The mayor, pie and red paws last all 19 hops.
- **Still copying:** hops 15-19 tell essentially the same story.

## Run 007: name removed, seed 664063523

Data:
[`runs/007-missing-pie-strip-name-new-seed/`](runs/007-missing-pie-strip-name-new-seed/).

- A new resident appears at hop 4 as a suspect and dominates from then on.
- **Best mutation:** "cherry" is misheard at hop 10 and guessed as "the clock",
  so the story turns into a stolen clock and a silent clock tower.
- The dog lasts all 19 hops; the mayor is gone at hop 1 and the pie after hop 1.
- **Still copying:** sentences are duplicated (hops 6-7) and hops 8-14 change
  only a few details at a time.

**Verdict:** no listener entered a rumor in either run, and new actors still
appeared (librarian, new resident, clockmaker), so the worry about duller rumors
did not show up in these two runs. Memories still average about 51 words, and
recommendation 2 (compression) is next.

## Prompt version 4: memories capped at 30 words

`recall` asks for at most 30 words and code enforces it. The event itself is not
cut. Mishear rate and temperatures match runs 006 and 007.

| Run | Seed | Mean memory words | Memories cut | Near-copy hops |
| --- | --- | --- | --- | --- |
| 006 (no cap) | 1588420454 | 51 | - | 4 |
| 007 (no cap) | 664063523 | 51 | - | 2 |
| 008 (cap) | 1588420454 | 23 | 6 of 19 | 5 |
| 009 (cap) | 66406352 | 25 | 2 of 19 | 2 |

Run 009's seed is one digit short of 664063523, so it is a new seed and not a
repeat of the setup in runs 005 and 007.

- **The model mostly obeys the limit.** Code cut 8 of 38 memories, each time at
  the end of a sentence.
- **Copying did not clearly fall.** Run 008 tells nearly the same story from hop
  8 to hop 19.
- **The cut removes new material.** Additions tend to arrive in a second
  sentence, which is what gets dropped: a shadow in the attic (hop 13), the
  sheriff (15) and the librarian (16) in run 008, and the baker as a sailor
  (hop 18) in run 009. None of these entered the rumor.

## Run 008: cap 30, seed 1588420454

Data: [`runs/008-missing-pie-cap-30/`](runs/008-missing-pie-cap-30/).

- **Best mutation:** at hop 11 "dog" is misheard and the mayor becomes the thief.
- The mayor and pie last all 19 hops; the cherry to hop 5.
- The story settles early into "the town blames the mayor" and stays there. It
  has fewer new actors than run 006.

## Run 009: cap 30, seed 66406352

Data:
[`runs/009-missing-pie-cap-30-new-seed/`](runs/009-missing-pie-cap-30-new-seed/).

- **Best mutations:** at hop 5 the speaker makes it the baker's dog; at hop 7
  "dog" is misheard, so the baker steals the pie. At hop 14 it is hidden in an
  old well.
- The cherry, pie and dog last all 19 hops; the mayor is gone at hop 1.
- More movement than run 008, though hops 15-19 barely change.

**Verdict:** the cap halves memory length and keeps rumors readable, but in
these two runs it did not reduce copying, and it discarded some of the drift we
want.

## Prompt version 5: summarize long memories

Version 5 was tried in [PR #11](https://github.com/areeves/rumor-mill/pull/11)
and not merged. Version 4 drops whatever comes after the limit; version 5 had the model
summarize a memory over 30 words, and drops leading sentences or words if the
summary is still too long. The `tell` and `recall` prompts are unchanged.

These ran on GitHub's runners (a trial workflow, [PR #9](https://github.com/areeves/rumor-mill/pull/9), not merged). Outputs there differ
from the owner's machine from hop 2, so version 4 was run again as a baseline.

| Run | Prompt | Seed | Over limit | Near-copy hops |
| --- | --- | --- | --- | --- |
| 010 | 4 (cut end) | 1588420454 | 2 of 19 | 1 |
| 011 | 4 (cut end) | 664063523 | 1 of 19 | 4 |
| 012 | 5 (summarize) | 1588420454 | 3 of 19 | 0 |
| 013 | 5 (summarize) | 664063523 | 1 of 19 | 3 |

- **Shortening is rare here.** Only 7 of 76 memories were over the limit, so the
  method can only make a small difference.
- **Summaries can still be too long.** Two of four were 33 words and were
  trimmed, which removed "The mayor's dog" (run 012, hop 8) and "Marta led the"
  (hop 13). Dropping leading words loses who did it.
- **Stories:** 012 goes from a mill treasure to goats, a chest of gold and a
  longshoreman named Jarek. 013 ends with goats outwitting Marta.
- Run 012 matches 010 up to hop 7, then differs from the first summary. Run 013
  differs from 011 at hop 9, before any summary, so runs are not fully repeatable
  even on the runner.

**Verdict:** not merged. Copying was slightly lower with each seed, but too
little was shortened to credit the summaries.

Runs: [010](runs/010-runner-cap-30/), [011](runs/011-runner-cap-30-seed-2/),
[012](runs/012-summarize/), [013](runs/013-summarize-seed-2/).

## Higher mishear rate (0.15)

Prompt version 4, cap 30, on the owner's machine. Only the mishear rate differs
within each seed.

| Seed | Near-copy hops at 0.05 | Near-copy hops at 0.15 |
| --- | --- | --- |
| 1588420454 | 5 (run 008) | 0 (run 014) |
| 664063523 | 6 (run 017) | 0 (run 015) |
| 1460633820 | 2 (run 018) | 2 (run 016) |

- **Much less copying** on two seeds, no change on the third.
- **Stories stayed readable:** no "..." reached a memory.
- **Better drift:** 014 ends with the baker's sister, a fisherman's boots and a
  missing squirrel; 015 has a raccoon, a goat and midnight chimes; 016 turns into
  a fight between the baker and a fisherman over who owns the dog.
- **Cost:** original facts can go quickly, and 014 and 015 end with no pie.

**Verdict:** the best single change for copying so far, on three seeds.

Runs: [014](runs/014-mishear-15/), [015](runs/015-mishear-15-seed-2/),
[016](runs/016-mishear-15-seed-3/), [017](runs/017-mishear-05-seed-2/),
[018](runs/018-mishear-05-seed-3/).

## Traits as biases on facts

Tried in [PR #14](https://github.com/areeves/rumor-mill/pull/14); the new traits
were not adopted. Prompt version 4, cap 30, mishear 0.15, on the owner's machine.
Only the traits in the scenario differ within each seed. The reworded traits are
recorded in each new run's `meta.json`. Output differs from early on, so these
are not exact A/B pairs.

| Seed | Old traits | New traits | Near-copy hops, old / new |
| --- | --- | --- | --- |
| 1588420454 | run 014 | run 019 | 0 / 2 |
| 664063523 | run 015 | run 020 | 0 / 0 |
| 1460633820 | run 016 | run 021 | 2 / 0 |

- **Copying is unchanged:** 2 near-copy hops in total before and after.
- **Some biases work reliably.** Clara's drama, Ines's love affair and Mabel's
  omen show up in what was said in all three runs. Jasper's goat appears in two,
  and in run 020 it carries the rest of the story.
- **Others rarely do.** Felix never adds a number. Silas goes to sea only in
  run 019, and Edna blames the baker only in run 021.
- **New people get names:** Mrs. Hale (run 021) and Mr. Grimes (run 020). Runs
  014-016 have no new named person.
- **Trait wording leaks into the story:** "another townsperson" became "a
  townsperson" who confirms things (run 020), Percy's "new suspect" was said
  word for word (run 021), and Ned's "bigger" turned into everything seeming
  "twice as big" (run 021).
- **Cost:** the pie still goes early (a loaf in run 020, a cherry window in run
  021), and run 019 is muddled from about hop 8.

**Verdict:** not adopted. There were more new motives and characters, but no
change in copying, and the stronger biases push mutation harder than the next
experiment (mixing two stories) calls for.

**Found along the way:** `compress` treats the period in "Mr." as the end of a
sentence, so at hop 18 of run 020 a memory ends "Baker's neighbor, Mr."

Runs: [019](runs/019-traits/), [020](runs/020-traits-seed-2/),
[021](runs/021-traits-seed-3/).

**Next:** see the recommendations in [AGENTS.md](../AGENTS.md).

## Mixing two events

`rumor-mill mix` gives each listener two unrelated events and asks for one
memory, with no retelling, mishearing or character bias. Mix prompt version 1,
temperature 0.7, 10 listeners per seed, on the owner's machine. The order of the
events alternates.

- **No muddling:** all 20 replies, before the cut, report both events separately,
  close to their original wording. None moves a person, object or place from one
  to the other, or adds anything.
- **The cut drops a story:** 9 of the 10 listeners given the mayor first replied
  in 31 words, one over the limit, and the cut removed Marta. The 10 given Marta
  first kept both.

**Verdict:** shown both stories at once, the model does not confuse them, even
though the prompt allows swapping and guessing. Any muddling has to come from
code.

Runs: [022](runs/022-mix/) (seed 1588420454),
[023](runs/023-mix-seed-2/) (seed 664063523). These hold `samples.jsonl`, one
line per listener, and `show` cannot replay them.

## Reading news against what people know

`rumor-mill town`, town prompt version 1, temperature 0.7, on the owner's
machine. Twenty people with four facts each read two rumors. See
`scenarios/town.yaml`.

| Runs | Model | Setting | Seeds |
| --- | --- | --- | --- |
| 024, 027, 030 | Qwen3 4B | everyone hears the original | 1588420454, 664063523, 1460633820 |
| 025, 028, 031 | Qwen3 4B | the same, no facts | as above |
| 026, 029, 032 | Qwen3 4B | passed down a chain | as above |
| 033 | Qwen3.5 4B | original, no facts | 1588420454 |
| 034 | Qwen3.5 4B | chain, **stopped after 21 readings** | 1588420454 |
| 035, 037, 039 | Qwen3.5 4B | everyone hears the original | 1588420454, 664063523, 1460633820 |
| 036 | Qwen3.5 4B | passed down a chain | 1588420454 |
| 038 | Qwen3.5 4B | original, no facts, **stopped after 38 readings** | 664063523 |

Repeats of runs 035 and 037 with the same seeds gave byte-identical readings, and
are not kept.

- **Knowledge changes the meaning (Qwen3):** with facts, all 20 readings of each
  rumor differ in all three seeds, and they draw on the reader's own facts. The
  basket holds roses, hides a diet, or points to a smuggling tunnel. Without
  facts, readings cluster around "a possible event or delivery" (14-20 distinct
  texts, many differing only slightly).
- **The second rumor is coloured:** Agnes concludes Marta stayed shut because of
  her cat allergy and the kittens, which no single fact or rumor says. Many
  readings of the second rumor bring in the mayor or the basket, though this
  also happens without facts.
- **Mostly connecting, not reinterpreting:** nearly every reading is hedged
  ("possibly", "likely"), despite "State it as fact". Many are the rumor with
  one fact attached.
- **Chains settle early (Qwen3):** 8-9 near copies of 20 on the first rumor and
  12-13 on the second. The first reader, Agnes in every run, sets the frame.
  Later readers sometimes add a fact to a growing list and rarely drop one.
- **Qwen3.5 reinterprets more:** its readings give motives and culprits (stolen
  goats, hidden letters, a prophecy) where Qwen3 says "possibly related to". Its
  second readings usually build on the first.
- **Qwen3.5 chains keep moving:** 1 near copy on the first rumor and none on the
  second in run 036, against 8-9 and 12-13 for Qwen3 (one seed only).
- **Qwen3.5 garbles more:** who did what gets confused, some facts stay in the
  first person, and the chain ends contradicting itself. It is still hedged
  ("likely") in nearly every reading.

**Verdict:** the premise works when many people read the same news, and Qwen3.5
4B does more with it than Qwen3 4B. That judgement comes from reading the runs.

Runs: `docs/runs/024-town/` to `docs/runs/039-town/`.

## Telling two people

`rumor-mill town --tell 2`: each person passes their last reading to the next
two, so most people hear two versions, one at a time. Town prompt version 1,
Qwen3.5 4B, temperature 0.7, seed 1588420454, on the owner's machine. Compared
with the chain in run 036, which has the same model and seed. One run each.

Readings mentioning a detail:

| Detail | Chain (036), of 20 per rumor | Tell 2 (040), of 38 per rumor |
| --- | --- | --- |
| Milk, rumor 1 / 2 | 13 / 9 | 33 / 34 |
| Lard, rumor 1 / 2 | 11 / 11 | 27 / 26 |
| Diet, rumor 1 / 2 | 3 / 3 | 27 / 29 |

- **Versions meet but rarely clash.** The two things a person hears are usually
  much alike, and the second reading is a near copy of the first only once in
  36 pairs. Open disagreement is mostly Rosa's (readings 33 and 34), whose facts
  defend Marta.
- **The story holds instead of moving on.** Milk, the diet and the lard debt
  last through both rumors. The chain drops them for stolen money, smuggling
  and a death from flu. A likely reason is that each detail now has two routes
  forward, but one run cannot show that.
- **Best mutations:** "the mayor, Marta's cousin" fuses into "Mayor Marta"
  (reading 15) and stays, and by reading 35 Mayor Marta is Rosa.
- **The second rumor is swamped:** Marta's closed shop is gone after reading 42,
  its fourth, and the rest retell the first rumor.
- **Still garbled:** some readings keep the first person ("my cafe", reading 31).

On this seed alone, tell 2 drifted less than the chain. A second seed did not
repeat that (below).

Run: [040](runs/040-town-tell-2/).

### Second seed

Seed 664063523, `--tell 2` (run 041) against `--chain` (run 042), otherwise as
above.

To compare runs of different lengths without picking words, take each person's
last reading and measure its word overlap (Jaccard, common words removed) with
the reading of the person five places earlier. Lower means the story has moved
further. Values are for rumor 1 / 2.

| Seed | Chain | Tell 2 |
| --- | --- | --- |
| 1588420454 | 0.13 / 0.09 (run 036) | 0.28 / 0.23 (run 040) |
| 664063523 | 0.08 / 0.10 (run 042) | 0.10 / 0.09 (run 041) |

- **Less drift did not repeat.** On this seed the two move about equally fast.
- **Run 041 has the best arc so far:** milk for kittens, an affair, a scandal of
  stale bread and sausages, omens, and by the end the mayor is killing people
  with the flu.
- **Run 042 ends tamely:** Marta has the flu and must stop selling rum.
- **The first story takes over in all four runs** (036, 040-042), chain or not:
  by the end Marta's closed shop is gone.

**Verdict:** tell 2 costs about twice the calls, and two seeds do not show that
it drifts more or less than a chain. Keep it as an option; nothing yet argues
for `--tell 3`.

Runs: [041](runs/041-town-tell-2-seed-2/), [042](runs/042-town-chain-seed-2/).

## Hearing the second rumor firsthand

`town --tell 2 --firsthand 4`: Agnes, Felix, Kitty and Percy hear the second
rumor as it really is. Seed 1588420454, Qwen3.5 4B, on the owner's machine
(run 043), compared with run 040. All 38 readings of the first rumor are
identical in the two runs, so the difference in the second comes from the option.

- **A small gain:** 7 of 35 readings of the second rumor mention the shop or its
  opening or closing, against 4 of 38 in run 040.
- **It mostly stays with the witness.** Those added are Kitty's and Percy's own
  readings (56, 65) and Rosa's denial (68). The people Kitty and Percy tell do
  not repeat that the shop closed or opened.
- **Witnesses bend it to what they know:** Kitty has Marta close early, and
  Percy has her *open* early.
- **One trace does travel:** Felix reads it as Marta lacking money for
  ingredients (47), and Greta passes on that she cannot buy supplies (49).

On this seed alone, that was not enough to keep the second rumor alive.

Run: [043](runs/043-town-firsthand/).

### Second seed

Seed 664063523 (run 044), compared with run 041. The first rumor's readings are
again identical.

- **The rumor lasts to the end:** in run 041 the shop is last mentioned in
  reading 54. Here it is still there in reading 73. The count is 14 of 35
  readings, against 14 of 38.
- **A late witness does it.** Percy hears the news (65), and it travels on
  through Quinn, Rosa, Silas and Tilda.
- **It joins the first story** rather than standing on its own: the closed shop
  becomes proof of the mayor's flu murders, and by reading 72 the shop is his.

**Verdict:** `--firsthand 4` can carry the second rumor to the end, but did so
on one seed of two. Either way the first story absorbs it.

Run: [044](runs/044-town-firsthand-seed-2/).

## Interest decides who talks

`town --interest`: how many people someone tells depends on their stake in the
news and on how much the versions they heard disagree. Seed 1588420454,
Qwen3.5 4B, on the owner's machine (run 045).

| Run | Options | Rumor 1 readings | Rumor 2 readings | People reached by rumor 2 |
|---|---|---|---|---|
| 036 | chain | 20 | 20 | 20 |
| 040 | tell 2 | 38 | 38 | 20 |
| 045 | interest | 36 | 4 | 4 |

- **The first rumor reaches everyone.** Ten people told three, seven told one
  and three told nobody (Ned, Opal and Silas).
- **The second dies at the fourth person.** Dmitri heard one version and ranked
  second from bottom for stake: 0.05 × 0.5 = 0.025, under the 0.05 floor.
- **The judge is not reliable.** It answered CONFLICTS 26 times, ADDS twice and
  SAME never (repeat hearers counted by person: 11 CONFLICTS, 1 ADDS). Clara's
  two versions both have the mayor buying milk and perhaps secretly collecting
  cats, and it said they conflict. So the disagreement term was 1.0 for almost
  anyone who heard two versions, and mostly measured how many they heard.
- **Stake can bottom out.** Ranks compare a drifted version with everyone's
  stake in the original rumor, so a version can rank below all of them (0.0),
  which silences its hearer whatever they heard.
- **The second rumor merges at once.** The first person to hear it blames the
  closed shop on the mayor and the kittens.

One seed, so the reach of each rumor may differ on another. The judge's lean
towards CONFLICTS is the part to fix before reading much into this option:
a short fixed list of pairs with known answers would measure it.

Run: [045](runs/045-town-interest/).

### With no quiet floor

Run 045 again with `--quiet-below 0` (run 046), so nobody stays silent. The
first 30 readings are identical.

- **Both rumors reach all 20 people:** 39 readings of the first, 20 of the second.
- **The second travels as a single chain.** Everyone told exactly one person.
  With one version heard, the score is half the stake rank, so telling three
  needs a rank of 0.7 or more, and the highest was 0.65. A chain gives nobody a
  second version, so it tends to stay a chain.
- **The closed shop is never mentioned.** The first reading already turns the
  second rumor into the cats story, so its reach is the first story travelling
  again, not the news.
- **The judge is no better:** 30 CONFLICTS, 4 ADDS, no SAME.

Run: [046](runs/046-town-interest-no-floor/).

## Does the first rumor swallow the second?

`absorb`: Agnes reads the closed-shop rumor 20 times under each of four
conditions. Seed 1588420454, Qwen3.5 4B, on the owner's machine (run 047).

The command's word match misleads here: it misses "stayed home" and "stopped
baking", and counts "so she could open her shop". The readings were therefore
also sorted by hand. **Kept** means she did not open or work that day,
**changed** means she closed early, and **lost** covers the rest, including
reversals.

| What Agnes holds | Kept | Changed | Lost (sample numbers) | Mayor comes in | Word match |
|---|---|---|---|---|---|
| Facts and earlier reading | 14 | 1 | 5 (6, 9, 10, 11, 15) | 11 | 17 |
| Facts only | 15 | 3 | 2 (1, 2) | 0 | 15 |
| Earlier reading only | 13 | 1 | 6 (7, 8, 10, 12, 15, 20) | 18 | 8 |
| Nothing | 20 | 0 | 0 | 0 | 17 |

- **The news mostly survives the first hearing.** Run 046, where the first
  reading dropped it, was one of the less common outcomes.
- **Knowing anything costs some of it.** With nothing, all 20 keep it. With
  facts, the earlier reading or both, 13 to 15 do; 20 samples cannot separate
  those three.
- **What changes is the reason.** With facts or the earlier reading, the closure
  usually comes with a cause taken from them, mostly the cats. The mayor arrives
  through the earlier reading: he is in none of the "facts only" readings.
- **Not measured:** how much is lost at each later retelling, where Agnes's
  reading is what gets heard. The news now sits beside an invented cause, and
  may be what gets dropped.

Run: [047](runs/047-absorb/).

## Where in a chain the news is lost

`fade`: ten chains of eight people, after the first rumor and with the closed
shop alone. Seed 1588420454, Qwen3.5 4B, on the owner's machine (run 048).

Sorted by hand: a reading **keeps** the news if it says her shop is shut or she
is away from it, or that she cannot bake. Talk of her oven alone does not count.
The labels are in `sorted-by-hand.tsv`.

Chains still carrying it, of 10:

| Position | Listener | After first rumor | Second rumor alone |
|---|---|---|---|
| 1 | Agnes | 6 | 9 |
| 2 | Bert | 5 | 8 |
| 3 | Clara | 3 | 6 |
| 4 | Dmitri | 3 | 6 |
| 5 | Edna | 5 | 6 |
| 6 | Felix | 3 | 5 |
| 7 | Greta | 4 | 2 |
| 8 | Hollis | 3 | 1 |

- **It fades with or without the first rumor.** After eight people few chains
  still carry it in either condition.
- **The first rumor seems to cost it early**, at the first hearing, but not by
  the end. Ten chains cannot settle either: readings within a chain depend on
  each other, and the gap at the end is two chains.
- **The day goes first.** "Tuesday" is in 3 of 80 readings after the first rumor
  and 1 of 80 alone, none past the second person.
- **It can come back.** After the first rumor, chains 5 and 6 regain a shut shop
  at Edna, who knows that Marta closes it whenever she likes. That is partly her
  knowledge rather than the news surviving.
- **The word match overcounts** late in a chain: at position 8 it says 4 and 5
  where the readings say 3 and 1.

Run: [048](runs/048-fade/).

## Keeping the news apart from the reason

`fade --separate`: each listener gives the news and what they think is behind it
as two parts, and passes both on. Two seeds (runs 049 and 050), against plain
`fade` on the same seeds (runs 048 and 051). Qwen3.5 4B, on the owner's machine.

Sorted by hand as for run 048, on the news part: **shut** means her shop is shut
or she is away from it, including "closed early". **Not early** leaves those
out, since "closed early" is no longer the news. Each run's labels are in its
`sorted-by-hand.tsv`.

Chains of 10 still shut at the eighth person, and readings of 80 over all
positions:

| Condition | Seed | Plain, 8th | Separate, 8th | Plain shut | Separate shut | Plain not early | Separate not early |
|---|---|---|---|---|---|---|---|
| After first rumor | 1588420454 | 3 | 7 | 32 | 68 | 32 | 30 |
| After first rumor | 664063523 | 1 | 8 | 29 | 71 | 26 | 47 |
| Second rumor alone | 1588420454 | 1 | 10 | 43 | 80 | 43 | 71 |
| Second rumor alone | 664063523 | 2 | 10 | 36 | 80 | 36 | 50 |

- **The closure lasts.** On both seeds and in both conditions it is in nearly
  every chain at the end, against a few in plain runs.
- **The exact claim lasts less well.** Much of the gain is "closed early". After
  the first rumor on seed 1588420454, "not early" is no better than plain.
- **Rumors drift much less.** Across both rumors the news part repeats the
  teller's word for word in 21 to 33 of 70 hand-overs. In plain runs 051 it is
  0 or 1. For a project after amusing drift, that is a real cost.
- **A third of replies skipped the labels** (73 and 83 of 240): two sentences
  with no "NEWS:" or "WHY:". Those were passed on unlabelled and cut to 20
  words, so the option was only partly applied.
- **What helped is not isolated.** The prompt separates the parts and also says
  to add nothing to the news. Either could be doing the work.

Runs: [049](runs/049-fade-separate/), [050](runs/050-fade-separate-seed-2/),
[051](runs/051-fade-seed-2/).

## Passing on only the reason

`fade --reasons-only`: each listener says what they think is behind the news,
and only that is passed on. Seeds as before (runs 052 and 053), against plain
`fade` (runs 048 and 051). Qwen3.5 4B, on the owner's machine.

Sorted by hand as for run 048. Chains of 10 still shut at the eighth person, and
readings of 80 over all positions:

| Condition | Seed | Plain, 8th | Reasons, 8th | Plain shut | Reasons shut |
|---|---|---|---|---|---|
| After first rumor | 1588420454 | 3 | 0 | 32 | 17 |
| After first rumor | 664063523 | 1 | 0 | 29 | 18 |
| Second rumor alone | 1588420454 | 1 | 0 | 43 | 22 |
| Second rumor alone | 664063523 | 2 | 0 | 36 | 23 |

- **The news goes faster.** No chain in any condition still has the closure at
  the eighth person.
- **The stories turn to plots.** Share of readings, both rumors, with a word such
  as stole, lied, bribe, conspired, secret or hid:

  | Runs | First two people | Last two people |
  |---|---|---|
  | Plain (048, 051) | 0.27, 0.37 | 0.40, 0.55 |
  | Reasons only (052, 053) | 0.55, 0.60 | 0.82, 0.62 |

  This is a word list, so it is rough, and "hid" is partly the kittens.
- **Each telling moves about as far as before.** A reading shares 0.32 to 0.35 of
  its content words with what the teller said, the same range as plain. The
  difference is in the direction of the drift, not its size.
- **Late readings get muddled.** Names swap roles and clauses stop following from
  each other, for example a second "Mayor Silas" in run 052.

Runs: [052](runs/052-fade-reasons/), [053](runs/053-fade-reasons-seed-2/).

## One fact per listener

`fade --one-fact`: each listener is given only the fact closest to what they
just heard, and their earlier reading is listed as a rumor. Seeds as before
(runs 054 and 055), against plain `fade` (runs 048 and 051). Qwen3.5 4B, on the
owner's machine.

**Both runs stopped early**, with 109 and 104 of 240 readings. Everything below
uses chains 1-4, which are complete in all four runs.

Sorted by hand as for run 048, by one reader who knew which runs were which.
Readings with the shop still shut, of 32, and chains still shut at the eighth
person, of 4:

| Condition | Seed | Plain shut | One fact shut | Plain 8th | One fact 8th |
|---|---|---|---|---|---|
| Second rumor alone | 1588420454 | 16 | 27 | 0 | 3 |
| Second rumor alone | 664063523 | 17 | 32 | 0 | 4 |
| After first rumor | 1588420454 | 11 | 20 | 1 | 2 |
| After first rumor | 664063523 | 15 | 2 | 1 | 0 |

- **Alone, the closure lasts much better** on both seeds. This condition differs
  from plain only in the number of facts. 8 of the 27 on the first seed say
  "closed early" or "stop baking", so 19 keep the exact news.
- **After the first rumor the seeds disagree.** On the second, three of the four
  chains lose the closure at the first hearing.
- **Readings stick closer to what was heard.** Share of content words, both
  conditions and rumors:

  | | First two, from heard | First two, new | Last two, from heard | Last two, new |
  |---|---|---|---|---|
  | Plain (048, 051) | 0.33, 0.36 | 0.34, 0.32 | 0.50, 0.57 | 0.35, 0.29 |
  | One fact (054, 055) | 0.41, 0.42 | 0.39, 0.37 | 0.66, 0.68 | 0.26, 0.23 |

  Late readings bring in fewer new words, so there is less drift by then.
- **The chosen fact is nearly fixed** by the news. Agnes gets the cat allergy for
  the second rumor every time, and it becomes the reason in most chains.
- **A fact can add the wrong person.** Agnes's pick for the first rumor is
  "Dmitri walks past the library", and some chains then make Dmitri the mayor.

**Verdict:** it does what it was meant to for a rumor on its own, at the price
of drift, much as `--separate` did. It stays an option. Four chains per
condition is a small sample.

Runs: [054](runs/054-fade-one-fact/), [055](runs/055-fade-one-fact-seed-2/).

## The rumor as a card

`card`: the second rumor passed down ten chains of eight. The model sorts what
it heard into slots, the code changes one slot, and the model tells the card
again. Seeds 1588420454 and 664063523 (runs 056 and 057), Qwen3.5 4B, on the
owner's machine. 160 calls and about 27 minutes each, with no retries or errors.

A reading keeps the news if it says her shop is shut or not opened. Read by
pattern, then by eye for the readings it did not match and for every chain's
last one. Who knew which run was which was not hidden.

| | Seed 1588420454 | Seed 664063523 |
|---|---|---|
| Readings with the shop shut, of 80 | 80 | 74 |
| Chains shut at the eighth person, of 10 | 10 | 9 |
| Changes: assimilate / level / sharpen | 33 / 17 / 30 | 33 / 15 / 32 |

For comparison, one of ten chains of plain `fade` with the rumor alone still
had it at the eighth person (run 048).

- **The closure lasts and the endings are readable.** All twenty last retellings
  are plain sentences about a person doing something. The probe never drops who
  or did what, so much of the lasting is built in.
- **Little piles up.** Assimilate replaces the reason, so a chain ends as the
  closure plus the latest listener's fact, or the closure alone. Plain `fade`
  drifts further and garbles more.
- **The one chain that lost it** (run 057, chain 10) took a listener's fact
  about the mayor's sausages as the reason; the next card made that the event.
- **Sharpen does nothing that lasts.** The next person fills the card afresh and
  rates it 1 in 145 of 160 cards, so the raised number is lost at once. The
  tone rarely shows in the words: 19 of 62 sharpened readings repeat what was
  heard exactly.
- **Level works.** A blanked reason nearly always stays out of the retelling.
- **Who and did what are mostly filled faithfully.** Where `who` changes, it
  usually follows a garble or an assimilated fact already in what was heard.
- **First-person facts leak.** "She owes me money for lard" is passed on as it
  is, in about 10 of 160 readings, and `me` then has no owner.

**Verdict:** the card gives control: the news survives and each change can be
traced. So far the stories are tamer than plain `fade`, with one idea at a time.

Runs: [056](runs/056-card/), [057](runs/057-card-seed-2/).

## The code keeps how bad

`card` version 2: the model no longer rates `how_bad`. The code starts each
chain at 1, carries it from card to card, and only sharpen raises it. The tone
given to the teller also asks for it to show in the words. Same seeds as runs
056 and 057 (runs 058 and 059). No retries or errors.

Kept news is judged as before (shut, not opened, or away from the shop), by
reading the readings.

| | Version 1 (056, 057) | Version 2 (058, 059) |
|---|---|---|
| Readings with the shop shut, of 160 | 154 | 158 |
| Chains shut at the eighth person, of 20 | 19 | 19 |
| Retellings repeating what was heard exactly | 21 | 7 |

- **Rumors now escalate.** "Did not open" becomes "slammed her shop shut", then
  "fled the town in sheer terror"; elsewhere she barricades the shop to starve
  the town. The next card takes the strong verb as what she did, so it stays.
- **It shows at 4 and 5.** 33 of 44 such readings have a "!", and
  none of the 116 rated 1 to 3.
- **Tone words rarely leak.** "Scandal" or "scandalous" appears twice and
  "alarming" never.
- **A chain with no sharpen stays flat**, as intended (run 059, chain 3).
- **Assimilate still replaces the reason**, so a chain carries one cause at a time.
- **First-person facts still leak**, in about 8 of 160 readings.

**Verdict:** a clear gain, and worth keeping. The clearest rumors so far that
grow as they travel. Two seeds, judged by one reader who knew which was which.

Runs: [058](runs/058-card-v2/), [059](runs/059-card-v2-seed-2/).

## Named facts and two reasons

`card` version 4: a listener's "I", "me" and "my" are replaced by their name,
and assimilate adds a reason, keeping at most two. Level drops one. Seeds as
before (runs 060 and 061). No retries or errors. Both changes were run together.
Judged by reading, by one reader who knew the version.

- **First person is gone:** no I, me, my or you in 160 readings, down from about 8.
- **The closure lasts:** every reading has her shop shut or her gone, and all
  twenty chains at the eighth person.
- **Two reasons often survive one hop.** 24 of 33 cards sent with two came back
  from the next reader with two.
- **Endings rarely hold both**, about 7 of 20. Level drops a reason often, and
  the teller sometimes blends two into one.
- **Blending makes new stories** ("the mayor sided with the cat") and some muddle
  ("sold Edna a stale loaf because she sold bad bread").
- **Tone turns into causes.** With no reason sent, the next card still found one
  in 19 of 41 cases, often from the dramatic wording ("to leave the town in
  silence"). That takes one of the two places.
- **A stray `</think>` got through** (run 061, chain 5): the model wrote the
  sentence, the tag, and the sentence again, and `clean` only removes a block
  that starts with `<think>`. The next readings then grew a "Mayor Thorne".

**Verdict:** causes do pile up, mildly, and the stories stay readable. Keep it.

Runs: [060](runs/060-card-v4/), [061](runs/061-card-v4-seed-2/).
