"""Detalle de oferta: secciones, contacto, señales de confianza y tamaño."""

from pathlib import Path

import pytest

from job_helper.domain.job_offer import TrustSignal
from job_helper.domain.modality import Modality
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


def test_company_size_plus_sign() -> None:
    plus = extract_offer_detail("<div><span>10001+ empleados</span></div>")
    ranged = extract_offer_detail("<div><span>201-500 empleados</span></div>")

    assert plus.company_size == (10001, 10001)
    assert TrustSignal.EMPLOYEE_COUNT in plus.company_trust_signals
    assert ranged.company_size == (201, 500)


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


def test_english_headings_are_recognized() -> None:
    detail = _detail(
        "<h2>Description</h2><p>Texto</p>"
        "<h2>Meet the hiring team</h2><p>Persona Inventada</p>"
    )

    assert detail.description == "Texto"
    assert detail.hiring_contact == "Persona Inventada"


def test_linkedin_spanish_headings() -> None:
    detail = extract_offer_detail(_fixture("offer_detail_linkedin_es.html"))

    assert detail.description == (
        "Primera línea de la descripción.\nSegunda línea de la descripción."
    )
    assert detail.hiring_contact == "Ana Ficticia, Responsable de talento"


def test_linkedin_english_headings() -> None:
    detail = extract_offer_detail(_fixture("offer_detail_linkedin_en.html"))

    assert detail.description == (
        "First line of the description.\nSecond line of the description."
    )
    assert detail.hiring_contact == "Luis Inventado, Recruiter"


@pytest.mark.parametrize("heading", ["Acerca del empleo", "About the job"])
def test_description_heading_with_list_items(heading: str) -> None:
    detail = _detail(f"<h2>{heading}</h2><ul><li>Uno</li><li>Dos</li></ul>")

    assert detail.description == "Uno\nDos"


@pytest.mark.parametrize(
    "heading", ["ACERCA DEL EMPLEO", "acerca del empleo", "ABOUT THE JOB"]
)
def test_new_description_headings_ignore_case_and_accents(heading: str) -> None:
    assert _detail(f"<h2>{heading}</h2><p>Texto</p>").description == "Texto"


def test_premium_promo_heading_does_not_enter_description() -> None:
    detail = _detail(
        "<h2>Usa la IA para evaluar cómo encajarías</h2><p>Promo ficticia</p>"
        "<h2>Acerca del empleo</h2><p>Texto</p>"
    )

    assert detail.description == "Texto"


def test_unrecognized_heading_cuts_description_in_new_headings() -> None:
    detail = _detail(
        "<h2>About the job</h2><p>Dentro</p>"
        "<h2>Usa la IA para evaluar cómo encajarías</h2><p>Fuera</p>"
    )

    assert detail.description == "Dentro"


def test_similar_unrecognized_heading_is_not_a_description() -> None:
    detail = _detail("<h2>Acerca de la empresa</h2><p>Texto</p>")

    assert detail.description is None


def test_heading_decides_section_not_text_language() -> None:
    detail = _detail(
        "<h2>Acerca del empleo</h2><p>We are looking for a data analyst.</p>"
        "<h2>About the job</h2><p>Buscamos una persona analista.</p>"
    )

    assert detail.description == "We are looking for a data analyst."


def test_english_heading_with_spanish_text() -> None:
    detail = _detail("<h2>About the job</h2><p>Buscamos una persona analista.</p>")

    assert detail.description == "Buscamos una persona analista."


def test_repeated_heading_in_other_language_counts_only_first() -> None:
    detail = _detail(
        "<h2>Acerca del empleo</h2><p>Primera</p><h2>About the job</h2><p>Segunda</p>"
    )

    assert detail.description == "Primera"


def test_missing_new_headings_give_none() -> None:
    detail = _detail("<p>Texto suelto</p><h2>Más ofertas</h2><p>Otra</p>")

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


def test_open_ended_size_is_its_own_number() -> None:
    assert _detail("<p>10.001+ empleados</p>").company_size == (10001, 10001)


def test_no_size_text_gives_none() -> None:
    assert _detail("<p>Sin datos</p>").company_size is None


def test_hidden_text_is_not_used() -> None:
    detail = _detail(
        '<p hidden>Verificada 50 empleados</p><div aria-hidden="true">Consultora</div>'
    )

    assert detail.company_trust_signals == ()
    assert detail.company_size is None


def test_linkedin_fixture_modality_location_and_description() -> None:
    detail = extract_offer_detail(_fixture("offer_detail_linkedin_chips.html"))

    assert detail.modality is Modality.REMOTE
    assert detail.location == "Ciudad Inventada, Región Falsa"
    assert detail.location != "hace 3 horas"
    assert detail.description == (
        "Remote\n"
        "Descripción ficticia escrita en otro idioma de la interfaz.\n"
        "Second fictional line in English."
    )
    assert "Premium" not in (detail.description or "")
    assert detail.company_size is None
    assert detail.company_trust_signals == ()


def test_remote_line_inside_description_does_not_count() -> None:
    detail = _detail(
        "<span>Ciudad Falsa</span><span>3 solicitudes</span>"
        "<h2>Acerca del empleo</h2><ul><li>Remote</li><li>Hybrid</li></ul>"
    )

    assert detail.modality is None
    assert detail.location == "Ciudad Falsa"


def test_missing_modality_and_location_are_none() -> None:
    detail = extract_offer_detail(_fixture("offer_detail_linkedin_es.html"))

    assert detail.modality is None
    assert detail.location is None
    assert detail.description is not None


@pytest.mark.parametrize(
    ("chip", "expected"),
    [
        ("En remoto", Modality.REMOTE),
        ("Híbrido", Modality.HYBRID),
        ("Presencial", Modality.ONSITE),
        ("Remote", Modality.REMOTE),
        ("Hybrid", Modality.HYBRID),
        ("On-site", Modality.ONSITE),
    ],
)
def test_modality_chip_values(chip: str, expected: Modality) -> None:
    detail = _detail(f"<span>Ciudad Falsa</span><span>{chip}</span>")

    assert detail.modality is expected


@pytest.mark.parametrize(
    "applicants",
    [
        "12 solicitudes",
        "Más de 100 personas han hecho clic en «Solicitar»",
        "34 applicants",
        "Over 100 people clicked apply",
    ],
)
def test_location_is_line_before_applicants(applicants: str) -> None:
    detail = _detail(f"<span>Ciudad Falsa</span><span>{applicants}</span>")

    assert detail.location == "Ciudad Falsa"


def test_description_ends_at_footer() -> None:
    detail = extract_offer_detail(_fixture("offer_detail_footer_separator.html"))

    assert detail.description == (
        "Primera línea de la descripción.\nSegunda línea de la descripción."
    )


def test_location_skips_separator_line() -> None:
    detail = extract_offer_detail(_fixture("offer_detail_footer_separator.html"))

    assert detail.location == "Ciudad Inventada, Región Falsa"
    assert detail.location != "hace 3 horas"


def test_location_is_none_when_separator_comes_before_any_text() -> None:
    detail = _detail(
        "<span>·</span><span>hace 3 horas</span><span>·</span>"
        "<span>12 solicitudes</span>"
    )

    assert detail.location is None
