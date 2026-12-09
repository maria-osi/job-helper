"""Preparar CV y carta con dobles: petición, marcadores, cifras y ficheros."""

from datetime import UTC, datetime

import pytest

from job_helper.application.application_files import ApplicationTexts
from job_helper.application.application_writer import (
    ApplicationWriterError,
    Draft,
    WriteRequest,
)
from job_helper.application.build_prepare_application import (
    build_prepare_application,
)
from job_helper.application.cv_source import CvText
from job_helper.application.placeholder_values import PlaceholderValueError
from job_helper.domain.cataloged_offer import CatalogedOffer
from job_helper.domain.errors import DomainError, Kind
from job_helper.domain.modality import Modality
from job_helper.domain.scoring import Subscores
from job_helper.domain.voice_example import DocumentKind, VoiceExample

EMAIL, PHONE = "ana@example.test", "600 000 000"
VALUES = {"{EMAIL}": EMAIL, "{TELEFONO}": PHONE}
CV = ("Ana Pérez", "{EMAIL} · {TELEFONO}", "Servantrip 2015-2018")
PROFILE = (
    "# Resumen\nBackend con 3 años de Python.\n"
    "# Qué busco\nSECRETO-BUSCO\n"
    "# Qué no quiero\nSECRETO-NO\n"
    "# Stack\nPython\n"
)
LETTER = ("Hola, me interesa el puesto.", "Escribe a {EMAIL}.")


def make_offer(
    external_id: str = "o1", description: str | None = "Hacemos X."
) -> CatalogedOffer:
    return CatalogedOffer(
        external_id=external_id,
        title="Backend",
        company="Acme",
        url="https://example.test/jobs/o1",
        modality=Modality.REMOTE,
        salary=None,
        description=description,
        subscores=Subscores(
            stack_fit=1,
            seniority=1,
            modality_and_location=1,
            salary=1,
            company_trust=1,
            company_size=1,
        ),
        total=6,
        saved_at=datetime(2030, 1, 1, tzinfo=UTC),
    )


class FakeCatalog:
    def __init__(self, offers: list[CatalogedOffer]) -> None:
        self.offers = offers

    def save(self, offer: CatalogedOffer) -> None: ...

    def list_offers(self) -> tuple[CatalogedOffer, ...]:
        return tuple(self.offers)

    def suppress_before(self, cutoff: datetime) -> int:
        return 0


class FakeProfile:
    def read(self) -> str:
        return PROFILE


class FakeCv:
    def __init__(self, paragraphs: tuple[str, ...] = CV) -> None:
        self.paragraphs = paragraphs

    def read(self) -> CvText:
        return CvText(paragraphs=self.paragraphs)


class FakeStore:
    def __init__(self, examples: list[VoiceExample] | None = None) -> None:
        self.examples = examples or []
        self.calls: list[tuple[DocumentKind, int]] = []

    def save(self, example: VoiceExample) -> None:
        self.examples.append(example)

    def recent(self, kind: DocumentKind, limit: int) -> tuple[VoiceExample, ...]:
        self.calls.append((kind, limit))
        same = sorted(
            (e for e in self.examples if e.kind == kind),
            key=lambda e: e.saved_at,
            reverse=True,
        )
        return tuple(same[:limit])


class FakeWriter:
    def __init__(
        self,
        draft: Draft | None = None,
        reviewed: Draft | None = None,
        error: Exception | None = None,
    ) -> None:
        self.draft = draft or Draft(cv=CV, letter=LETTER)
        self.reviewed = reviewed or self.draft
        self.error = error
        self.requests: list[WriteRequest] = []
        self.calls: list[str] = []

    def write(self, request: WriteRequest) -> Draft:
        self.calls.append("write")
        self.requests.append(request)
        if self.error:
            raise self.error
        return self.draft

    def review(self, draft: Draft, request: WriteRequest) -> Draft:
        self.calls.append("review")
        self.requests.append(request)
        return self.reviewed


