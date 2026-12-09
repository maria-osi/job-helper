"""ExcelOfferSource con libros `.xlsx` ficticios creados con openpyxl en `tmp_path`."""

import hashlib
from pathlib import Path
from typing import Any

import pytest
from openpyxl import Workbook

from job_helper.application.offer_source import OfferSource
from job_helper.domain.criteria import (
    CompanySize,
    Criteria,
    Exclusions,
    Limits,
    Preferences,
    Rubric,
    Rules,
    SalaryPreference,
    Search,
)
from job_helper.domain.job_offer import ListingStatus, TrustSignal
from job_helper.domain.modality import Modality
from job_helper.domain.seniority import Seniority
from job_helper.infrastructure.sources.excel_offer_source import (
    AGENCY_TERMS,
    REQUIRED_HEADERS,
    ExcelOfferSource,
)
from job_helper.infrastructure.sources.offers_file_error import OffersFileError

OFFER_HEADERS = [
    "Rango",
    "Puntos",
    "Puesto",
    "Empresa",
    "Ubicación",
    "Modalidad",
    "Funciones principales",
    "Herramientas",
    "Experiencia requerida",
    "Fuente y comprobación",
    "Enlace directo",
    "Estado de la oferta",
]
DETAIL_HEADERS = [
    "Rango",
    "Empresa",
    "Puesto",
    "Descripción detallada",
    "Requisitos y barreras",
    "Condiciones",
    "Fuente y comprobación",
    "Enlace al anuncio",
]
URL_A = "https://jobs.example.com/oferta/alfa"
URL_B = "https://jobs.example.invalid/oferta/beta"
URL_LINKEDIN = "https://www.linkedin.com/jobs/view/analista-datos-4000001/"


def make_criteria() -> Criteria:
    trust = ("verified_page",)
    return Criteria(
        searches=(
            Search(
                roles=("rol",),
                locations=("Madrid",),
                modalities=(Modality.REMOTE,),
                posted_within="r86400",
            ),
        ),
        limits=Limits(
            max_searches=3,
            max_offers_opened=30,
            max_profiles_visited=3,
            fit_threshold=70,
        ),
        preferences=Preferences(
            locations=("Madrid",),
            salary=SalaryPreference(minimum=36000, desired=50000),
            modality=Modality.REMOTE,
            desired_seniority=Seniority.MID,
            company_size=(CompanySize(minimum=11, maximum=50),),
            company_trust_signals=trust,
        ),
        exclusions=Exclusions(
            title_words=(),
            description_words=(),
            technologies=(),
            required_languages=(),
            seniority=(),
            companies=(),
            sectors=(),
            contract_types=(),
        ),
        rubric=Rubric(
            stack_fit=30,
            seniority=15,
            modality_and_location=15,
            salary=15,
            company_trust=15,
            company_size=10,
        ),
        rules=Rules(missing_salary_does_not_penalize=True, company_trust_signals=trust),
        accepted_languages=("español",),
        must_mention=(),
    )


def offer_row(url: str | None = URL_A, **values: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "Rango": 1,
        "Puntos": 99,
        "Puesto": "Analista de datos",
        "Empresa": "Acme Ficticia",
        "Ubicación": "Madrid",
        "Modalidad": "Remoto",
        "Funciones principales": "Preparar informes ficticios",
        "Herramientas": "Python, SQL",
        "Experiencia requerida": "2 años",
        "Fuente y comprobación": "Web de la empresa",
        "Enlace directo": url,
        "Estado de la oferta": "Abierta",
    }
    row.update(values)
    return row


def detail_row(url: str | None = URL_A, **values: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "Rango": 1,
        "Empresa": "Acme Ficticia",
        "Puesto": "Analista de datos",
        "Descripción detallada": "Trabajo con datos inventados",
        "Requisitos y barreras": "Nivel B2 de inglés",
        "Condiciones": "Jornada completa",
        "Fuente y comprobación": "Web de la empresa",
        "Enlace al anuncio": url,
    }
    row.update(values)
    return row


