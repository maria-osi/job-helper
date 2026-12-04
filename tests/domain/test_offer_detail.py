"""Detalle de oferta: secciones, contacto, señales de confianza y tamaño."""

from pathlib import Path

import pytest

from job_helper.domain.job_offer import TrustSignal
from job_helper.domain.offer_detail import OfferDetail, extract_offer_detail

FIXTURES = Path(__file__).parent.parent / "fixtures"


def _fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def _detail(body: str) -> OfferDetail:
    return extract_offer_detail(f"<html><body>{body}</body></html>")


def test_fixture_with_description_and_contact() -> None:
    detail = extract_offer_detail(_fixture("offer_detail.html"))

    assert detail.description == (
        "Primera línea de la descripción.\nSegunda línea de la descripción."
    )
    assert detail.hiring_contact == (
        "Ana Ficticia, Responsable de talento, Luis Inventado, Reclutador"
    )


def test_fixture_without_hiring_team() -> None:
    detail = extract_offer_detail(_fixture("offer_detail_no_team.html"))

    assert detail.description == "Solo hay descripción."
    assert detail.hiring_contact is None


def test_fixture_without_headings() -> None:
    detail = extract_offer_detail(_fixture("offer_detail_no_heading.html"))

    assert detail.description is None
    assert detail.hiring_contact is None


def test_fixture_signals_and_size_come_from_outside_text() -> None:
    detail = extract_offer_detail(_fixture("offer_detail.html"))

    assert detail.company_trust_signals == (
        TrustSignal.VERIFIED_PAGE,
        TrustSignal.EMPLOYEE_COUNT,
        TrustSignal.COMPANY_AGE,
    )
    assert detail.company_size == (201, 500)


def test_empty_html_gives_empty_detail() -> None:
    assert extract_offer_detail("") == OfferDetail()


def test_section_without_lines_is_none() -> None:
    detail = _detail("<h2>Descripción</h2><h2>Conoce al equipo de contratación</h2>")

    assert detail.description is None
    assert detail.hiring_contact is None


def test_section_with_only_blank_lines_is_none() -> None:
    detail = _detail("<h2>Descripción</h2><p>   </p><p></p>")

    assert detail.description is None


@pytest.mark.parametrize("tag", ["h1", "h2", "h3", "h4", "h5", "h6"])
def test_any_heading_level_is_recognized(tag: str) -> None:
    detail = _detail(f"<{tag}>Descripción</{tag}><p>Texto</p>")

    assert detail.description == "Texto"


def test_heading_with_nested_elements() -> None:
    detail = _detail("<h3><span>Descripción</span></h3><p>Texto</p>")

    assert detail.description == "Texto"


@pytest.mark.parametrize(
    "text", ["DESCRIPCIÓN", "descripcion", "Descripcion", "  Descripción  "]
)
def test_heading_ignores_case_and_accents(text: str) -> None:
    detail = _detail(f"<h2>{text}</h2><p>Texto</p>")

    assert detail.description == "Texto"


def test_contact_heading_ignores_case_and_accents() -> None:
    detail = _detail(
        "<h2>CONOCE AL EQUIPO DE CONTRATACION</h2><p>Persona Inventada</p>"
    )

    assert detail.hiring_contact == "Persona Inventada"


def test_english_heading_is_not_recognized() -> None:
    detail = _detail(
        "<h2>Description</h2><p>Texto</p>"
        "<h2>Meet the hiring team</h2><p>Persona Inventada</p>"
    )

    assert detail.description is None
    assert detail.hiring_contact is None


def test_non_heading_element_with_heading_text_is_not_a_heading() -> None:
    detail = _detail("<p>Descripción</p><p>Texto</p>")

    assert detail.description is None


def test_section_ends_at_next_heading() -> None:
    detail = _detail(
        "<h2>Descripción</h2><p>Dentro</p><h2>Otra</h2><p>Fuera</p>"
        "<h2>Conoce al equipo de contratación</h2><p>Contacto</p>"
    )

    assert detail.description == "Dentro"
    assert detail.hiring_contact == "Contacto"


def test_description_lines_are_trimmed_and_joined_with_newline() -> None:
    detail = _detail("<h2>Descripción</h2><p>  uno  </p><p></p><p>dos</p>")

    assert detail.description == "uno\ndos"


def test_contact_lines_are_joined_with_comma_and_space() -> None:
    detail = _detail(
        "<h2>Conoce al equipo de contratación</h2><p>Uno Inventado</p>"
        "<p>Cargo ficticio</p>"
    )

    assert detail.hiring_contact == "Uno Inventado, Cargo ficticio"


