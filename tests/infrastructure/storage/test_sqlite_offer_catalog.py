"""SqliteOfferCatalog con SQLite real bajo `tmp_path`."""

import dataclasses
import json
import sqlite3
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

from job_helper.application.offer_catalog import OfferCatalogError
from job_helper.domain.cataloged_offer import CatalogedOffer
from job_helper.domain.job_offer import AnnualSalary
from job_helper.domain.modality import Modality
from job_helper.domain.scoring import Subscores
from job_helper.domain.skill_coverage import Coverage, SkillCoverage
from job_helper.infrastructure.storage.sqlite_offer_catalog import (
    CATALOG_FILE_NAME,
    SqliteOfferCatalog,
)

NOW = datetime(2026, 6, 1, 10, 0, tzinfo=UTC)
DEFAULT_SALARY = AnnualSalary(minimum=40000, maximum=50000)
SUBSCORES = Subscores(
    stack_fit=80,
    seniority=70,
    modality_and_location=100,
    salary=50,
    company_trust=60,
    company_size=40,
)


def make_offer(
    external_id: str = "1",
    *,
    saved_at: datetime = NOW,
    title: str = "Python Developer",
    salary: AnnualSalary | None = DEFAULT_SALARY,
    description: str | None = "Trabajo con Python y SQL.",
    technologies: tuple[str, ...] = ("Python", "SQL"),
) -> CatalogedOffer:
    return CatalogedOffer(
        external_id=external_id,
        title=title,
        company="Acme",
        url=f"https://example.com/jobs/{external_id}",
        modality=Modality.REMOTE,
        salary=salary,
        description=description,
        subscores=SUBSCORES,
        total=77,
        saved_at=saved_at,
        technologies=technologies,
    )


def test_persists_and_replaces_by_id(tmp_path: Path) -> None:
    catalog = SqliteOfferCatalog(tmp_path)
    original = make_offer("1")

    catalog.save(original)

    assert SqliteOfferCatalog(tmp_path).list_offers() == (original,)

    replacement = make_offer("1", title="Senior Python Developer", salary=None)
    catalog.save(replacement)
    catalog.save(make_offer("2", description=None))

    stored = {o.external_id: o for o in catalog.list_offers()}
    assert set(stored) == {"1", "2"}
    assert stored["1"] == replacement
    assert stored["1"].salary is None
    assert stored["2"].description is None


def test_round_trip_keeps_partial_salary_and_utc_dates(tmp_path: Path) -> None:
    catalog = SqliteOfferCatalog(tmp_path)
    madrid = timezone(timedelta(hours=2))
    offer = make_offer(
        salary=AnnualSalary(minimum=None, maximum=60000),
        saved_at=datetime(2026, 6, 1, 12, 0, tzinfo=madrid),
    )

    catalog.save(offer)

    (stored,) = catalog.list_offers()
    assert stored.salary == AnnualSalary(minimum=None, maximum=60000)
    assert stored.saved_at == offer.saved_at
    assert stored.saved_at.utcoffset() == timedelta(0)


def test_catalog_has_no_hiring_contact(tmp_path: Path) -> None:
    catalog = SqliteOfferCatalog(tmp_path)
    catalog.save(make_offer())

    assert "hiring_contact" not in {f.name for f in dataclasses.fields(CatalogedOffer)}
    with sqlite3.connect(tmp_path / CATALOG_FILE_NAME) as conn:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(offers)")}
    assert not any("contact" in column for column in columns)


