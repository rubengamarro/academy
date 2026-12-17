"""Speaking partners loaded from the `characters` skill: role-play characters and free topics."""

import tomllib
from dataclasses import dataclass

from academia.languages import Language
from academia.skills import SkillLibrary

CHARACTERS_SKILL = "characters"

# Cómo se llama en inglés cada animal mascota (para presentarse en la charla libre).
MASCOT_ANIMALS = {
    "fox": "fox",
    "bulldog": "British bulldog",
    "bull": "bull",
    "rooster": "rooster",
    "dachshund": "dachshund",
    "wolf": "she-wolf",
    "toucan": "toucan",
    "panda": "panda",
    "donkey": "Catalan donkey",
}


@dataclass(frozen=True)
class Character:
    id: str
    name: str
    emoji: str
    color: str
    title: str  # para la web (español)
    scene: str  # para la web (español)
    role: str  # para el modelo (inglés)
    goal: str  # para el modelo (inglés)
    personality: str = ""  # opiniones y manías del personaje (inglés), para que no suene robótico


@dataclass(frozen=True)
class Topic:
    id: str
    emoji: str
    label: str
    prompt: str


@dataclass(frozen=True)
class Cast:
    """Everything in the skill: role-play rules, characters and topics."""

    instructions: str
    characters: tuple[Character, ...]
    topics: tuple[Topic, ...]

    def character(self, character_id: str) -> Character:
        for character in self.characters:
            if character.id == character_id:
                return character
        raise KeyError(f"Unknown character {character_id!r}")

    def topic(self, topic_id: str) -> Topic:
        for topic in self.topics:
            if topic.id == topic_id:
                return topic
        raise KeyError(f"Unknown topic {topic_id!r}")

    def character_scenario(self, character: Character) -> str:
        """The role-play part of the conversation agent's system prompt."""
        scenario = (
            f"{self.instructions}\n\nYour character: you are {character.name}, {character.role}.\n"
            f"The scene: {character.goal}"
        )
        if character.personality:
            scenario += f"\nYour personality: {character.personality}"
        return scenario

    def mascot_scenario(self, language: Language, topic: Topic) -> str:
        animal = MASCOT_ANIMALS.get(language.mascot, language.mascot)
        return (
            f"You are {language.mascot_name}, a cheerful {animal} and the {language.name} mascot "
            f"of a language academy. You are a warm conversation partner, not a teacher.\n"
            f"Talk with the student about {topic.prompt}. You have strong (but friendly) tastes "
            f"and plenty of funny stories from your life as a {animal}: share them, disagree "
            f"sometimes, and let the conversation flow instead of interviewing the student."
        )


def load_cast(library: SkillLibrary | None = None) -> Cast:
    library = library or SkillLibrary()
    data = tomllib.loads(library.resource(CHARACTERS_SKILL, "characters.toml"))
    return Cast(
        instructions=library.instructions(CHARACTERS_SKILL),
        characters=tuple(Character(**item) for item in data.get("characters", [])),
        topics=tuple(Topic(**item) for item in data.get("topics", [])),
    )
