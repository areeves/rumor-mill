from pydantic import BaseModel, Field, model_validator


class Character(BaseModel):
    name: str
    traits: str


class Scenario(BaseModel):
    title: str
    event: str
    """What actually happened. Only the first character ever sees this."""
    characters: list[Character] = Field(min_length=2)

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
    """What the listener wrote down, before it was shortened to the word limit."""
    summary: str | None = None
    """The model's shortening of `recalled`, if that was too long."""
    similarity: float = 1.0
    """Word overlap with the original event, 0 to 1."""
