"""Publicación de ofertas con dobles: umbral, orden, estado, fallos y reintento."""

import dataclasses
import inspect
from datetime import UTC, datetime
from pathlib import Path

import pytest

from job_helper.application import build_publish_offers as module
from job_helper.application.build_publish_offers import (
    PublishSummary,
    build_publish_offers,
)
from job_helper.application.offer_source import CollectionResult
from job_helper.application.shortlist_publisher import (
    PUBLISH_ERROR_MESSAGES,
    PublishResult,
    ShortlistEntry,
    ShortlistPublishError,
)
from job_helper.application.technology_extractor import TechnologyExtractionError
from job_helper.domain.cataloged_offer import CatalogedOffer
from job_helper.domain.criteria import Criteria
from job_helper.domain.job_offer import (
    AnnualSalary,
    JobOffer,
    ListingStatus,
    TrustSignal,
)
from job_helper.domain.modality import Modality
from job_helper.domain.offer_state import OfferState
from job_helper.domain.skill_coverage import Coverage, SkillCoverage
from job_helper.domain.volume_budget import VolumeBudget
from job_helper.infrastructure.storage.criteria_file import find_criteria

EXAMPLE = Path(__file__).resolve().parents[2] / "criteria.example.yaml"
BUDGET = VolumeBudget(
    searches=0,
    offers_opened=0,
    profiles_visited=0,
    max_searches=3,
    max_offers_opened=30,
    max_profiles_visited=3,
)
# Con estos datos el total es 38 (salario 50000), 30 (43000) o 23 (36000).
HIGH, MID, LOW = 50000, 43000, 36000
NOW = datetime(2030, 1, 1, 10, 30, tzinfo=UTC)


def offer(external_id: str, value: int = HIGH, **extra: object) -> JobOffer:
    return JobOffer(
        external_id=external_id,
        title="Desarrollador backend",
        company="Acme",
        modality=Modality.REMOTE,
        url=f"https://example.test/jobs/{external_id}",
        location="Madrid",
        salary=AnnualSalary(minimum=value, maximum=value),
        source="excel",
        **extra,  # type: ignore[arg-type]
    )


class Recorder:
    def __init__(self) -> None:
        self.known: frozenset[str] = frozenset()
        self.states: dict[str, OfferState] = {}
        self.catalog: list[CatalogedOffer] = []

    def load_known_ids(self) -> frozenset[str]:
        return self.known | frozenset(self.states)

    def mark_state(self, external_id: str, state: OfferState) -> None:
        self.states[external_id] = state

    def mark_rejected(self, external_id: str) -> None: ...

    def mark_applied(self, external_id: str) -> None: ...

    def save(self, offer: CatalogedOffer) -> None:
        self.catalog.append(offer)

    def list_offers(self) -> tuple[CatalogedOffer, ...]:
        return tuple(self.catalog)

    def suppress_before(self, cutoff: datetime) -> int:
        return 0


class FakeSource:
    def __init__(self, offers: list[JobOffer], skipped: int = 0) -> None:
        self.offers = offers
        self.skipped = skipped

    def collect(self, criteria: Criteria, seen_ids: frozenset[str]) -> CollectionResult:
        # Como la fuente real: no filtra las conocidas.
        return CollectionResult(
            offers=tuple(self.offers), budget=BUDGET, skipped=self.skipped
        )


class FixedCriteria:
    def __init__(self, criteria: Criteria) -> None:
        self.criteria = criteria

    def read(self) -> Criteria:
        return self.criteria


class FixedProfile:
    def read(self) -> str:
        return "## Dominado\nPython\n"


class FakeExtractor:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.titles: list[str] = []

    def extract(
        self, title: str, description: str | None, stack: str
    ) -> tuple[SkillCoverage, ...]:
        self.titles.append(title)
        if self.error:
            raise self.error
        return (SkillCoverage("Kafka", Coverage.NONE),)


class FakePublisher:
    def __init__(self, error: ShortlistPublishError | None = None) -> None:
        self.error = error
        self.calls: list[tuple[ShortlistEntry, ...]] = []

    def publish(self, entries: tuple[ShortlistEntry, ...]) -> PublishResult:
        self.calls.append(entries)
        if self.error:
            raise self.error
        return PublishResult(created=max(len(entries) - 1, 0), already_present=1)


class Setup:
    def __init__(
        self,
        offers: list[JobOffer],
        *,
        threshold: int = 30,
        extractor: FakeExtractor | None = None,
        publisher: FakePublisher | None = None,
        skipped: int = 0,
    ) -> None:
        base = find_criteria(EXAMPLE)
        limits = dataclasses.replace(base.limits, fit_threshold=threshold)
        self.criteria = dataclasses.replace(base, limits=limits)
        self.recorder = Recorder()
        self.extractor = extractor or FakeExtractor()
        self.publisher = publisher or FakePublisher()
        self.source = FakeSource(offers, skipped)
        self.execute = build_publish_offers(
            criteria_source=FixedCriteria(self.criteria),
            profile_source=FixedProfile(),
            state=self.recorder,
            catalog=self.recorder,
            extractor=self.extractor,
            publisher=self.publisher,
            source=self.source,
            clock=lambda: NOW,
        )

    @property
    def entries(self) -> tuple[ShortlistEntry, ...]:
        return self.publisher.calls[0]