class FakeFiles:
    def __init__(self, existing: bool = False) -> None:
        self.existing = existing
        self.writes: list[tuple[str, ApplicationTexts, ApplicationTexts]] = []
        self.unfilled = False

    def exists(self, external_id: str) -> bool:
        return self.existing

    def write(
        self, external_id: str, final: ApplicationTexts, drafts: ApplicationTexts
    ) -> bool:
        self.writes.append((external_id, final, drafts))
        return self.unfilled

    def read_drafts(self, external_id: str) -> ApplicationTexts:
        raise AssertionError

    def read_final(self, external_id: str) -> ApplicationTexts:
        raise AssertionError


def prepare(
    writer: FakeWriter | None = None,
    files: FakeFiles | None = None,
    store: FakeStore | None = None,
    cv: FakeCv | None = None,
    offer: CatalogedOffer | None = None,
    values: dict[str, str] | None = None,
):
    writer = writer or FakeWriter()
    files = files or FakeFiles()
    store = store or FakeStore()
    execute = build_prepare_application(
        catalog=FakeCatalog([offer or make_offer()]),
        profile=FakeProfile(),
        cv_source=cv or FakeCv(),
        store=store,
        writer=writer,
        files=files,
        placeholder_values=VALUES if values is None else values,
    )
    return execute, writer, files, store


def test_prepare_writes_cv_and_cover_letter() -> None:
    execute, writer, files, _ = prepare()

    result = execute("o1")

    assert result.written and not result.cv_without_placeholders
    assert writer.calls == ["write", "review"]
    [(external_id, final, drafts)] = files.writes
    assert external_id == "o1"
    assert len(final.cv) == len(CV)
    assert final.cv[1] == f"{EMAIL} · {PHONE}"
    assert final.letter[1] == f"Escribe a {EMAIL}."
    assert drafts == ApplicationTexts(cv=CV, letter=LETTER)


def test_placeholder_values_never_reach_the_model() -> None:
    execute, writer, _, _ = prepare()

    execute("o1")

    for request in writer.requests:
        dumped = repr(request)
        assert EMAIL not in dumped
        assert PHONE not in dumped
        assert "{EMAIL}" in dumped


@pytest.mark.parametrize("missing", ["{EMAIL}", "{TELEFONO}"])
def test_missing_placeholder_value_stops_before_model(missing: str) -> None:
    values = {**VALUES, missing: "  "}
    execute, writer, files, _ = prepare(values=values)

    with pytest.raises(PlaceholderValueError) as caught:
        execute("o1")

    variable = "CV_EMAIL" if missing == "{EMAIL}" else "CV_PHONE"
    assert variable in str(caught.value)
    assert EMAIL not in str(caught.value) and PHONE not in str(caught.value)
    assert writer.calls == [] and files.writes == []


def test_unsupported_figures_write_nothing() -> None:
    bad = Draft(cv=CV, letter=("Subí las ventas un 80% en 2021.",))
    execute, _, files, _ = prepare(writer=FakeWriter(draft=bad))

    with pytest.raises(DomainError) as caught:
        execute("o1")

    assert caught.value.code == "application.figures_unsupported"
    assert caught.value.kind is Kind.VALIDATION
    assert files.writes == []


def test_figures_are_checked_on_the_reviewed_text() -> None:
    reviewed = Draft(cv=CV, letter=("Llevo 99 años.",))
    execute, _, files, _ = prepare(writer=FakeWriter(reviewed=reviewed))

    with pytest.raises(DomainError):
        execute("o1")

    assert files.writes == []


def test_request_has_fixed_facts_and_no_web_text() -> None:
    execute, writer, _, _ = prepare(offer=make_offer(description="Hacemos X."))

    execute("o1")

    request = writer.requests[0]
    assert len(request.facts) == 5
    assert "No afirmes nada" in request.claim_limit
    assert request.style_rules
    assert request.company == "Acme" and request.description == "Hacemos X."
    assert "example.test/jobs" not in repr(request)


