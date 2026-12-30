"""Answer model calls from a run's log, then from the model once it runs out."""

import logging
import time

from .llm import LLM
from .store import RunLog

log = logging.getLogger(__name__)


class Changed(Exception):
    """A replayed prompt differs from the logged one."""


class ReplayLLM:
    def __init__(self, inner: LLM, run: RunLog):
        self.inner = inner
        self.run = run
        self.logged = run.logged_calls()
        self.done = 0
        """Calls answered so far, from the log or the model."""
        self.new = 0
        """Calls the model answered this time."""

    @property
    def calls(self) -> int:
        """Requests sent to the model, counting retries, over all attempts."""
        return getattr(self.inner, "calls", self.done)

    def complete(
        self, system: str, user: str, *, temperature: float, schema: dict | None = None
    ) -> str:
        # Left out when there is none, so that older logs still replay.
        extra = {} if schema is None else {"schema": schema}
        asked = {"system": system, "user": user, "temperature": temperature, **extra}
        if self.done < len(self.logged):
            call = self.logged[self.done]
            if any(call.get(key) != value for key, value in asked.items()):
                raise Changed(
                    f"call {self.done + 1} is not the one in calls.jsonl; the code or "
                    "scenario has changed since this run started"
                )
            # The model's seed depends on the request count, so carry it over.
            self.inner.calls = call["calls"]
            self.done += 1
            return call["reply"]
        started = time.monotonic()
        reply = self.inner.complete(system, user, temperature=temperature, **extra)
        self.done += 1
        self.new += 1
        self.run.log_call({**asked, "reply": reply, "calls": self.calls})
        self.run.save_status(calls=self.done, failures=0)
        log.info("call %d answered in %.1fs", self.done, time.monotonic() - started)
        return reply