def test_no_cap_publishes_all_above_threshold_ordered() -> None:
    values = [MID, HIGH, HIGH, MID, HIGH, HIGH, HIGH, LOW, LOW]
    setup = Setup([offer(str(i), v) for i, v in enumerate(values, 1)])

    summary = setup.execute()

    assert len(setup.publisher.calls) == 1
    entries = setup.entries
    assert [e.external_id for e in entries] == ["2", "3", "5", "6", "7", "1", "4"]
    assert [e.position for e in entries] == [1, 2, 3, 4, 5, 6, 7]
    assert [e.total for e in entries] == [38] * 5 + [30] * 2
    assert summary.scored == 9
    assert summary.read == 9


def _entries(setup: Setup) -> tuple[ShortlistEntry, ...]:
    setup.execute()
    return setup.publisher.calls[0]


def test_threshold_comes_from_criteria_and_boundary_is_inclusive() -> None:
    offers = [offer("1", MID), offer("2", HIGH)]

    assert [e.external_id for e in _entries(Setup(offers, threshold=30))] == [
        "2",
        "1",
    ]
    assert [e.external_id for e in _entries(Setup(offers, threshold=31))] == ["2"]
    assert _entries(Setup(offers, threshold=39)) == ()


def test_unchosen_are_cataloged_and_marked_seen() -> None:
    setup = Setup([offer("1", HIGH), offer("2", LOW)])
    marks_before_publish: dict[str, OfferState] = {}
    original = setup.publisher.publish

    def spy(entries: tuple[ShortlistEntry, ...]) -> PublishResult:
        marks_before_publish.update(setup.recorder.states)
        return original(entries)

    setup.publisher.publish = spy  # type: ignore[method-assign]

    setup.execute()

    assert {c.external_id for c in setup.recorder.catalog} == {"1", "2"}
    assert marks_before_publish == {"2": OfferState.VISTO}
    assert setup.recorder.states == {"1": OfferState.VISTO, "2": OfferState.VISTO}


def test_chosen_marked_seen_only_after_successful_publish() -> None:
    setup = Setup([offer("1"), offer("2")])
    seen_at_publish: dict[str, OfferState] = {}
    original = setup.publisher.publish

    def spy(entries: tuple[ShortlistEntry, ...]) -> PublishResult:
        seen_at_publish.update(setup.recorder.states)
        return original(entries)

    setup.publisher.publish = spy  # type: ignore[method-assign]

    setup.execute()

    assert seen_at_publish == {}
    assert set(setup.recorder.states) == {"1", "2"}


def test_publish_error_marks_only_published_urls_and_reraises() -> None:
    error = ShortlistPublishError(
        "server_error", published_urls=("https://example.test/jobs/1",)
    )
    setup = Setup(
        [offer("1"), offer("2"), offer("3", LOW)], publisher=FakePublisher(error)
    )

    with pytest.raises(ShortlistPublishError) as raised:
        setup.execute()

    assert raised.value is error
    assert setup.recorder.states == {"1": OfferState.VISTO, "3": OfferState.VISTO}
    assert {c.external_id for c in setup.recorder.catalog} == {"1", "2", "3"}


def test_publish_error_without_published_urls_marks_no_chosen() -> None:
    setup = Setup(
        [offer("1"), offer("2", LOW)],
        publisher=FakePublisher(ShortlistPublishError("timeout")),
    )

    with pytest.raises(ShortlistPublishError):
        setup.execute()

    assert setup.recorder.states == {"2": OfferState.VISTO}


def test_no_chosen_publishes_empty_tuple_without_error() -> None:
    setup = Setup([offer("1", LOW)])

    summary = setup.execute()

    assert setup.publisher.calls == [()]
    assert summary == PublishSummary(
        read=1, skipped=0, discarded=0, scored=1, created=0, already_present=1
    )


def test_known_ids_are_removed_before_rules_and_not_counted() -> None:
    setup = Setup(
        [offer("1"), offer("2"), offer("3", listing_status=ListingStatus.CLOSED)]
    )
    setup.recorder.known = frozenset({"2", "3"})

    summary = setup.execute()

    assert [e.external_id for e in setup.entries] == ["1"]
    assert setup.extractor.titles == ["Desarrollador backend"]
    assert summary.read == 3
    assert summary.discarded == 0
    assert summary.scored == 1