def write_link(sheet: Any, row: int, column: int, url: str | None, mode: str) -> None:
    if url is None:
        return
    cell = sheet.cell(row=row, column=column)
    if mode == "formula":
        cell.value = f'=HYPERLINK("{url}","Abrir oferta")'
    elif mode == "hyperlink":
        cell.value = "Abrir oferta"
        cell.hyperlink = url
    else:
        cell.value = url if mode == "text" else mode


def fill_sheet(
    sheet: Any,
    headers: list[str],
    rows: list[dict[str, Any]],
    link_header: str,
    *,
    header_row: int = 1,
    first_column: int = 1,
    link_mode: str = "formula",
    label: Any = str,
) -> None:
    for offset, header in enumerate(headers):
        sheet.cell(row=header_row, column=first_column + offset, value=label(header))
    for number, row in enumerate(rows, start=header_row + 1):
        for offset, header in enumerate(headers):
            column = first_column + offset
            if header == link_header:
                write_link(sheet, number, column, row[header], link_mode)
            else:
                sheet.cell(row=number, column=column, value=row[header])


def make_book(
    path: Path,
    offers: list[dict[str, Any]] | None = None,
    details: list[dict[str, Any]] | None = None,
    **options: Any,
) -> Path:
    book = Workbook()
    sheet = book.active
    sheet.title = options.get("offers_sheet", "Ofertas")
    fill_sheet(
        sheet,
        options.get("offer_headers", OFFER_HEADERS),
        [offer_row()] if offers is None else offers,
        "Enlace directo",
        **options.get("offers_layout", {}),
    )
    if options.get("with_details", True):
        detail_sheet = book.create_sheet(options.get("details_sheet", "Descripciones"))
        fill_sheet(
            detail_sheet,
            options.get("detail_headers", DETAIL_HEADERS),
            [detail_row()] if details is None else details,
            "Enlace al anuncio",
            **options.get("details_layout", {}),
        )
    book.save(path)
    return path


def collect(path: Path):
    return ExcelOfferSource(path).collect(make_criteria(), frozenset())


@pytest.fixture
def book_path(tmp_path: Path) -> Path:
    return tmp_path / "ofertas.xlsx"


def test_implements_offer_source(book_path: Path) -> None:
    assert isinstance(ExcelOfferSource(book_path), OfferSource)


def test_joins_sheets_by_url(book_path: Path) -> None:
    make_book(
        book_path,
        offers=[
            offer_row(URL_A, Rango=1, Puesto="Primera"),
            offer_row(URL_B, Rango=2, Puesto="Segunda"),
        ],
        details=[
            detail_row(URL_B, Rango=1, **{"Descripción detallada": "Texto de B"}),
            detail_row(URL_A, Rango=2, **{"Descripción detallada": "Texto de A"}),
        ],
    )
    result = collect(book_path)
    by_title = {offer.title: offer for offer in result.offers}
    assert set(by_title) == {"Primera", "Segunda"}
    assert "Texto de A" in by_title["Primera"].description
    assert "Texto de B" in by_title["Segunda"].description
    assert result.skipped == 0
    assert by_title["Primera"].source == "jobs.example.com"
    assert by_title["Primera"].external_id == URL_A
    assert by_title["Primera"].url == URL_A


def test_linkedin_url_gets_numeric_identity(book_path: Path) -> None:
    make_book(book_path, offers=[offer_row(URL_LINKEDIN)], details=[])
    (offer,) = collect(book_path).offers
    assert (offer.source, offer.external_id) == ("linkedin", "4000001")


def test_description_joins_labelled_parts_with_newline(book_path: Path) -> None:
    make_book(book_path)
    (offer,) = collect(book_path).offers
    assert offer.description == "\n".join(
        [
            "Descripción detallada: Trabajo con datos inventados",
            "Requisitos y barreras: Nivel B2 de inglés",
            "Condiciones: Jornada completa",
            "Herramientas: Python, SQL",
            "Experiencia requerida: 2 años",
        ]
    )
    assert offer.note is None
    assert offer.location == "Madrid"


def test_url_from_hyperlink_formula(book_path: Path) -> None:
    make_book(
        book_path,
        offers_layout={"link_mode": "formula"},
        details_layout={"link_mode": "formula"},
    )
    (offer,) = collect(book_path).offers
    assert offer.url == URL_A
    assert "Trabajo con datos inventados" in offer.description