def test_read_and_suppress_without_file_do_not_create_it(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    catalog = SqliteOfferCatalog(data_dir)

    assert catalog.list_offers() == ()
    assert catalog.suppress_before(NOW) == 0

    assert not data_dir.exists()


def test_save_creates_missing_data_dir_and_file(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"

    SqliteOfferCatalog(data_dir).save(make_offer())

    assert (data_dir / CATALOG_FILE_NAME).is_file()


def test_suppress_before_is_idempotent(tmp_path: Path) -> None:
    catalog = SqliteOfferCatalog(tmp_path)
    cutoff = NOW - timedelta(days=10)
    catalog.save(make_offer("old", saved_at=cutoff - timedelta(days=1)))
    catalog.save(make_offer("edge", saved_at=cutoff))
    catalog.save(make_offer("new", saved_at=cutoff + timedelta(days=1)))

    assert catalog.suppress_before(cutoff) == 1
    assert catalog.suppress_before(cutoff) == 0

    assert {o.external_id for o in catalog.list_offers()} == {"edge", "new"}


def corrupt(data_dir: Path) -> Path:
    path = data_dir / CATALOG_FILE_NAME
    path.write_bytes(b"esto no es una base de datos sqlite" * 100)
    return path


@pytest.mark.parametrize("operation", ["save", "list_offers", "suppress_before"])
def test_corrupt_file_raises_safe_catalog_error(tmp_path: Path, operation: str) -> None:
    path = corrupt(tmp_path)
    catalog = SqliteOfferCatalog(tmp_path)
    calls = {
        "save": lambda: catalog.save(make_offer()),
        "list_offers": catalog.list_offers,
        "suppress_before": lambda: catalog.suppress_before(NOW),
    }

    with pytest.raises(OfferCatalogError) as info:
        calls[operation]()

    message = str(info.value)
    assert message
    assert str(tmp_path) not in message
    assert path.name not in message
    assert "sqlite" not in message.lower()
    assert info.value.__cause__ is None
    assert info.value.__suppress_context__ is True


def test_unreadable_rows_raise_safe_catalog_error(tmp_path: Path) -> None:
    catalog = SqliteOfferCatalog(tmp_path)
    catalog.save(make_offer())
    with sqlite3.connect(tmp_path / CATALOG_FILE_NAME) as conn:
        conn.execute("UPDATE offers SET modality = 'secreto-raro'")

    with pytest.raises(OfferCatalogError) as info:
        catalog.list_offers()

    assert "secreto-raro" not in str(info.value)
    assert info.value.__cause__ is None


OLD_SCHEMA = """
CREATE TABLE offers (
    linkedin_id TEXT PRIMARY KEY, title TEXT NOT NULL, company TEXT NOT NULL,
    url TEXT NOT NULL, modality TEXT NOT NULL, salary_min INTEGER,
    salary_max INTEGER, has_salary INTEGER NOT NULL, description TEXT,
    stack_fit INTEGER NOT NULL, seniority INTEGER NOT NULL,
    modality_and_location INTEGER NOT NULL, salary INTEGER NOT NULL,
    company_trust INTEGER NOT NULL, company_size INTEGER NOT NULL,
    total INTEGER NOT NULL, saved_at TEXT NOT NULL
)
"""


def test_migrates_catalog_without_technologies(tmp_path: Path) -> None:
    old = make_offer("old", technologies=())
    with sqlite3.connect(tmp_path / CATALOG_FILE_NAME) as conn:
        conn.execute(OLD_SCHEMA)
        conn.execute(
            "INSERT INTO offers VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                "old", old.title, old.company, old.url, old.modality.value,
                40000, 50000, 1, old.description, 80, 70, 100, 50, 60, 40, 77,
                "2026-06-01T10:00:00+00:00",
            ),
        )  # fmt: skip
    catalog = SqliteOfferCatalog(tmp_path)

    assert catalog.list_offers()[0].technologies == ()

    catalog.save(make_offer("new"))

    stored = {o.external_id: o for o in catalog.list_offers()}
    assert set(stored) == {"old", "new"}
    assert stored["old"].technologies == ()
    assert stored["new"].technologies == ("Python", "SQL")


def test_skill_coverage_roundtrip(tmp_path: Path) -> None:
    skills = (
        SkillCoverage("Python", Coverage.FULL),
        SkillCoverage("Rust", Coverage.PARTIAL),
        SkillCoverage("Kafka", Coverage.NONE),
    )
    catalog = SqliteOfferCatalog(tmp_path)

    catalog.save(dataclasses.replace(make_offer("1"), skills=skills))

    assert catalog.list_offers()[0].skills == skills


def test_legacy_row_reads_empty_skills_and_adds_column(tmp_path: Path) -> None:
    old = make_offer("old", technologies=())
    with sqlite3.connect(tmp_path / CATALOG_FILE_NAME) as conn:
        conn.execute(OLD_SCHEMA)
        conn.execute(
            "INSERT INTO offers VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                "old", old.title, old.company, old.url, old.modality.value,
                40000, 50000, 1, old.description, 80, 70, 100, 50, 60, 40, 77,
                "2026-06-01T10:00:00+00:00",
            ),
        )  # fmt: skip
    catalog = SqliteOfferCatalog(tmp_path)
    skills = (SkillCoverage("Python", Coverage.FULL),)

    assert catalog.list_offers()[0].skills == ()

    catalog.save(dataclasses.replace(make_offer("new"), skills=skills))

    stored = {o.external_id: o for o in catalog.list_offers()}
    assert stored["old"].skills == ()
    assert stored["new"].skills == skills
    with sqlite3.connect(tmp_path / CATALOG_FILE_NAME) as conn:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(offers)")}
    assert "skill_coverage" in columns