def test_repeated_recognized_heading_counts_only_first_time() -> None:
    detail = _detail(
        "<h2>Descripción</h2><p>Primera</p><h2>Descripción</h2><p>Segunda</p>"
    )

    assert detail.description == "Primera"


def test_unrecognized_heading_cuts_section_and_its_content_is_outside() -> None:
    detail = _detail(
        "<h2>Descripción</h2><p>Dentro</p>"
        "<h2>Sobre la empresa</h2><p>Empresa verificada</p>"
    )

    assert detail.description == "Dentro"
    assert detail.company_trust_signals == (TrustSignal.VERIFIED_PAGE,)


def test_text_before_first_heading_is_outside() -> None:
    detail = _detail("<p>Página verificada</p><h2>Descripción</h2><p>Texto</p>")

    assert detail.company_trust_signals == (TrustSignal.VERIFIED_PAGE,)
    assert detail.description == "Texto"


@pytest.mark.parametrize(
    ("text", "signal"),
    [
        ("Verificada", TrustSignal.VERIFIED_PAGE),
        ("VERIFIED", TrustSignal.VERIFIED_PAGE),
        ("15 empleados", TrustSignal.EMPLOYEE_COUNT),
        ("Fundada en 2005", TrustSignal.COMPANY_AGE),
        ("fundada EN 1990", TrustSignal.COMPANY_AGE),
        ("Agencia de selección", TrustSignal.RECRUITMENT_AGENCY_OR_CONSULTANCY),
        ("Consultora", TrustSignal.RECRUITMENT_AGENCY_OR_CONSULTANCY),
        ("Republicada", TrustSignal.REPOST),
        ("Reposted", TrustSignal.REPOST),
    ],
)
def test_each_trust_signal_is_detected(text: str, signal: TrustSignal) -> None:
    assert _detail(f"<p>{text}</p>").company_trust_signals == (signal,)


@pytest.mark.parametrize(
    "text",
    ["noverificada", "unverified", "consultoras", "republicadas", "empleados 15"],
)
def test_trust_signal_requires_whole_word(text: str) -> None:
    assert _detail(f"<p>{text}</p>").company_trust_signals == ()


def test_trust_signals_follow_enum_order() -> None:
    detail = _detail(
        "<p>Republicada</p><p>Consultora</p><p>Fundada en 2001</p>"
        "<p>30 empleados</p><p>Verificada</p>"
    )

    assert detail.company_trust_signals == (
        TrustSignal.VERIFIED_PAGE,
        TrustSignal.EMPLOYEE_COUNT,
        TrustSignal.COMPANY_AGE,
        TrustSignal.RECRUITMENT_AGENCY_OR_CONSULTANCY,
        TrustSignal.REPOST,
    )


def test_signals_ignore_description_and_contact_sections() -> None:
    detail = _detail(
        "<h2>Descripción</h2><p>Empresa verificada y consultora</p>"
        "<h2>Conoce al equipo de contratación</h2><p>Republicada, 50 empleados</p>"
    )

    assert detail.company_trust_signals == ()
    assert detail.company_size is None


def test_size_single_number() -> None:
    assert _detail("<p>50 empleados</p>").company_size == (50, 50)


@pytest.mark.parametrize("dash", ["-", "–", "—", "‐", "‑", "―"])
def test_size_range_with_ascii_and_unicode_dashes(dash: str) -> None:
    detail = _detail(f"<p>11{dash}50 empleados</p>")

    assert detail.company_size == (11, 50)


def test_size_range_with_spaces_around_dash() -> None:
    assert _detail("<p>11 – 50 empleados</p>").company_size == (11, 50)


def test_size_range_also_triggers_employee_count() -> None:
    detail = _detail("<p>51-200 empleados</p>")

    assert detail.company_trust_signals == (TrustSignal.EMPLOYEE_COUNT,)


def test_size_with_thousands_separator() -> None:
    assert _detail("<p>1.001-5.000 empleados</p>").company_size == (1001, 5000)
    assert _detail("<p>2.500 empleados</p>").company_size == (2500, 2500)


def test_open_ended_size_is_none() -> None:
    assert _detail("<p>10.001+ empleados</p>").company_size is None


def test_no_size_text_gives_none() -> None:
    assert _detail("<p>Sin datos</p>").company_size is None


def test_hidden_text_is_not_used() -> None:
    detail = _detail(
        '<p hidden>Verificada 50 empleados</p><div aria-hidden="true">Consultora</div>'
    )

    assert detail.company_trust_signals == ()
    assert detail.company_size is None