def test_request_profile_text_excludes_private_sections() -> None:
    execute, writer, _, _ = prepare()

    execute("o1")

    profile_text = writer.requests[0].profile_text
    assert "3 años de Python" in profile_text
    assert "SECRETO" not in profile_text


def test_request_has_recent_voice_examples() -> None:
    examples = [
        VoiceExample(
            external_id=f"e{day}",
            kind=DocumentKind.COVER_LETTER,
            draft="d",
            final="f",
            saved_at=datetime(2030, 1, day, tzinfo=UTC),
        )
        for day in (1, 2, 3, 4)
    ]
    execute, writer, _, store = prepare(store=FakeStore(examples))

    execute("o1")

    request = writer.requests[0]
    assert [e.external_id for e in request.letter_examples] == ["e4", "e3", "e2"]
    assert request.cv_examples == ()
    assert (DocumentKind.COVER_LETTER, 3) in store.calls


def test_cv_without_placeholders_is_a_warning_not_an_error() -> None:
    plain = ("Ana Pérez", "Servantrip 2015-2018")
    writer = FakeWriter(draft=Draft(cv=plain, letter=("Hola.",)))
    execute, _, files, _ = prepare(writer=writer, cv=FakeCv(plain))

    result = execute("o1")

    assert result.written and result.cv_without_placeholders
    assert files.writes[0][1].cv == plain


@pytest.mark.parametrize("extra", [("Tabla {EMAIL}",), ("Pie {TELEFONO}",)])
def test_markers_only_in_table_header_or_footer_are_not_a_warning(
    extra: tuple[str, ...],
) -> None:
    class CvWithExtra:
        def read(self) -> CvText:
            return CvText(paragraphs=("Ana Pérez",), extra_paragraphs=extra)

    writer = FakeWriter(draft=Draft(cv=("Ana Pérez",), letter=("Hola.",)))
    execute, writer, _, _ = prepare(writer=writer, cv=CvWithExtra())  # type: ignore[arg-type]

    result = execute("o1")

    assert result.written and not result.cv_without_placeholders
    assert all("{EMAIL}" not in repr(r) for r in writer.requests)


def test_invalid_shape_raises_fixed_error_and_writes_nothing() -> None:
    wrong = Draft(cv=("solo uno",), letter=LETTER)
    execute, _, files, _ = prepare(writer=FakeWriter(draft=wrong))

    with pytest.raises(ApplicationWriterError) as caught:
        execute("o1")

    assert caught.value.__cause__ is None
    assert files.writes == []


def test_writer_failure_writes_nothing() -> None:
    boom = ApplicationWriterError("fallo fijo")
    execute, _, files, _ = prepare(writer=FakeWriter(error=boom))

    with pytest.raises(ApplicationWriterError):
        execute("o1")

    assert files.writes == []


def test_offer_without_description_still_prepares() -> None:
    execute, writer, files, _ = prepare(offer=make_offer(description=None))

    assert execute("o1").written
    assert writer.requests[0].description is None
    assert files.writes


def test_existing_documents_are_kept_unless_replace() -> None:
    execute, writer, files, _ = prepare(files=FakeFiles(existing=True))

    kept = execute("o1")

    assert not kept.written
    assert writer.calls == [] and files.writes == []

    replaced = execute("o1", replace=True)

    assert replaced.written and len(files.writes) == 1


def test_unknown_offer_raises_not_found() -> None:
    execute, _, files, _ = prepare()

    with pytest.raises(DomainError) as caught:
        execute("nope")

    assert caught.value.kind is Kind.NOT_FOUND
    assert files.writes == []


@pytest.mark.parametrize("unfilled", [True, False])
def test_unfilled_placeholders_warning_follows_the_files_port(
    unfilled: bool,
) -> None:
    files = FakeFiles()
    files.unfilled = unfilled
    execute, _, _, _ = prepare(files=files)

    assert execute("o1").unfilled_placeholders is unfilled
