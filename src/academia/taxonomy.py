"""Error taxonomy loaded from the `error-taxonomy` skill."""

import tomllib
from dataclasses import dataclass

from academia.skills import SkillLibrary

TAXONOMY_SKILL = "error-taxonomy"
FALLBACK_CATEGORY = "other"


@dataclass(frozen=True)
class ErrorCategory:
    code: str
    label: str
    description: str
    examples: tuple[str, ...]


@dataclass(frozen=True)
class ErrorTaxonomy:
    """The skill's instructions plus its list of categories."""

    instructions: str
    categories: tuple[ErrorCategory, ...]

    @property
    def codes(self) -> list[str]:
        return [category.code for category in self.categories]

    @property
    def labels(self) -> dict[str, str]:
        """code -> human label (for the report)."""
        return {category.code: category.label for category in self.categories}

    def normalize(self, code: str) -> str:
        """Return `code` if it exists, otherwise the fallback category."""
        code = code.strip().lower()
        return code if code in self.codes else FALLBACK_CATEGORY

    def to_prompt(self, compact: bool = False) -> str:
        """Text to put in a system prompt so the model knows the categories.

        `compact=True` deja un solo ejemplo por categoría: menos tokens que leer en cada
        llamada (en CPU, cada token del prompt también cuesta tiempo).
        """
        lines = [self.instructions, ""]
        for category in self.categories:
            examples = category.examples[:1] if compact else category.examples
            if compact and examples:
                lines.append(f"- {category.code}: {category.description} (e.g. {examples[0]})")
                continue
            lines.append(f"- {category.code}: {category.description}")
            lines += [f"    e.g. {example}" for example in examples]
        return "\n".join(lines)


def load_error_taxonomy(library: SkillLibrary | None = None) -> ErrorTaxonomy:
    """Load the `error-taxonomy` skill (instructions + taxonomy.toml)."""
    library = library or SkillLibrary()
    data = tomllib.loads(library.resource(TAXONOMY_SKILL, "taxonomy.toml"))
    categories = tuple(
        ErrorCategory(
            code=item["code"],
            label=item.get("label", item["code"]),
            description=item.get("description", ""),
            examples=tuple(item.get("examples", [])),
        )
        for item in data.get("categories", [])
    )
    if FALLBACK_CATEGORY not in {category.code for category in categories}:
        raise ValueError(f"The taxonomy must include an {FALLBACK_CATEGORY!r} category.")
    return ErrorTaxonomy(instructions=library.instructions(TAXONOMY_SKILL), categories=categories)
