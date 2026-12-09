"""Texto de las secciones «Dominado» y «En aprendizaje» del perfil."""

import re

from .text_match import normalize

MASTERED_HEADING = "Dominado"
LEARNING_HEADING = "En aprendizaje"

_HEADING = re.compile(r"^\s*#{1,6}\s+(.*?)\s*#*\s*$")


def extract_stack_text(profile: str) -> str:
    """Devuelve el texto de «Dominado» y «En aprendizaje», y nada más del perfil.

    Un encabezado Markdown abre sección y el siguiente la cierra. Cada sección
    sale con su nombre en la primera línea. No modifica el perfil.
    """
    return extract_matter_text(profile, (MASTERED_HEADING, LEARNING_HEADING))


def extract_matter_text(profile: str, headings: tuple[str, ...]) -> str:
    """Devuelve el texto de las secciones con esos encabezados, y nada más.

    Misma regla que `extract_stack_text`, con los encabezados que se pasan.
    """
    wanted = {normalize(h) for h in headings}
    sections: list[list[str]] = []
    current: list[str] | None = None
    for line in profile.splitlines():
        heading = _HEADING.match(line)
        if heading:
            name = heading.group(1)
            current = [name] if normalize(name) in wanted else None
            if current is not None:
                sections.append(current)
            continue
        if current is not None:
            current.append(line)
    return "\n\n".join("\n".join(lines).strip() for lines in sections)
