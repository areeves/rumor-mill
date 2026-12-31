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


class Person(BaseModel):
    name: str
    knows: list[str]
    """What they know before hearing any rumor."""


class TownScenario(BaseModel):
    """Rumors, in the order they go round, and the people who hear them."""

    title: str
    rumors: list[str] = Field(min_length=1)
    people: list[Person] = Field(min_length=1)


class Reading(BaseModel):
    """What one person took a piece of news to mean."""

    id: int
    rumor: int
    """Which rumor, counting from 1."""
    holder: str
    heard: str
    memory: list[str]
    """What the person knew when they heard it."""
    recalled: str
    text: str
    """`recalled` cut to the word limit; added to their memory."""
class FadeReading(BaseModel):
    """One reading in the `fade` probe."""

    chain: int
    condition: str
    position: int
    """Place in the chain, from 1."""
    rumor: int
    holder: str
    heard: str
    memory: list[str]
    recalled: str
    text: str
    has_news: bool
    """Word match on a reading of the second rumor; always False for the first."""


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
    similarity: float = 1.0
    """Word overlap with the original event, 0 to 1."""


class Card(BaseModel):
    """A rumor sorted into slots. An empty slot is one that was not said."""

    who: str
    did_what: str
    to_whom: str
    where: str
    why: list[str]
    """The reasons given, oldest first."""
    how_bad: int = Field(ge=1, le=5)


class CardReading(BaseModel):
    """One person's turn in the `card` probe."""

    chain: int
    position: int
    holder: str
    heard: str
    filled: Card
    """The card as the model filled it in."""
    change: str
    """What the code then did to it."""
    card: Card
    """The card after the change, which is what was retold."""
    recalled: str
    text: str
    has_news: bool