def test_unreliable_and_excluded_are_discarded_before_extractor() -> None:
    offers = [
        offer("1"),
        offer("2", listing_status=ListingStatus.CLOSED),
        offer(
            "3",
            company_trust_signals=(TrustSignal.RECRUITMENT_AGENCY_OR_CONSULTANCY,),
        ),
        dataclasses.replace(offer("4"), title="Prácticas de backend"),
    ]
    setup = Setup(offers, skipped=2)

    summary = setup.execute()

    assert setup.extractor.titles == ["Desarrollador backend"]
    assert {c.external_id for c in setup.recorder.catalog} == {"1"}
    assert set(setup.recorder.states) == {"1"}
    assert summary.read == 4
    assert summary.skipped == 2
    assert summary.discarded == 3
    assert summary.scored == 1


def test_extractor_failure_saves_and_marks_nothing() -> None:
    setup = Setup(
        [offer("1"), offer("2")],
        extractor=FakeExtractor(TechnologyExtractionError("fallo")),
    )

    with pytest.raises(TechnologyExtractionError):
        setup.execute()

    assert setup.recorder.catalog == []
    assert setup.recorder.states == {}
    assert setup.publisher.calls == []


def test_next_run_retries_only_unpublished_after_failure() -> None:
    error = ShortlistPublishError(
        "server_error", published_urls=("https://example.test/jobs/1",)
    )
    offers = [offer("1"), offer("2")]
    failing = Setup(offers, publisher=FakePublisher(error))
    with pytest.raises(ShortlistPublishError):
        failing.execute()

    # Segunda ejecución con el mismo estado: la fuente vuelve a dar las dos.
    retry = Setup(offers)
    retry.recorder = failing.recorder
    retry.execute = build_publish_offers(
        criteria_source=FixedCriteria(retry.criteria),
        profile_source=FixedProfile(),
        state=failing.recorder,
        catalog=failing.recorder,
        extractor=retry.extractor,
        publisher=retry.publisher,
        source=retry.source,
        clock=lambda: NOW,
    )
    retry.execute()

    assert [e.external_id for e in retry.publisher.calls[0]] == ["2"]
    assert failing.recorder.states["2"] is OfferState.VISTO


def test_entry_fields_note_day_and_signals() -> None:
    signals = (TrustSignal.VERIFIED_PAGE,)
    offers = [
        offer(
            "1",
            listing_status=ListingStatus.TO_VERIFY,
            note="sin descripción detallada",
        ),
        offer("2", listing_status=ListingStatus.TO_VERIFY),
        offer("3", note="solo nota"),
        offer("4", company_trust_signals=signals),
    ]
    setup = Setup(offers)

    setup.execute()

    by_id = {e.external_id: e for e in setup.entries}
    assert by_id["1"].note == "Por verificar; sin descripción detallada"
    assert by_id["2"].note == "Por verificar"
    assert by_id["3"].note == "solo nota"
    assert by_id["4"].note is None
    assert by_id["4"].signals == signals
    assert by_id["4"].day == NOW.date()
    assert by_id["4"].source == "excel"
    assert by_id["4"].url == "https://example.test/jobs/4"


def test_summary_reports_publisher_result() -> None:
    setup = Setup([offer("1"), offer("2"), offer("3")])

    summary = setup.execute()

    assert summary.created == 2
    assert summary.already_present == 1


def test_entry_has_no_description_profile_or_contact_fields() -> None:
    names = {f.name for f in dataclasses.fields(ShortlistEntry)}

    assert not {n for n in names if "descr" in n or "profile" in n or "contact" in n}
    assert "description" not in names


def test_use_case_does_not_use_run_brake_or_memory() -> None:
    source = inspect.getsource(module)
    parameters = set(inspect.signature(build_publish_offers).parameters)

    assert "RunBrake" not in source
    assert "SemanticMemory" not in source
    assert "memory" not in parameters
    assert "brake" not in parameters


@pytest.mark.parametrize("reason", sorted(PUBLISH_ERROR_MESSAGES))
def test_each_reason_has_fixed_message_without_data(reason: str) -> None:
    error = ShortlistPublishError(reason)

    assert str(error) == PUBLISH_ERROR_MESSAGES[reason]
    assert error.reason == reason
    assert error.published_urls == ()
    assert "http" not in str(error)


def test_missing_property_names_nota() -> None:
    assert "Nota" in PUBLISH_ERROR_MESSAGES["missing_property"]


def test_unknown_reason_gives_generic_message_without_token_or_content() -> None:
    error = ShortlistPublishError("secret_abc Desarrollador backend")

    assert str(error) == "La publicación de la lista falló."
    assert "secret_abc" not in str(error)
    assert all(
        "secret" not in m and "Desarrollador" not in m
        for m in PUBLISH_ERROR_MESSAGES.values()
    )
