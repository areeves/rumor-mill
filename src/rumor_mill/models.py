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


class MixScenario(BaseModel):
    """Two unrelated events that listeners hear about together."""

    title: str
    events: list[str] = Field(min_length=2, max_length=2)


class MixSample(BaseModel):
    """What one listener remembers after hearing both events."""

    id: int
    heard: list[str]
    """The two events, in the order given."""
    recalled: str
    text: str
    """`recalled` cut to the word limit."""
    kept: list[int]
    """For each event, how many words found only in it are still in `text`."""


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
    source: str | None = None
    """Who told them; None if they heard the original rumor."""
    heard: str
    memory: list[str]
    """What the person knew when they heard it."""
    recalled: str
    text: str
    """`recalled` cut to the word limit; added to their memory."""
    claim: str | None = None
    """With separate parts: the news itself, and in `why` the reason for it."""
    why: str | None = None
    stake: float | None = None
    """With --interest: similarity of what they heard to their own facts."""
    stake_rank: float | None = None
    agreement: str | None = None
    """SAME, ADDS or CONFLICTS; None if they heard only one version."""
    judgements: list[str] | None = None
    """The model's replies when comparing versions."""
    tells: int | None = None
    """How many of the next people they go on to tell."""


class AbsorbSample(BaseModel):
    """One reading of the second rumor in the `absorb` probe."""

    sample: int
    condition: str
    earlier: str
    """The reading of the first rumor made for this sample."""
    memory: list[str]
    recalled: str
    text: str
    has_news: bool
    has_old: bool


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
    claim: str | None = None
    why: str | None = None
    has_news: bool
    """Word match on a reading of the second rumor, on `claim` alone if there is
    one; always False for the first."""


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
