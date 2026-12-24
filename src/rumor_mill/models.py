from pydantic import BaseModel, Field, model_validator


class Character(BaseModel):
    name: str
    traits: str


class Scenario(BaseModel):
    title: str
    event: str
    """What actually happened. Only the first character ever sees this."""
    characters: list[Character] = Field(min_length=2)
    entities: dict[str, list[str]] = {}
    """People and things in the event: label to the words that count as it."""
    newcomers: dict[str, list[str]] = {}
    """People and things not in the event, worth noticing if they turn up."""

    @model_validator(mode="after")
    def unique_names(self) -> "Scenario":
        names = [c.name for c in self.characters]
        if len(set(names)) != len(names):
            raise ValueError("character names must be unique")
        return self


class Version(BaseModel):
    """One character's memory of the rumor. `parent_id` forms the family tree."""

    id: int
    parent_id: int | None
    holder: str
    text: str
    told: str | None = None
    """What the speaker said aloud."""
    heard: str | None = None
    """What reached the listener: any opening "Name," removed, then mishearing."""
    recalled: str | None = None
    """What the listener wrote down, before `text` was cut to the word limit."""
    kept: list[str] | None = None
    """Scenario entities mentioned in `text`. None if not tracked."""
    new: list[str] | None = None
    """Scenario newcomers mentioned in `text`."""
    similarity: float = 1.0
    """Word overlap with the original event, 0 to 1."""
