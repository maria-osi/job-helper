"""Fuente de ofertas: el libro de Excel que deja otro agente."""

import re
from collections.abc import Iterator
from pathlib import Path
from zipfile import BadZipFile

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException
from openpyxl.worksheet.worksheet import Worksheet

from job_helper.application.offer_source import CollectionResult
from job_helper.domain.criteria import Criteria
from job_helper.domain.job_offer import JobOffer, ListingStatus, TrustSignal
from job_helper.domain.modality import MODALITY_TEXTS, Modality
from job_helper.domain.offer_identity import identify_offer
from job_helper.domain.text_match import contains_term, normalize
from job_helper.domain.volume_budget import cap_limits, volume_budget

from .offers_file_error import OffersFileError

OFFERS_SHEET = "Ofertas"
DESCRIPTIONS_SHEET = "Descripciones"

TITLE = "Puesto"
COMPANY = "Empresa"
LOCATION = "Ubicación"
MODALITY = "Modalidad"
FUNCTIONS = "Funciones principales"
TOOLS = "Herramientas"
EXPERIENCE = "Experiencia requerida"
SOURCE_CHECK = "Fuente y comprobación"
OFFER_LINK = "Enlace directo"
LISTING_STATUS = "Estado de la oferta"
DETAILED_DESCRIPTION = "Descripción detallada"
REQUIREMENTS = "Requisitos y barreras"
CONDITIONS = "Condiciones"
DESCRIPTION_LINK = "Enlace al anuncio"

REQUIRED_HEADERS: dict[str, tuple[str, ...]] = {
    OFFERS_SHEET: (
        TITLE,
        COMPANY,
        LOCATION,
        MODALITY,
        FUNCTIONS,
        TOOLS,
        EXPERIENCE,
        SOURCE_CHECK,
        OFFER_LINK,
        LISTING_STATUS,
    ),
    DESCRIPTIONS_SHEET: (
        DETAILED_DESCRIPTION,
        REQUIREMENTS,
        CONDITIONS,
        DESCRIPTION_LINK,
    ),
}
"""Cabeceras obligatorias de cada hoja: la única copia de la estructura del fichero."""

HEADER_SEARCH_ROWS = 30
LISTING_STATUS_TEXTS: dict[str, ListingStatus] = {
    "abierta": ListingStatus.OPEN,
    "por verificar": ListingStatus.TO_VERIFY,
    "cerrada": ListingStatus.CLOSED,
}
AGENCY_TERMS = (
    "consultora",
    "consultoría",
    "agencia",
    "consultancy",
    "agency",
    "headhunter",
)
MODALITY_PRIORITY = (Modality.HYBRID, Modality.ONSITE, Modality.REMOTE)
"""Con varias modalidades en el texto gana la primera: «remoto/híbrido» es híbrida."""
NO_DESCRIPTION_NOTE = "sin descripción detallada"
LOCK_FILE_PREFIX = "~$"

_HYPERLINK_FORMULA = re.compile(r'^\s*=\s*HYPERLINK\(\s*"([^"]*)"', re.IGNORECASE)

Row = dict[str, str]


class ExcelOfferSource:
    """Lee las ofertas de `Ofertas_AI.xlsx` y une las dos hojas por la URL.

    Solo lee: no escribe en el libro, que puede estar abierto en Excel. Las
    columnas se localizan por el nombre de su cabecera. Devuelve todas las
    ofertas del libro; quitar las ya conocidas es cosa del caso de uso.
    """

    def __init__(self, path: Path | str) -> None:
        self._path = Path(path)

    def collect(self, criteria: Criteria, seen_ids: frozenset[str]) -> CollectionResult:
        """Recoge las ofertas del libro; `seen_ids` no se usa aquí."""
        sheets = self._read_sheets()
        offer_rows = sheets[OFFERS_SHEET]
        keyed = list(_by_url(offer_rows, OFFER_LINK))
        details: dict[str, Row] = {}
        for key, row in _by_url(sheets[DESCRIPTIONS_SHEET], DESCRIPTION_LINK):
            details.setdefault(key, row)
        offers: dict[str, JobOffer] = {}
        for key, row in keyed:
            if key not in offers:
                offers[key] = _build_offer(row, details.get(key))
        return CollectionResult(
            offers=tuple(offers.values()),
            budget=volume_budget(cap_limits(criteria.limits)),
            skipped=len(offer_rows) - len(keyed),
        )

    def _read_sheets(self) -> dict[str, list[Row]]:
        if self._path.name.startswith(LOCK_FILE_PREFIX):
            raise OffersFileError("lock_file")
        try:
            workbook = load_workbook(self._path, read_only=False)
        except FileNotFoundError:
            raise OffersFileError("file_not_found") from None
        except (OSError, BadZipFile, InvalidFileException, KeyError, ValueError):
            raise OffersFileError("file_unreadable") from None
        try:
            return {
                name: _read_sheet(workbook, name, headers)
                for name, headers in REQUIRED_HEADERS.items()
            }
        finally:
            workbook.close()


