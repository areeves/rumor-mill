"""One directory per run, holding everything needed to do or finish it.

meta.json     what to run, fixed when the run is created
calls.jsonl   every model call and its reply, used to resume
status.json   how far it has got
run.log       what was printed, and what went wrong
*.jsonl       the results, rewritten from the start on each attempt
"""

import json
import os
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from .models import Version

try:
    import fcntl
except ImportError:  # not on Windows outside Docker
    fcntl = None

RESULTS = {
    "run": "versions.jsonl",
    "mix": "samples.jsonl",
    "town": "readings.jsonl",
    "absorb": "samples.jsonl",
    "fade": "readings.jsonl",
    "card": "readings.jsonl",
}


class Busy(Exception):
    """Another process is working on this run."""


class RunLog:
    def __init__(self, path: Path):
        self.path = path
        self._already = 0

    @property
    def versions_file(self) -> Path:
        return self.path / RESULTS["run"]

    @property
    def calls_file(self) -> Path:
        return self.path / "calls.jsonl"

    @property
    def log_file(self) -> Path:
        return self.path / "run.log"

    @property
    def results_file(self) -> Path:
        return self.path / RESULTS[self.meta()["kind"]]

    @classmethod
    def create(cls, root: Path, meta: dict) -> "RunLog":
        path = root / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        path.mkdir(parents=True)
        (path / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        run = cls(path)
        run.save_status(state="pending", calls=0, failures=0, error=None)
        return run

    @staticmethod
    def latest(root: Path) -> "RunLog | None":
        runs = sorted(p.parent for p in root.glob("*/versions.jsonl"))
        return RunLog(runs[-1]) if runs else None

    @staticmethod
    def all(root: Path) -> "list[RunLog]":
        """Every resumable run under `root`, oldest first."""
        paths = [p.parent for p in root.rglob("status.json")]
        return [RunLog(p) for p in sorted(paths, key=lambda p: p.name)]

    def meta(self) -> dict:
        return json.loads((self.path / "meta.json").read_text(encoding="utf-8"))

    def status(self) -> dict:
        return json.loads((self.path / "status.json").read_text(encoding="utf-8"))

    def save_status(self, **changes) -> None:
        file = self.path / "status.json"
        status = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
        temporary = file.with_suffix(".tmp")
        temporary.write_text(json.dumps({**status, **changes}, indent=2), encoding="utf-8")
        temporary.replace(file)  # never leaves a half-written status

    @contextmanager
    def lock(self):
        """Hold the run for one process. Freed by itself if the process dies."""
        with (self.path / "lock").open("w") as f:
            if fcntl:
                try:
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    raise Busy from None
            yield

    def append_line(self, file: Path, line: str) -> None:
        with file.open("a", encoding="utf-8") as f:
            f.write(line + "\n")

    def resume_results(self) -> None:
        """Keep the results already saved: replaying makes the same ones again."""
        self._already = len(_whole_lines(self.results_file))

    def add_result(self, line: str) -> None:
        if self._already:
            self._already -= 1
        else:
            self.append_line(self.results_file, line)

    def append(self, version: Version) -> None:
        self.append_line(self.versions_file, version.model_dump_json())

    def read(self) -> list[Version]:
        lines = self.versions_file.read_text(encoding="utf-8").splitlines()
        return [Version.model_validate_json(line) for line in lines]

    def logged_calls(self) -> list[dict]:
        """The calls made so far. A last line cut off by a crash is removed."""
        return [json.loads(line) for line in _whole_lines(self.calls_file)]

    def log_call(self, call: dict) -> None:
        with self.calls_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(call) + "\n")
            f.flush()
            os.fsync(f.fileno())


def _whole_lines(file: Path) -> list[bytes]:
    """The complete lines of `file`; a partial last line is cut from it."""
    if not file.exists():
        return []
    data = file.read_bytes()
    whole = data[: data.rfind(b"\n") + 1]
    if whole != data:
        os.truncate(file, len(whole))
    return whole.splitlines()
