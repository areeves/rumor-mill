from pathlib import Path

import yaml

from .models import MixScenario, Scenario, TownScenario


def load_scenario(path: Path) -> Scenario:
    return Scenario.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def load_mix_scenario(path: Path) -> MixScenario:
    return MixScenario.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def load_town_scenario(path: Path) -> TownScenario:
    return TownScenario.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
