"""Contenido estructurado del CV y de la carta que redacta el modelo."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True, kw_only=True)
class SkillGroup:
    label: str
    items: tuple[str, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectEntry:
    title: str
    note: str
    bullets: tuple[str, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class ExperienceEntry:
    title: str
    organization: str
    dates: str
    location: str
    bullets: tuple[str, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class EducationEntry:
    title: str
    dates: str
    bullets: tuple[str, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class CvContent:
    summary: tuple[str, ...]
    skills: tuple[SkillGroup, ...]
    projects: tuple[ProjectEntry, ...]
    experience: tuple[ExperienceEntry, ...]
    education: tuple[EducationEntry, ...]

    def texts(self) -> tuple[str, ...]:
        """Todas las cadenas del CV, para comprobar las cifras."""
        texts: list[str] = list(self.summary)
        for group in self.skills:
            texts.extend((group.label, *group.items))
        for project in self.projects:
            texts.extend((project.title, project.note, *project.bullets))
        for job in self.experience:
            texts.extend(
                (job.title, job.organization, job.dates, job.location, *job.bullets)
            )
        for study in self.education:
            texts.extend((study.title, study.dates, *study.bullets))
        return tuple(texts)


@dataclass(frozen=True, slots=True, kw_only=True)
class LetterContent:
    opening: str
    relevance: str
    motivation: str

    def texts(self) -> tuple[str, ...]:
        """Todas las cadenas de la carta, para comprobar las cifras."""
        return (self.opening, self.relevance, self.motivation)
