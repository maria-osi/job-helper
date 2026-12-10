"""Renderizado a LaTeX del contenido estructurado."""

from job_helper.domain.application_document import (
    CvContent,
    EducationEntry,
    ExperienceEntry,
    LetterContent,
    ProjectEntry,
    SkillGroup,
)
from job_helper.infrastructure.documents.latex_render import (
    CV_SLOTS,
    EDUCATION_SLOT,
    EXPERIENCE_SLOT,
    LETTER_SLOTS,
    MOTIVATION_SLOT,
    OPENING_SLOT,
    PROJECTS_SLOT,
    SKILLS_SLOT,
    SUMMARY_SLOT,
    fill_slots,
    render_cv,
    render_letter,
)


def cv() -> CvContent:
    return CvContent(
        summary=("First & best", "Second"),
        skills=(SkillGroup(label="Tools", items=("Python", "C_sharp")),),
        projects=(
            ProjectEntry(title="Proj", note="solo", bullets=("Did 100% of it",)),
        ),
        experience=(
            ExperienceEntry(
                title="Dev",
                organization="Acme",
                dates="2020",
                location="Madrid",
                bullets=("One", "Two"),
            ),
        ),
        education=(EducationEntry(title="BSc", dates="2015", bullets=()),),
    )


def test_cv_slots_are_rendered() -> None:
    values = render_cv(cv())

    assert values[SUMMARY_SLOT] == "First \\& best\n\nSecond"
    assert values[SKILLS_SLOT] == "\\textbf{Tools:} Python, C\\_sharp"
    assert values[PROJECTS_SLOT].startswith("\\textbf{Proj} \\textit{solo}")
    assert "\\item Did 100\\% of it" in values[PROJECTS_SLOT]
    assert values[EXPERIENCE_SLOT].startswith("\\role{Dev}{2020}{Acme}{Madrid}")
    assert values[EXPERIENCE_SLOT].count("\\item") == 2
    assert values[EDUCATION_SLOT] == "\\textbf{BSc} \\hfill 2015"


def test_empty_lists_render_empty() -> None:
    empty = CvContent(
        summary=("x",), skills=(), projects=(), experience=(), education=()
    )
    values = render_cv(empty)

    assert values[SKILLS_SLOT] == ""
    assert values[PROJECTS_SLOT] == ""
    assert values[EXPERIENCE_SLOT] == ""
    assert values[EDUCATION_SLOT] == ""


def test_letter_keeps_paragraph_breaks_and_escapes() -> None:
    values = render_letter(
        LetterContent(opening="A\n\nB $5", relevance="r", motivation="m")
    )

    assert values[OPENING_SLOT] == "A\n\nB \\$5"
    assert values[MOTIVATION_SLOT] == "m"


def test_model_text_with_markers_is_not_a_slot() -> None:
    values = render_letter(
        LetterContent(opening="%%EMAIL%% \\x {y}", relevance="r", motivation="m")
    )
    filled = fill_slots("%%OPENING%% %%EMAIL%%", {**values, "%%EMAIL%%": "me@x.com"})

    assert filled == "\\%\\%EMAIL\\%\\% \\textbackslash{}x \\{y\\} me@x.com"


def test_fill_slots_leaves_unknown_slots_and_scans_once() -> None:
    assert fill_slots("%%A%% %%B%% %%C%%", {"%%A%%": "%%B%%", "%%B%%": "b"}) == (
        "%%B%% b %%C%%"
    )


def test_slot_lists_are_complete() -> None:
    assert len(CV_SLOTS) == 7
    assert len(LETTER_SLOTS) == 7
