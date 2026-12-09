"""Catálogo local de ofertas puntuadas en un SQLite de `data/`."""

import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from job_helper.application.offer_catalog import OfferCatalog, OfferCatalogError
from job_helper.domain.cataloged_offer import CatalogedOffer
from job_helper.domain.job_offer import AnnualSalary
from job_helper.domain.modality import Modality
from job_helper.domain.scoring import Subscores
from job_helper.domain.skill_coverage import Coverage, SkillCoverage

CATALOG_FILE_NAME = "offer-catalog.sqlite"
_CATALOG_ERROR = "No se pudo usar el catálogo de ofertas."

# La columna `linkedin_id` guarda el `external_id` de la oferta; se conserva el
# nombre para no migrar catálogos ya creados.
_CREATE = """
CREATE TABLE IF NOT EXISTS offers (
    linkedin_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    company TEXT NOT NULL,
    url TEXT NOT NULL,
    modality TEXT NOT NULL,
    salary_min INTEGER,
    salary_max INTEGER,
    has_salary INTEGER NOT NULL,
    description TEXT,
    stack_fit INTEGER NOT NULL,
    seniority INTEGER NOT NULL,
    modality_and_location INTEGER NOT NULL,
    salary INTEGER NOT NULL,
    company_trust INTEGER NOT NULL,
    company_size INTEGER NOT NULL,
    total INTEGER NOT NULL,
    saved_at TEXT NOT NULL,
    technologies TEXT NOT NULL DEFAULT '[]',
    skill_coverage TEXT NOT NULL DEFAULT '[]'
)
"""

_UPSERT = """
INSERT OR REPLACE INTO offers (
    linkedin_id, title, company, url, modality, salary_min, salary_max,
    has_salary, description, stack_fit, seniority, modality_and_location,
    salary, company_trust, company_size, total, saved_at, technologies, skill_coverage
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_SELECT = """
SELECT linkedin_id, title, company, url, modality, salary_min, salary_max,
    has_salary, description, stack_fit, seniority, modality_and_location,
    salary, company_trust, company_size, total, saved_at,
    {technologies}, {skill_coverage}
FROM offers
"""

_ADD_TECHNOLOGIES = (
    "ALTER TABLE offers ADD COLUMN technologies TEXT NOT NULL DEFAULT '[]'"
)


_ADD_SKILL_COVERAGE = (
    "ALTER TABLE offers ADD COLUMN skill_coverage TEXT NOT NULL DEFAULT '[]'"
)


def _has_column(conn: sqlite3.Connection, name: str) -> bool:
    columns = conn.execute("PRAGMA table_info(offers)").fetchall()
    return any(column[1] == name for column in columns)


def _to_text(moment: datetime) -> str:
    if moment.tzinfo is not None:
        moment = moment.astimezone(UTC)
    return moment.isoformat(timespec="microseconds")


class SqliteOfferCatalog(OfferCatalog):
    """Guarda las ofertas en `data/offer-catalog.sqlite`.

    Crea el fichero al guardar, no al leer ni al suprimir. Todo fallo del
    almacén sale como `OfferCatalogError` con un mensaje fijo y sin causa.
    """

    def __init__(self, data_dir: Path = Path("data")) -> None:
        self._path = data_dir / CATALOG_FILE_NAME

    def save(self, offer: CatalogedOffer) -> None:
        salary = offer.salary
        row = (
            offer.external_id,
            offer.title,
            offer.company,
            offer.url,
            offer.modality.value,
            salary.minimum if salary else None,
            salary.maximum if salary else None,
            1 if salary else 0,
            offer.description,
            offer.subscores.stack_fit,
            offer.subscores.seniority,
            offer.subscores.modality_and_location,
            offer.subscores.salary,
            offer.subscores.company_trust,
            offer.subscores.company_size,
            offer.total,
            _to_text(offer.saved_at),
            json.dumps(list(offer.technologies), ensure_ascii=False),
            json.dumps(
                [
                    {
                        "skill": s.skill,
                        "coverage": s.coverage.value,
                        "required": s.required,
                    }
                    for s in offer.skills
                ],
                ensure_ascii=False,
            ),
        )
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(self._path)) as conn, conn:
                conn.execute(_CREATE)
                if not _has_column(conn, "technologies"):
                    conn.execute(_ADD_TECHNOLOGIES)
                if not _has_column(conn, "skill_coverage"):
                    conn.execute(_ADD_SKILL_COVERAGE)
                conn.execute(_UPSERT, row)
        except (sqlite3.Error, OSError):
            raise OfferCatalogError(_CATALOG_ERROR) from None

    def list_offers(self) -> tuple[CatalogedOffer, ...]:
        if not self._path.exists():
            return ()
        try:
            with closing(self._connect_existing()) as conn:
                columns = {
                    name: name if _has_column(conn, name) else "'[]'"
                    for name in ("technologies", "skill_coverage")
                }
                rows = conn.execute(_SELECT.format(**columns)).fetchall()
            return tuple(self._to_offer(row) for row in rows)
        except (sqlite3.Error, OSError, ValueError, TypeError):
            raise OfferCatalogError(_CATALOG_ERROR) from None

    def suppress_before(self, cutoff: datetime) -> int:
        if not self._path.exists():
            return 0
        try:
            with closing(self._connect_existing()) as conn, conn:
                cursor = conn.execute(
                    "DELETE FROM offers WHERE saved_at < ?", (_to_text(cutoff),)
                )
                return cursor.rowcount
        except (sqlite3.Error, OSError):
            raise OfferCatalogError(_CATALOG_ERROR) from None

    def _connect_existing(self) -> sqlite3.Connection:
        uri = f"{self._path.resolve().as_uri()}?mode=rw"
        return sqlite3.connect(uri, uri=True)

    @staticmethod
    def _to_offer(row: tuple) -> CatalogedOffer:
        salary = AnnualSalary(minimum=row[5], maximum=row[6]) if row[7] else None
        return CatalogedOffer(
            external_id=row[0],
            title=row[1],
            company=row[2],
            url=row[3],
            modality=Modality(row[4]),
            salary=salary,
            description=row[8],
            subscores=Subscores(
                stack_fit=row[9],
                seniority=row[10],
                modality_and_location=row[11],
                salary=row[12],
                company_trust=row[13],
                company_size=row[14],
            ),
            total=row[15],
            saved_at=datetime.fromisoformat(row[16]),
            technologies=tuple(json.loads(row[17])),
            skills=tuple(
                SkillCoverage(
                    item["skill"],
                    Coverage(item["coverage"]),
                    _read_required(item),
                )
                for item in json.loads(row[18])
            ),
        )


def _read_required(item: dict) -> bool:
    required = item.get("required", True)
    if not isinstance(required, bool):
        raise ValueError
    return required
