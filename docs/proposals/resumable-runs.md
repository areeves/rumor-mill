# Proposal: resumable runs

Status: proposed, not started. From a discussion with the owner, 2026-12-27.

## Problem

A long run that is interrupted has to start again. `town --tell 2` takes about
two and a half hours on the owner's machine, and Docker Desktop on Windows has
dropped a run partway through.

## Idea

Separate defining a run from doing it.

- `init` creates a run directory holding everything needed: experiment type
  (`run`, `town` or `mix`), scenario, settings, model and seed. It calls no model.
- `work` scans `runs/`, finishes each unfinished run, one at a time, and exits.
  A new run is simply an unfinished run with nothing done.
- Later, `work --watch` runs as a Compose service with
  `restart: unless-stopped`, so work carries on once Docker is back after a
  crash, and newly created runs are picked up.

Several runs, such as the same experiment on two seeds, can then be queued and
left.

## Resume at the model call

Log every model call as soon as it returns. To resume, run the experiment from
the start and answer from the log until it runs out, then call the model.

- One mechanism covers all three experiments. None needs its own resume logic.
- Code-owned randomness (mishearing in `run`) repeats from the seed.
- The model's seed is `seed + calls`, so the log must keep the call count,
  including retries after empty replies.
- Log the prompts as well as the reply. If a replayed prompt differs from the
  logged one, the code or scenario has changed: stop instead of mixing two
  versions in one run.
- A line cut off by a crash is discarded and that call made again.

A resumed run should match an uninterrupted one on the same machine. That needs
checking with a real model.

## Rules for `work`

- **Model:** the server loads one model. Skip runs that name another.
- **Failures:** record them, and stop retrying a run that keeps failing, so a
  restarting service does not loop on it.
- **One worker** at a time, which avoids locking.

## Compatibility

The run format and commands may change without keeping the old ones (the owner
does not mind). Recorded runs in `docs/runs/` stay as data, though `show` may no
longer replay them.

## Suggested order

Each its own PR:

1. The call log and replay, with tests using a fake model.
2. `init` and `work`.
3. `work --watch` and the Compose service.

## Open questions

- Do `run`, `town` and `mix` remain as shortcuts for `init` then `work`?
- How is a finished run marked: a status file, or worked out from the log?
