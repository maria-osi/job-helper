"""Contenido estructurado: inmutable y con todas sus cadenas en `texts()`."""

import dataclasses

import pytest

from job_helper.domain.application_document import (
    CvContent,
    EducationEntry,
    ExperienceEntry,
    LetterContent,
    ProjectEntry,
    SkillGroup,
)


def make_cv() -> CvContent:
    return CvContent(
        summary=("S1", "S2"),
        skills=(SkillGroup(label="Languages", items=("Python", "SQL")),),
        projects=(ProjectEntry(title="P", note="N", bullets=("pb1", "pb2")),),
        experience=(
            ExperienceEntry(
                title="T",
                organization="O",
                dates="D",
                location="L",
                bullets=("eb",),
            ),
        ),
        education=(EducationEntry(title="Et", dates="Ed", bullets=("edb",)),),
    )


def test_cv_texts_collects_every_string() -> None:
    assert make_cv().texts() == (
        "S1",
        "S2",
        "Languages",
        "Python",
        "SQL",
        "P",
        "N",
        "pb1",
        "pb2",
        "T",
        "O",
        "D",
        "L",
        "eb",
        "Et",
        "Ed",
        "edb",
    )


def test_empty_lists_have_no_texts() -> None:
    cv = CvContent(summary=("S",), skills=(), projects=(), experience=(), education=())

    assert cv.texts() == ("S",)


def test_letter_texts() -> None:
    letter = LetterContent(opening="a", relevance="b", motivation="c")

    assert letter.texts() == ("a", "b", "c")


def test_content_is_frozen() -> None:
    letter = LetterContent(opening="a", relevance="b", motivation="c")

    with pytest.raises(dataclasses.FrozenInstanceError):
        letter.opening = "x"  # type: ignore[misc]