def _legacy_catalog(tmp_path: Path, skill_json: str) -> SqliteOfferCatalog:
    old = make_offer("old", technologies=())
    with sqlite3.connect(tmp_path / CATALOG_FILE_NAME) as conn:
        conn.execute(OLD_SCHEMA)
        conn.execute("ALTER TABLE offers ADD COLUMN technologies TEXT DEFAULT '[]'")
        conn.execute("ALTER TABLE offers ADD COLUMN skill_coverage TEXT DEFAULT '[]'")
        conn.execute(
            "INSERT INTO offers VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                "old", old.title, old.company, old.url, old.modality.value,
                40000, 50000, 1, old.description, 80, 70, 100, 50, 60, 40, 77,
                "2026-06-01T10:00:00+00:00", "[]", skill_json,
            ),
        )  # fmt: skip
    return SqliteOfferCatalog(tmp_path)


def test_required_round_trip_and_legacy_rows(tmp_path: Path) -> None:
    skills = (
        SkillCoverage("Python", Coverage.FULL, True),
        SkillCoverage("Kubernetes", Coverage.NONE, False),
        SkillCoverage("Rust", Coverage.PARTIAL, False),
    )
    catalog = _legacy_catalog(tmp_path, '[{"skill": "SQL", "coverage": "full"}]')

    catalog.save(dataclasses.replace(make_offer("new"), skills=skills))

    stored = {o.external_id: o for o in catalog.list_offers()}
    assert stored["new"].skills == skills
    assert stored["old"].skills == (SkillCoverage("SQL", Coverage.FULL, True),)
    with sqlite3.connect(tmp_path / CATALOG_FILE_NAME) as conn:
        (raw,) = conn.execute(
            "SELECT skill_coverage FROM offers WHERE linkedin_id = 'new'"
        ).fetchone()
    assert [item["required"] for item in json.loads(raw)] == [True, False, False]


@pytest.mark.parametrize("value", ['"no"', "null", "1", "[]"])
def test_non_boolean_required_row_is_corrupt(tmp_path: Path, value: str) -> None:
    catalog = _legacy_catalog(
        tmp_path, f'[{{"skill": "SQL", "coverage": "full", "required": {value}}}]'
    )

    with pytest.raises(OfferCatalogError) as info:
        catalog.list_offers()

    assert "SQL" not in str(info.value)
    assert info.value.__cause__ is None


def test_reads_catalog_saved_before_identity_change(tmp_path: Path) -> None:
    old = make_offer("987")
    with sqlite3.connect(tmp_path / CATALOG_FILE_NAME) as conn:
        conn.execute(OLD_SCHEMA)
        conn.execute(
            "INSERT INTO offers VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                "987", old.title, old.company, old.url, old.modality.value,
                None, None, 0, old.description, 80, 70, 100, 50, 60, 40, 77,
                "2026-06-01T10:00:00+00:00",
            ),
        )  # fmt: skip

    stored = SqliteOfferCatalog(tmp_path).list_offers()

    assert [o.external_id for o in stored] == ["987"]
    with sqlite3.connect(tmp_path / CATALOG_FILE_NAME) as conn:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(offers)")}
    assert "linkedin_id" in columns
    assert "external_id" not in columns


def test_saves_external_id_in_linkedin_id_column(tmp_path: Path) -> None:
    SqliteOfferCatalog(tmp_path).save(make_offer("abc"))

    with sqlite3.connect(tmp_path / CATALOG_FILE_NAME) as conn:
        ids = [row[0] for row in conn.execute("SELECT linkedin_id FROM offers")]
    assert ids == ["abc"]