def test_url_from_cell_hyperlink(book_path: Path) -> None:
    make_book(
        book_path,
        offers_layout={"link_mode": "hyperlink"},
        details_layout={"link_mode": "hyperlink"},
    )
    result = collect(book_path)
    (offer,) = result.offers
    assert offer.url == URL_A
    assert "Trabajo con datos inventados" in offer.description


def test_plain_text_link_counts_as_without_url(book_path: Path) -> None:
    make_book(book_path, offers_layout={"link_mode": "text"}, details=[])
    result = collect(book_path)
    assert result.offers == ()
    assert result.skipped == 1


def test_headers_found_by_name(book_path: Path) -> None:
    shuffled = list(reversed(OFFER_HEADERS))
    shuffled_details = [*DETAIL_HEADERS[4:], *DETAIL_HEADERS[:4]]
    make_book(
        book_path,
        offer_headers=shuffled,
        detail_headers=shuffled_details,
        offers_layout={"header_row": 9, "first_column": 2},
        details_layout={"header_row": 7},
    )
    (offer,) = collect(book_path).offers
    assert offer.title == "Analista de datos"
    assert offer.company == "Acme Ficticia"
    assert offer.url == URL_A
    assert offer.listing_status is ListingStatus.OPEN
    assert "Trabajo con datos inventados" in offer.description


def test_headers_ignore_case_accents_and_spaces(book_path: Path) -> None:
    def no_accent_lower(header: str) -> str:
        return f" {header.lower().replace('ó', 'o').replace('é', 'e')} "

    make_book(
        book_path,
        offers_layout={"label": no_accent_lower},
        details_layout={"label": str.upper},
    )
    (offer,) = collect(book_path).offers
    assert offer.location == "Madrid"
    assert "Trabajo con datos inventados" in offer.description


def test_sheet_names_ignore_case(book_path: Path) -> None:
    make_book(book_path, offers_sheet="OFERTAS", details_sheet="descripciones")
    assert len(collect(book_path).offers) == 1


def test_missing_header_is_explicit_error(book_path: Path) -> None:
    headers = [h for h in OFFER_HEADERS if h != "Herramientas"]
    row = offer_row(Empresa="Secreta Ficticia SL", Puesto="Puesto confidencial")
    make_book(book_path, offer_headers=headers, offers=[row])
    with pytest.raises(OffersFileError) as caught:
        collect(book_path)
    error = caught.value
    assert error.reason == "header_missing"
    assert error.sheet == "Ofertas"
    assert error.header == "Herramientas"
    text = str(error)
    assert "Herramientas" in text
    assert "Ofertas" in text
    for cell in ("Secreta Ficticia SL", "Puesto confidencial", URL_A, "Madrid"):
        assert cell not in text
    assert str(book_path) not in text
    assert book_path.name not in text


def test_missing_header_in_details_names_that_sheet(book_path: Path) -> None:
    headers = [h for h in DETAIL_HEADERS if h != "Condiciones"]
    make_book(book_path, detail_headers=headers)
    with pytest.raises(OffersFileError) as caught:
        collect(book_path)
    assert (caught.value.reason, caught.value.sheet, caught.value.header) == (
        "header_missing",
        "Descripciones",
        "Condiciones",
    )


@pytest.mark.parametrize("missing", ["Ofertas", "Descripciones"])
def test_missing_sheet_names_the_sheet(book_path: Path, missing: str) -> None:
    if missing == "Ofertas":
        make_book(book_path, offers_sheet="Otra hoja")
    else:
        make_book(book_path, with_details=False)
    with pytest.raises(OffersFileError) as caught:
        collect(book_path)
    assert caught.value.reason == "sheet_missing"
    assert caught.value.sheet == missing
    assert missing in str(caught.value)


def test_file_not_found(tmp_path: Path) -> None:
    with pytest.raises(OffersFileError) as caught:
        collect(tmp_path / "no_existe.xlsx")
    assert caught.value.reason == "file_not_found"
    assert "no_existe" not in str(caught.value)


def test_file_unreadable(tmp_path: Path) -> None:
    path = tmp_path / "roto.xlsx"
    path.write_bytes(b"esto no es un libro de Excel")
    with pytest.raises(OffersFileError) as caught:
        collect(path)
    assert caught.value.reason == "file_unreadable"
    assert "esto no es" not in str(caught.value)