def _read_sheet(workbook, name: str, headers: tuple[str, ...]) -> list[Row]:
    """Filas de la hoja bajo su cabecera, sin las vacías del final."""
    sheet = next(
        (
            workbook[title]
            for title in workbook.sheetnames
            if normalize(title).strip() == normalize(name)
        ),
        None,
    )
    if sheet is None:
        raise OffersFileError("sheet_missing", sheet=name)
    header_row, columns = _find_header(sheet, name, headers)
    rows = [
        _read_row(sheet, number, columns)
        for number in range(header_row + 1, sheet.max_row + 1)
    ]
    while rows and not any(rows[-1].values()):
        rows.pop()
    return rows


def _find_header(
    sheet: Worksheet, name: str, headers: tuple[str, ...]
) -> tuple[int, dict[str, int]]:
    """Busca la primera fila que trae todas las cabeceras, sin mayúsculas ni tildes."""
    wanted = {normalize(header): header for header in headers}
    best: dict[str, int] = {}
    for row in sheet.iter_rows(min_row=1, max_row=HEADER_SEARCH_ROWS):
        found: dict[str, int] = {}
        for cell in row:
            if isinstance(cell.value, str):
                label = wanted.get(normalize(cell.value).strip())
                if label is not None:
                    found.setdefault(label, cell.column)
        if len(found) == len(wanted):
            return row[0].row, found
        if len(found) > len(best):
            best = found
    missing = next(header for header in headers if header not in best)
    raise OffersFileError("header_missing", sheet=name, header=missing)


def _read_row(sheet: Worksheet, number: int, columns: dict[str, int]) -> Row:
    row: Row = {}
    for header, column in columns.items():
        cell = sheet.cell(row=number, column=column)
        value = cell.value
        if value is None:
            row[header] = ""
        elif isinstance(value, str):
            row[header] = value.strip()
        else:
            row[header] = str(value)
        if header in (OFFER_LINK, DESCRIPTION_LINK):
            row[header] = _link_url(value, cell.hyperlink)
    return row


def _link_url(value: object, hyperlink) -> str:
    """URL de la celda de enlace: la de la fórmula `HYPERLINK` o su hipervínculo."""
    if isinstance(value, str):
        match = _HYPERLINK_FORMULA.match(value)
        if match:
            return match.group(1).strip()
    target = getattr(hyperlink, "target", None)
    return target.strip() if isinstance(target, str) else ""


def _by_url(rows: list[Row], link_header: str) -> Iterator[tuple[str, Row]]:
    """Filas con URL legible, con su identificador canónico."""
    for row in rows:
        url = row.get(link_header, "")
        if url:
            yield identify_offer(url).external_id, row


def _build_offer(row: Row, detail: Row | None) -> JobOffer:
    url = row[OFFER_LINK]
    identity = identify_offer(url)
    description_parts = (
        []
        if detail is None
        else [
            (DETAILED_DESCRIPTION, detail[DETAILED_DESCRIPTION]),
            (REQUIREMENTS, detail[REQUIREMENTS]),
            (CONDITIONS, detail[CONDITIONS]),
        ]
    )
    has_detail = any(text for _, text in description_parts)
    if not has_detail:
        description_parts = []
    description_parts += [(TOOLS, row[TOOLS]), (EXPERIENCE, row[EXPERIENCE])]
    if not has_detail:
        description_parts.append((FUNCTIONS, row[FUNCTIONS]))
    description = "\n".join(
        f"{label}: {text}" for label, text in description_parts if text
    )
    agency = any(contains_term(row[SOURCE_CHECK], term) for term in AGENCY_TERMS)
    return JobOffer(
        external_id=identity.external_id,
        source=identity.source,
        title=row[TITLE],
        company=row[COMPANY],
        modality=_find_modality(row[MODALITY]),
        url=url,
        location=row[LOCATION] or None,
        description=description or None,
        company_trust_signals=(
            (TrustSignal.RECRUITMENT_AGENCY_OR_CONSULTANCY,) if agency else ()
        ),
        listing_status=LISTING_STATUS_TEXTS.get(normalize(row[LISTING_STATUS]).strip()),
        note=None if has_detail else NO_DESCRIPTION_NOTE,
    )


def _find_modality(text: str) -> Modality:
    """Modalidad que nombra el texto libre de la celda; sin ninguna, desconocida."""
    for modality in MODALITY_PRIORITY:
        if any(contains_term(text, known) for known in MODALITY_TEXTS[modality]):
            return modality
    return Modality.UNKNOWN
