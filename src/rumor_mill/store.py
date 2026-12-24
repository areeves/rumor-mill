"""One directory per run: meta.json plus versions.jsonl, written as it goes."""

import json
from datetime import datetime
from pathlib import Path

from .models import Version


class RunLog:
    def __init__(self, path: Path):
        self.path = path
        self.versions_file = path / "versions.jsonl"

    @classmethod
    def create(cls, root: Path, meta: dict) -> "RunLog":
        path = root / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        path.mkdir(parents=True)
        (path / "meta.json").write_text(json.dumps(meta, indent=2))
        return cls(path)

    @staticmethod
    def latest(root: Path) -> "RunLog | None":
        runs = sorted(p.parent for p in root.glob("*/versions.jsonl"))
        return RunLog(runs[-1]) if runs else None

    def append(self, version: Version) -> None:
        with self.versions_file.open("a", encoding="utf-8") as f:
            f.write(version.model_dump_json() + "\n")

    def read(self) -> list[Version]:
        lines = self.versions_file.read_text(encoding="utf-8").splitlines()
        return [Version.model_validate_json(line) for line in lines]