def test_ignores_lock_file(tmp_path: Path) -> None:
    missing = tmp_path / "~$Ofertas_AI.xlsx"
    with pytest.raises(OffersFileError) as caught:
        collect(missing)
    assert caught.value.reason == "lock_file"


def test_lock_file_is_never_opened_even_if_it_exists(tmp_path: Path) -> None:
    lock = tmp_path / "~$Ofertas_AI.xlsx"
    make_book(lock)
    with pytest.raises(OffersFileError) as caught:
        collect(lock)
    assert caught.value.reason == "lock_file"


def test_reading_does_not_write_the_book(book_path: Path) -> None:
    make_book(book_path, offers_layout={"link_mode": "hyperlink"})
    before = hashlib.sha256(book_path.read_bytes()).hexdigest()
    mtime = book_path.stat().st_mtime_ns
    siblings = sorted(p.name for p in book_path.parent.iterdir())
    collect(book_path)
    assert hashlib.sha256(book_path.read_bytes()).hexdigest() == before
    assert book_path.stat().st_mtime_ns == mtime
    assert sorted(p.name for p in book_path.parent.iterdir()) == siblings


def test_reads_book_while_a_lock_file_sits_next_to_it(book_path: Path) -> None:
    make_book(book_path)
    (book_path.parent / f"~${book_path.name}").write_bytes(b"\x00bloqueo")
    assert len(collect(book_path).offers) == 1


def test_mixed_spanish_russian_text(book_path: Path) -> None:
    make_book(
        book_path,
        offers=[
            offer_row(
                Puesto="Аналитик данных / Analista",
                Herramientas="Python, Excel, аналитика",
                **{"Funciones principales": "Построение отчётов"},
            )
        ],
        details=[
            detail_row(
                **{
                    "Descripción detallada": "Trabajo híbrido. Работа с данными.",
                    "Requisitos y barreras": "Испанский B2, inglés B2",
                }
            )
        ],
    )
    (offer,) = collect(book_path).offers
    assert offer.title == "Аналитик данных / Analista"
    assert "Работа с данными" in offer.description
    assert "Испанский B2" in offer.description


def test_offer_without_description_gets_note(book_path: Path) -> None:
    make_book(book_path, details=[])
    (offer,) = collect(book_path).offers
    assert offer.note == "sin descripción detallada"
    assert offer.description == "\n".join(
        [
            "Herramientas: Python, SQL",
            "Experiencia requerida: 2 años",
            "Funciones principales: Preparar informes ficticios",
        ]
    )


def test_empty_detail_row_also_gets_note(book_path: Path) -> None:
    blank = detail_row(
        **{
            "Descripción detallada": None,
            "Requisitos y barreras": None,
            "Condiciones": None,
        }
    )
    make_book(book_path, details=[blank])
    (offer,) = collect(book_path).offers
    assert offer.note == "sin descripción detallada"
    assert "Funciones principales: Preparar informes ficticios" in offer.description


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Abierta", ListingStatus.OPEN),
        ("  por VERIFICAR ", ListingStatus.TO_VERIFY),
        ("Cerrada", ListingStatus.CLOSED),
        ("Pausada", None),
        ("", None),
        (None, None),
    ],
)
def test_listing_status(book_path: Path, text: str | None, expected: Any) -> None:
    make_book(book_path, offers=[offer_row(**{"Estado de la oferta": text})])
    (offer,) = collect(book_path).offers
    assert offer.listing_status is expected


def test_unknown_status_offer_is_not_dropped(book_path: Path) -> None:
    make_book(book_path, offers=[offer_row(**{"Estado de la oferta": "Rara"})])
    result = collect(book_path)
    assert len(result.offers) == 1
    assert result.skipped == 0


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Remoto", Modality.REMOTE),
        ("100% remote", Modality.REMOTE),
        ("Presencial en Madrid", Modality.ONSITE),
        ("Híbrido (2 días)", Modality.HYBRID),
        ("Remoto / Híbrido", Modality.HYBRID),
        ("Presencial o remoto", Modality.ONSITE),
        ("A convenir", Modality.UNKNOWN),
        (None, Modality.UNKNOWN),
    ],
)
def test_modality_from_free_text(
    book_path: Path, text: str | None, expected: Modality
) -> None:
    make_book(book_path, offers=[offer_row(Modalidad=text)])
    (offer,) = collect(book_path).offers
    assert offer.modality is expected


