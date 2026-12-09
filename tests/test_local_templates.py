"""Las plantillas locales de la raíz traen todas las secciones y campos del contrato."""

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PROFILE_EXAMPLE = ROOT / "profile.example.md"
CRITERIA_EXAMPLE = ROOT / "criteria.example.yaml"
EXPECTED_HEADINGS = [
    "Resumen",
    "Experiencia",
    "Stack",
    "Dominado",
    "En aprendizaje",
    "Idiomas",
    "Qué busco",
    "Qué no quiero",
    "Ejemplos de ofertas ideales",
    "Ejemplos de ofertas que descartaría",
]
HEADING = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
SNAKE_CASE_KEY = re.compile(r"^\s*(?:-\s+)?[a-z][a-z0-9_]*:")
EXCLUSION_LISTS = [
    "title_words",
    "description_words",
    "technologies",
    "seniority",
    "companies",
    "sectors",
    "contract_types",
]
TRUST_SIGNALS = [
    "verified_page",
    "employee_count",
    "company_age",
    "recruitment_agency_or_consultancy",
    "repost",
]
LITERAL_TEXTS = [
    "Una coincidencia descarta la oferta antes de llegar al modelo.",
    "Si la oferta no publica salario, ese criterio no penaliza.",
    "página verificada",
    "número de empleados",
    "antigüedad de la empresa",
    "agencia de selección o consultora",
    "republicación",
    "euros al año",
]


def split_sections(text: str) -> list[tuple[int, str, str]]:
    """Devuelve (nivel, título, texto) por encabezado, hasta el siguiente encabezado."""
    sections: list[tuple[int, str, list[str]]] = []
    for line in text.splitlines():
        match = HEADING.match(line)
        if match:
            sections.append((len(match.group(1)), match.group(2), []))
        elif sections:
            sections[-1][2].append(line)
    return [(level, title, "\n".join(body).strip()) for level, title, body in sections]


def test_profile_example_has_all_sections() -> None:
    text = PROFILE_EXAMPLE.read_text(encoding="utf-8")
    sections = split_sections(text)
    inner = [(level, title, body) for level, title, body in sections if level in (2, 3)]
    assert [title for _, title, _ in inner] == EXPECTED_HEADINGS
    for _, title, body in inner:
        assert body, f"La sección «{title}» no tiene texto propio"


def load_criteria() -> dict:
    text = CRITERIA_EXAMPLE.read_text(encoding="utf-8")
    return yaml.safe_load(text)


def test_criteria_example_matches_contract() -> None:
    text = CRITERIA_EXAMPLE.read_text(encoding="utf-8")
    criteria = load_criteria()

    rubric = criteria["rubric"]
    assert rubric == {
        "stack_fit": 30,
        "seniority": 15,
        "modality_and_location": 15,
        "salary": 15,
        "company_trust": 15,
        "company_size": 10,
    }
    assert sum(rubric.values()) == 100

    limits = criteria["limits"]
    assert limits["max_searches"] == 3
    assert limits["max_offers_opened"] == 30
    assert limits["max_profiles_visited"] == 3
    assert limits["fit_threshold"] == 70

    assert criteria["accepted_languages"] == ["inglés", "español", "ruso"]
    assert criteria["must_mention"] and all(criteria["must_mention"])
    assert criteria["exclusions"]["required_languages"] == []
    for name in EXCLUSION_LISTS:
        values = criteria["exclusions"][name]
        assert isinstance(values, list) and values, f"exclusions.{name} está vacía"

    assert criteria["preferences"]["company_trust_signals"] == TRUST_SIGNALS
    assert criteria["rules"]["company_trust_signals"] == TRUST_SIGNALS
    assert criteria["rules"]["missing_salary_does_not_penalize"] is True

    for literal in LITERAL_TEXTS:
        assert literal in text, f"Falta «{literal}»"

    lines = text.splitlines()
    for index, line in enumerate(lines):
        if SNAKE_CASE_KEY.match(line):
            assert index > 0 and lines[index - 1].lstrip().startswith("#"), (
                f"La línea {index + 1} no tiene un comentario antes: {line.strip()}"
            )


def test_criteria_example_search_and_preferences() -> None:
    criteria = load_criteria()

    search = criteria["searches"][0]
    assert "desarrollador backend" in search["roles"]
    assert "Madrid" in search["locations"]
    assert search["modality"] == ["remote", "hybrid"]
    assert search["posted_within"] == "f_TPR=r86400"

    preferences = criteria["preferences"]
    assert "Madrid" in preferences["locations"]
    assert preferences["salary"]["minimum"] == 36000
    assert preferences["salary"]["desired"] == 50000
    assert preferences["modality"] == "remote"
    assert preferences["company_size"] == [
        {"minimum": 11, "maximum": 50},
        {"minimum": 51, "maximum": 200},
    ]


def test_env_example_has_names_without_secret_values() -> None:
    lines = (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    values = dict(
        line.split("=", 1) for line in lines if line.strip() and line[0] != "#"
    )

    for name in ("GITHUB_TOKEN", "AI_API_KEY", "AI_CHAT_MODEL"):
        assert values[name] == ""
    assert "AI_BASE_URL" not in values
    assert not [name for name in values if name.startswith("ANTHROPIC")]


def test_criteria_example_has_must_mention() -> None:
    from job_helper.infrastructure.storage.criteria_file import find_criteria

    terms = find_criteria(CRITERIA_EXAMPLE).must_mention

    assert terms
    assert all(term.strip() for term in terms)


def test_env_example_has_personal_variables_without_real_values() -> None:
    lines = (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    values = {
        key: value.strip().strip('"')
        for key, _, value in (
            line.partition("=") for line in lines if "=" in line and line[0] != "#"
        )
    }
    assert values["PERSONAL_DATA_DIR"] == "datos personales"
    assert values["CV_EMAIL"] == ""
    assert values["CV_PHONE"] == ""
