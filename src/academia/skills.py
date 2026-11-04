"""Skill library: reusable knowledge packs stored as folders under `skills/`.

Una skill es una carpeta con un `SKILL.md`:

    ---
    name: error-taxonomy
    description: Una línea que dice para qué sirve.
    ---
    Instrucciones completas...

más los archivos de datos que necesite (p. ej. `taxonomy.toml`).

Progressive disclosure: el "catálogo" (nombre + descripción) es barato y se
puede enseñar siempre; las instrucciones y los datos solo se cargan en el
contexto del modelo cuando un agente necesita esa skill.
"""

from dataclasses import dataclass
from pathlib import Path

# src/academia/skills.py -> raíz del proyecto -> skills/
DEFAULT_SKILLS_DIR = Path(__file__).resolve().parents[2] / "skills"
SKILL_FILE = "SKILL.md"


class SkillNotFoundError(LookupError):
    """Raised when a skill name is not in the library."""


@dataclass(frozen=True)
class SkillInfo:
    """The cheap part of a skill: what goes in the catalogue."""

    name: str
    description: str
    path: Path  # carpeta de la skill


def parse_skill_file(text: str) -> tuple[dict[str, str], str]:
    """Split a SKILL.md into its frontmatter fields and its body.

    Solo admitimos `clave: valor` de una línea: suficiente para name y
    description sin depender de una librería YAML.
    """
    lines = text.lstrip("\ufeff").splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("SKILL.md must start with a '---' frontmatter block.")
    try:
        end = next(i for i, line in enumerate(lines[1:], start=1) if line.strip() == "---")
    except StopIteration:
        raise ValueError("SKILL.md frontmatter is not closed with '---'.") from None

    fields: dict[str, str] = {}
    for line in lines[1:end]:
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip()
    body = "\n".join(lines[end + 1 :]).strip()
    return fields, body


class SkillLibrary:
    """Finds skills on disk and loads them on demand."""

    def __init__(self, root: Path = DEFAULT_SKILLS_DIR) -> None:
        self.root = root

    def catalogue(self) -> list[SkillInfo]:
        """Name and description of every skill, sorted by name."""
        skills = []
        for skill_file in sorted(self.root.glob(f"*/{SKILL_FILE}")):
            fields, _ = parse_skill_file(skill_file.read_text(encoding="utf-8"))
            skills.append(
                SkillInfo(
                    name=fields.get("name", skill_file.parent.name),
                    description=fields.get("description", ""),
                    path=skill_file.parent,
                )
            )
        return skills

    def get(self, name: str) -> SkillInfo:
        for skill in self.catalogue():
            if skill.name == name:
                return skill
        available = ", ".join(skill.name for skill in self.catalogue()) or "(none)"
        raise SkillNotFoundError(f"Unknown skill {name!r}. Available: {available}")

    def instructions(self, name: str) -> str:
        """The body of SKILL.md: the instructions a model should follow."""
        skill = self.get(name)
        _, body = parse_skill_file((skill.path / SKILL_FILE).read_text(encoding="utf-8"))
        return body

    def resource(self, name: str, filename: str) -> str:
        """Read an extra file that ships with the skill (data, examples...)."""
        return (self.get(name).path / filename).read_text(encoding="utf-8")