@pytest.mark.parametrize("term", AGENCY_TERMS)
def test_agency_signal_from_source_check(book_path: Path, term: str) -> None:
    make_book(
        book_path,
        offers=[offer_row(**{"Fuente y comprobación": f"Publicada por una {term}"})],
    )
    (offer,) = collect(book_path).offers
    assert offer.company_trust_signals == (
        TrustSignal.RECRUITMENT_AGENCY_OR_CONSULTANCY,
    )


def test_no_agency_signal_for_direct_source(book_path: Path) -> None:
    make_book(book_path)
    (offer,) = collect(book_path).offers
    assert offer.company_trust_signals == ()


def test_first_row_wins_for_duplicate_canonical_url(book_path: Path) -> None:
    make_book(
        book_path,
        offers=[
            offer_row(URL_A, Puesto="Primera"),
            offer_row(
                f"{URL_A}/?utm=x#frag".replace("example.com", "EXAMPLE.com"),
                Puesto="Repetida",
            ),
            offer_row(URL_B, Puesto="Otra"),
        ],
        details=[],
    )
    result = collect(book_path)
    assert [offer.title for offer in result.offers] == ["Primera", "Otra"]
    assert result.skipped == 0


def test_description_url_missing_in_offers_is_ignored(book_path: Path) -> None:
    make_book(
        book_path,
        details=[
            detail_row(URL_A),
            detail_row(URL_B, **{"Descripción detallada": "Huérfana"}),
        ],
    )
    result = collect(book_path)
    assert len(result.offers) == 1
    assert "Huérfana" not in result.offers[0].description
    assert result.skipped == 0


def test_rows_without_url_are_skipped_and_counted(book_path: Path) -> None:
    make_book(
        book_path,
        offers=[
            offer_row(URL_A),
            offer_row(None, Puesto="Sin enlace"),
            offer_row(
                None,
                Puesto=None,
                Empresa=None,
                **{"Estado de la oferta": None, "Herramientas": None},
            ),
            offer_row(URL_B),
        ],
        details=[],
    )
    result = collect(book_path)
    assert [offer.url for offer in result.offers] == [URL_A, URL_B]
    assert result.skipped == 2


def test_trailing_empty_rows_are_not_counted(book_path: Path) -> None:
    make_book(
        book_path,
        offers=[
            offer_row(URL_A),
            {header: None for header in OFFER_HEADERS},
            {header: None for header in OFFER_HEADERS},
        ],
        details=[],
    )
    result = collect(book_path)
    assert len(result.offers) == 1
    assert result.skipped == 0


def test_duplicate_url_does_not_count_as_skipped(book_path: Path) -> None:
    make_book(book_path, offers=[offer_row(URL_A), offer_row(URL_A)], details=[])
    result = collect(book_path)
    assert len(result.offers) == 1
    assert result.skipped == 0


def test_seen_ids_are_not_filtered_here(book_path: Path) -> None:
    make_book(book_path)
    result = ExcelOfferSource(book_path).collect(make_criteria(), frozenset({URL_A}))
    assert len(result.offers) == 1


def test_points_column_is_not_read(book_path: Path) -> None:
    make_book(
        book_path,
        offers=[offer_row(Puntos="PUNTOS-DEL-OTRO-AGENTE-777")],
    )
    (offer,) = collect(book_path).offers
    assert "PUNTOS-DEL-OTRO-AGENTE-777" not in repr(offer)
    assert "Puntos" not in REQUIRED_HEADERS["Ofertas"]


def test_points_column_may_be_absent(book_path: Path) -> None:
    headers = [h for h in OFFER_HEADERS if h != "Puntos"]
    make_book(book_path, offer_headers=headers)
    assert len(collect(book_path).offers) == 1


def test_budget_comes_from_criteria_limits(book_path: Path) -> None:
    make_book(book_path)
    result = collect(book_path)
    assert result.budget is not None
