"""Conversión del contenido estructurado en texto LaTeX por hueco.

Funciones puras: todo texto que no viene de la plantilla se escapa aquí.
"""

import re
from collections.abc import Mapping

from job_helper.domain.application_document import (
    CvContent,
    EducationEntry,
    ExperienceEntry,
    LetterContent,
    ProjectEntry,
    SkillGroup,
)
from job_helper.domain.application_text import EMAIL_MARKER, PHONE_MARKER
from job_helper.infrastructure.documents.latex_escape import escape_latex

SUMMARY_SLOT = "%%SUMMARY%%"
SKILLS_SLOT = "%%TECHNICAL_SKILLS%%"
PROJECTS_SLOT = "%%PROJECTS%%"
EXPERIENCE_SLOT = "%%EXPERIENCE%%"
EDUCATION_SLOT = "%%EDUCATION%%"
CONTACT_SLOT = "%%CONTACT%%"
DATE_SLOT = "%%DATE%%"
COMPANY_SLOT = "%%COMPANY_NAME%%"
JOB_TITLE_SLOT = "%%JOB_TITLE%%"
OPENING_SLOT = "%%OPENING%%"
RELEVANCE_SLOT = "%%RELEVANCE%%"
MOTIVATION_SLOT = "%%MOTIVATION%%"

CV_SLOTS = (
    EMAIL_MARKER,
    PHONE_MARKER,
    SUMMARY_SLOT,
    SKILLS_SLOT,
    PROJECTS_SLOT,
    EXPERIENCE_SLOT,
    EDUCATION_SLOT,
)
LETTER_SLOTS = (
    CONTACT_SLOT,
    DATE_SLOT,
    COMPANY_SLOT,
    JOB_TITLE_SLOT,
    OPENING_SLOT,
    RELEVANCE_SLOT,
    MOTIVATION_SLOT,
)

SLOT_PATTERN = re.compile(r"%%[A-Z_]+%%")
_BLANK_LINES = re.compile(r"\n\s*\n")


def _itemize(bullets: tuple[str, ...]) -> str:
    if not bullets:
        return ""
    items = "\n".join(f"  \\item {escape_latex(bullet)}" for bullet in bullets)
    return f"\\begin{{itemize}}\n{items}\n\\end{{itemize}}"


def _join(blocks: list[str], separator: str) -> str:
    return separator.join(block for block in blocks if block)


def _skill(group: SkillGroup) -> str:
    label = escape_latex(group.label)
    items = ", ".join(escape_latex(item) for item in group.items)
    return f"\\textbf{{{label}:}} {items}".rstrip()


def _project(project: ProjectEntry) -> str:
    head = f"\\textbf{{{escape_latex(project.title)}}}"
    if project.note.strip():
        head += f" \\textit{{{escape_latex(project.note)}}}"
    return _join([head, _itemize(project.bullets)], "\n")


def _job(job: ExperienceEntry) -> str:
    head = (
        f"\\role{{{escape_latex(job.title)}}}{{{escape_latex(job.dates)}}}"
        f"{{{escape_latex(job.organization)}}}{{{escape_latex(job.location)}}}"
    )
    return _join([head, _itemize(job.bullets)], "\n")


def _study(study: EducationEntry) -> str:
    head = f"\\textbf{{{escape_latex(study.title)}}}"
    if study.dates.strip():
        head += f" \\hfill {escape_latex(study.dates)}"
    return _join([head, _itemize(study.bullets)], "\n")


def render_cv(content: CvContent) -> dict[str, str]:
    """Texto LaTeX de cada hueco de contenido del CV, ya escapado."""
    return {
        SUMMARY_SLOT: "\n\n".join(escape_latex(p) for p in content.summary),
        SKILLS_SLOT: " \\\\\n".join(_skill(group) for group in content.skills),
        PROJECTS_SLOT: _join([_project(p) for p in content.projects], "\n\n"),
        EXPERIENCE_SLOT: _join([_job(j) for j in content.experience], "\n\n"),
        EDUCATION_SLOT: _join([_study(s) for s in content.education], "\n\n"),
    }


def _paragraphs(text: str) -> str:
    parts = (part.strip() for part in _BLANK_LINES.split(text.strip()))
    return "\n\n".join(escape_latex(part) for part in parts if part)


def render_letter(content: LetterContent) -> dict[str, str]:
    """Texto LaTeX de cada hueco de contenido de la carta, ya escapado."""
    return {
        OPENING_SLOT: _paragraphs(content.opening),
        RELEVANCE_SLOT: _paragraphs(content.relevance),
        MOTIVATION_SLOT: _paragraphs(content.motivation),
    }


def fill_slots(template: str, values: Mapping[str, str]) -> str:
    """Sustituye cada `%%NOMBRE%%` con valor, en una sola pasada.

    Lo insertado no se vuelve a escanear. Un hueco sin valor se deja tal cual.
    """
    return SLOT_PATTERN.sub(lambda m: values.get(m.group(0), m.group(0)), template)
