"""Do runs: one attempt at a time, logged, and able to carry on where it stopped."""

import faulthandler
import logging
import signal
import sys
import threading
from collections.abc import Callable
from contextlib import contextmanager

from openai import APIConnectionError, InternalServerError
from rich.console import Console
from rich.markup import escape

from .config import Settings
from .experiments import EXPERIMENTS
from .llm import OpenAICompatibleLLM
from .replay import Changed, ReplayLLM
from .store import Busy, RunLog

log = logging.getLogger(__name__)

# A run is given up on after this many failures in a row with no new reply.
MAX_FAILURES = 3

DONE, FAILED, UNAVAILABLE, BUSY = "done", "failed", "unavailable", "busy"


class Stopped(BaseException):
    """The process was asked to stop. Not an Exception, so nothing swallows it."""


class Tee:
    """Print to the terminal and to the run's log."""

    def __init__(self, console: Console, file):
        self.console = console
        self.file = Console(file=file, width=100, force_terminal=False, color_system=None)

    def print(self, *objects) -> None:
        self.console.print(*objects)
        self.file.print(*objects)
        self.file.file.flush()


@contextmanager
def logging_to(path):
    """Send log records and hard crashes to `path`, and yield the open file."""
    with path.open("a", encoding="utf-8") as file:
        root = logging.getLogger()
        level = root.level
        to_file = logging.StreamHandler(file)
        to_file.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        to_screen = logging.StreamHandler(sys.stderr)
        to_screen.setLevel(logging.WARNING)
        to_screen.addFilter(lambda record: not record.exc_info)  # tracebacks: file only
        root.addHandler(to_file)
        root.addHandler(to_screen)
        root.setLevel(logging.INFO)
        faulthandler.enable(file)
        try:
            yield file
        finally:
            faulthandler.disable()
            root.removeHandler(to_file)
            root.removeHandler(to_screen)
            root.setLevel(level)


@contextmanager
def stop_signals():
    """Turn a request to stop into `Stopped`, so that it gets logged."""
    if threading.current_thread() is not threading.main_thread():
        yield
        return

    def stop(number, frame):
        raise Stopped(signal.Signals(number).name)

    names = [n for n in ("SIGINT", "SIGTERM", "SIGHUP") if hasattr(signal, n)]
    previous = {n: signal.signal(getattr(signal, n), stop) for n in names}
    try:
        yield
    finally:
        for name, handler in previous.items():
            signal.signal(getattr(signal, name), handler)


def attempt(
    run: RunLog,
    console: Console,
    embedder: Callable,
    *,
    verbose: bool = False,
) -> str:
    """Do `run` from where it got to. Returns how it went."""
    try:
        with run.lock(), stop_signals(), logging_to(run.log_file) as file:
            return _attempt(run, Tee(console, file), embedder, verbose)
    except Busy:
        console.print(f"{run.path} is being worked on by another process.")
        return BUSY


def _attempt(run: RunLog, out: Tee, embedder: Callable, verbose: bool) -> str:
    meta, status = run.meta(), run.status()
    if status["state"] == "running":
        log.warning(
            "the last attempt ended without saying why: it was killed, or Docker or the "
            "machine stopped"
        )
    settings = Settings()
    llm = ReplayLLM(OpenAICompatibleLLM(settings, seed=meta["seed"]), run)
    log.info("starting %s with %d calls already logged", meta["kind"], len(llm.logged))
    out.print(f"[dim]{meta['kind']} | {meta['model']} | seed {meta['seed']} | {run.path}[/]")
    run.save_status(state="running", error=None)
    run.resume_results()
    try:
        EXPERIMENTS[meta["kind"]](meta, llm, run, out, embedder, verbose)
    except Stopped as stopped:
        log.warning("stopped by %s after %d calls", stopped, llm.done)
        run.save_status(state="stopped", error=f"stopped by {stopped}")
        raise
    except (APIConnectionError, InternalServerError) as error:
        # The server is down or loading: not the run's fault, so it is not counted.
        log.exception("could not reach the model after %d calls", llm.done)
        run.save_status(state="stopped", error=repr(error))
        out.print(f"[red]Model call failed:[/] {escape(str(error))}")
        return UNAVAILABLE
    except Exception as error:
        log.exception("failed after %d calls", llm.done)
        failures = 1 if llm.new else run.status()["failures"] + 1
        give_up = isinstance(error, Changed) or failures >= MAX_FAILURES
        state = "failed" if give_up else "stopped"
        run.save_status(state=state, failures=failures, error=repr(error))
        out.print(f"[red]Run stopped:[/] {escape(str(error))}")
        out.print(f"See {run.log_file}")
        return FAILED
    run.save_status(state="done", calls=llm.done, failures=0)
    log.info("finished")
    out.print(f"[dim]{llm.calls} model calls. Saved in {run.path}[/]")
    return DONE
