"""Lista diaria con dobles: umbral, orden, estado, orden de guardado y freno."""

import dataclasses
from datetime import UTC, datetime
from pathlib import Path

import pytest

from job_helper.application.build_daily_shortlist import Run, build_daily_shortlist
from job_helper.application.offer_catalog import OfferCatalogError
from job_helper.application.offer_source import CollectionResult
from job_helper.application.run_brake import RunBrake
from job_helper.application.run_log import RunRecord
from job_helper.application.semantic_memory import MemorizedOffer, SemanticMemoryError
from job_helper.application.technology_extractor import TechnologyExtractionError
from job_helper.domain.cataloged_offer import CatalogedOffer
from job_helper.domain.criteria import Criteria
from job_helper.domain.errors import RiskDetectedError, RunBlockedError
from job_helper.domain.job_offer import AnnualSalary, JobOffer
from job_helper.domain.modality import Modality
from job_helper.domain.offer_state import OfferState
from job_helper.domain.risk import RiskSignal
from job_helper.domain.skill_coverage import Coverage, SkillCoverage
from job_helper.domain.volume_budget import VolumeBudget
from job_helper.infrastructure.storage.criteria_file import find_criteria

EXAMPLE = Path(__file__).resolve().parents[2] / "criteria.example.yaml"
BUDGET = VolumeBudget(
    searches=1,
    offers_opened=1,
    profiles_visited=0,
    max_searches=3,
    max_offers_opened=30,
    max_profiles_visited=3,
)
# Con estos datos el total es 38 (salario 50000), 30 (43000) o 23 (36000).
HIGH, MID, LOW = 50000, 43000, 36000
SAVED_AT = datetime(2030, 1, 1, tzinfo=UTC)


def offer(linkedin_id: str, value: int) -> JobOffer:
    return JobOffer(
        linkedin_id=linkedin_id,
        title="Desarrollador backend",
        company="Acme",
        modality=Modality.REMOTE,
        url=f"https://www.linkedin.com/jobs/view/{linkedin_id}",
        location="Madrid",
        salary=AnnualSalary(minimum=value, maximum=value),
    )


class FakeBlock:
    def __init__(self, blocked: bool = False) -> None:
        self.blocked = blocked

    def is_blocked(self) -> bool:
        return self.blocked

    def block(self, signal: RiskSignal, at: datetime) -> None:
        pass


class FakeLog:
    def __init__(self) -> None:
        self.records: list[RunRecord] = []

    def append(self, record: RunRecord) -> None:
        self.records.append(record)


class Recorder:
    """Memoria y estado en un único registro de llamadas, para ver el orden."""

    def __init__(self, fail_on: tuple[str, ...] = ()) -> None:
        self.calls: list[tuple[str, str]] = []
        self.known: frozenset[str] = frozenset()
        self.fail_on = fail_on
        self.catalog: list[CatalogedOffer] = []

    def load_known_ids(self) -> frozenset[str]:
        return self.known

    def mark_state(self, linkedin_id: str, state: OfferState) -> None:
        self.calls.append((f"mark-{state.value}", linkedin_id))

    def mark_rejected(self, linkedin_id: str) -> None: ...

    def mark_applied(self, linkedin_id: str) -> None: ...

    def save_profile(self, text: str) -> None:
        self._record("profile", "")

    def save_offer(self, offer: MemorizedOffer) -> None:
        self._record("offer", offer.linkedin_id)

    def save(self, offer: CatalogedOffer) -> None:
        if f"catalog:{offer.linkedin_id}" in self.fail_on:
            raise OfferCatalogError("fallo")
        self.catalog.append(offer)

    def list_offers(self) -> tuple[CatalogedOffer, ...]:
        return tuple(self.catalog)

    def suppress_before(self, cutoff: datetime) -> int:
        return 0

    def _record(self, kind: str, key: str) -> None:
        if f"{kind}:{key}" in self.fail_on:
            raise SemanticMemoryError("fallo")
        self.calls.append((kind, key))


class FakeSource:
    def __init__(self, offers: list[JobOffer], error: Exception | None = None) -> None:
        self.offers = offers
        self.error = error
        self.collected = False
        self.seen: frozenset[str] = frozenset()

    def collect(self, criteria: Criteria, seen_ids: frozenset[str]) -> CollectionResult:
        self.collected = True
        self.seen = seen_ids
        if self.error:
            raise self.error
        return CollectionResult(offers=tuple(self.offers), budget=BUDGET)


class FixedCriteria:
    def __init__(self, criteria: Criteria) -> None:
        self.criteria = criteria

    def read(self) -> Criteria:
        return self.criteria


# Por defecto el perfil no cubre nada: stack_fit 0, como antes del cambio.
NOT_IN_PROFILE = ("Kafka",)
PROFILE_TEXT = "## Dominado\nPython\n"


class FixedProfile:
    def read(self) -> str:
        return PROFILE_TEXT


class FakeExtractor:
    """Extractor en memoria: registra las peticiones y puede fallar."""

    def __init__(
        self,
        technologies: tuple[str, ...] = NOT_IN_PROFILE,
        error: Exception | None = None,
    ) -> None:
        self.technologies = technologies
        self.error = error
        self.requests: list[tuple[str, str | None]] = []

    def extract(
        self, title: str, description: str | None, stack: str
    ) -> tuple[SkillCoverage, ...]:
        self.requests.append((title, description))
        if self.error:
            raise self.error
        coverage = (
            Coverage.NONE if self.technologies == NOT_IN_PROFILE else Coverage.FULL
        )
        return tuple(SkillCoverage(t, coverage) for t in self.technologies)


class Setup:
    def __init__(
        self,
        offers: list[JobOffer],
        *,
        blocked: bool = False,
        error: Exception | None = None,
        fail_on: tuple[str, ...] = (),
        extractor: FakeExtractor | None = None,
    ) -> None:
        self.extractor = extractor or FakeExtractor()
        base = find_criteria(EXAMPLE)
        limits = dataclasses.replace(base.limits, fit_threshold=30)
        criteria = dataclasses.replace(base, limits=limits)
        self.log = FakeLog()
        self.recorder = Recorder(fail_on)
        self.source = FakeSource(offers, error)
        brake = RunBrake(FakeBlock(blocked), self.log, lambda: datetime.now(UTC))
        self.execute = build_daily_shortlist(
            criteria_source=FixedCriteria(criteria),
            profile_source=FixedProfile(),
            state=self.recorder,
            memory=self.recorder,
            catalog=self.recorder,
            extractor=self.extractor,
            clock=lambda: SAVED_AT,
            new_run=lambda: Run(brake=brake, source=self.source),
        )


def test_threshold_limit_order_and_ties() -> None:
    offers = [
        offer(str(i), v)
        for i, v in enumerate([MID, HIGH, HIGH, MID, HIGH, HIGH, HIGH, HIGH, LOW], 1)
    ]
    setup = _shortlist(offers)

    result = setup.execute()

    assert [s.offer.linkedin_id for s in result] == ["2", "3", "5", "6", "7"]
    assert {s.total for s in result} == {38}
    ordered = _shortlist([offer("1", MID), offer("2", HIGH)]).execute()
    assert [s.offer.linkedin_id for s in ordered] == ["2", "1"]


def test_excludes_known_ids() -> None:
    setup = _shortlist([offer("1", HIGH), offer("2", HIGH)])
    setup.recorder.known = frozenset({"2"})

    result = setup.execute()

    assert [s.offer.linkedin_id for s in result] == ["1"]
    assert setup.source.seen == frozenset({"2"})


def test_empty_shortlist_writes_log() -> None:
    setup = _shortlist([offer("1", LOW)])

    assert setup.execute() == ()
    assert len(setup.log.records) == 1
    assert setup.recorder.calls == [
        ("profile", ""),
        ("offer", "1"),
        ("mark-visto", "1"),
    ]


def test_blocked_run_does_not_collect() -> None:
    setup = _shortlist([offer("1", HIGH)], blocked=True)

    with pytest.raises(RunBlockedError):
        setup.execute()

    assert not setup.source.collected
    assert setup.recorder.calls == []


def test_risk_error_propagates() -> None:
    setup = _shortlist([], error=RiskDetectedError(RiskSignal.CAPTCHA))

    with pytest.raises(RiskDetectedError):
        setup.execute()

    assert setup.recorder.calls == []


def test_profile_failure_marks_nothing() -> None:
    setup = _shortlist([offer("1", HIGH)], fail_on=("profile:",))

    with pytest.raises(SemanticMemoryError):
        setup.execute()

    assert setup.recorder.calls == []


def test_second_offer_failure_marks_only_confirmed() -> None:
    setup = _shortlist([offer("1", HIGH), offer("2", HIGH)], fail_on=("offer:2",))

    with pytest.raises(SemanticMemoryError):
        setup.execute()

    assert setup.recorder.calls == [
        ("profile", ""),
        ("offer", "1"),
        ("mark-visto", "1"),
    ]


def test_saves_in_order_and_marks_visto() -> None:
    setup = _shortlist([offer("1", HIGH), offer("2", HIGH)])

    setup.execute()

    assert setup.recorder.calls == [
        ("profile", ""),
        ("offer", "1"),
        ("mark-visto", "1"),
        ("offer", "2"),
        ("mark-visto", "2"),
    ]


def _shortlist(
    offers: list[JobOffer],
    *,
    blocked: bool = False,
    error: Exception | None = None,
    fail_on: tuple[str, ...] = (),
    extractor: FakeExtractor | None = None,
) -> Setup:
    return Setup(
        offers, blocked=blocked, error=error, fail_on=fail_on, extractor=extractor
    )


def test_saves_every_scored_offer_in_catalog() -> None:
    setup = _shortlist([offer("1", HIGH), offer("2", LOW)])

    result = setup.execute()

    saved = {o.linkedin_id: o for o in setup.recorder.catalog}
    assert set(saved) == {"1", "2"}
    assert saved["1"].total == result[0].total
    assert saved["1"].subscores == result[0].subscores
    assert saved["1"].saved_at == SAVED_AT
    assert saved["1"].url == "https://www.linkedin.com/jobs/view/1"


def test_catalog_failure_propagates_and_does_not_mark_visto() -> None:
    setup = _shortlist([offer("1", HIGH)], fail_on=("catalog:1",))

    with pytest.raises(OfferCatalogError):
        setup.execute()

    assert ("mark-visto", "1") not in setup.recorder.calls


def test_saves_technologies_in_catalog() -> None:
    extractor = FakeExtractor(technologies=("Python", "SQL"))
    setup = _shortlist([offer("1", HIGH), offer("2", HIGH)], extractor=extractor)

    setup.execute()

    saved = {o.linkedin_id: o for o in setup.recorder.catalog}
    assert saved["1"].technologies == ("Python", "SQL")
    assert saved["2"].technologies == ("Python", "SQL")
    assert len(extractor.requests) == 2


def test_known_offer_does_not_request_extraction() -> None:
    extractor = FakeExtractor(technologies=("Python",))
    setup = _shortlist([offer("1", HIGH), offer("2", HIGH)], extractor=extractor)
    setup.recorder.known = frozenset({"2"})

    setup.execute()

    assert len(extractor.requests) == 1
    assert [o.linkedin_id for o in setup.recorder.catalog] == ["1"]


def test_extraction_request_has_offer_text_and_no_profile() -> None:
    extractor = FakeExtractor()
    setup = _shortlist([offer("1", HIGH)], extractor=extractor)

    setup.execute()

    assert extractor.requests == [("Desarrollador backend", None)]
    assert PROFILE_TEXT.strip() not in str(extractor.requests)


def test_extraction_error_saves_nothing() -> None:
    extractor = FakeExtractor(error=TechnologyExtractionError("mensaje fijo"))
    setup = _shortlist([offer("1", HIGH), offer("2", HIGH)], extractor=extractor)

    with pytest.raises(TechnologyExtractionError, match="mensaje fijo"):
        setup.execute()

    assert setup.recorder.calls == []
    assert setup.recorder.catalog == []


def test_extractor_gets_only_stack_sections_and_stack_fit_is_stored(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stacks: list[str] = []
    extractor = FakeExtractor(technologies=("Python", "SQL"))
    original = extractor.extract

    def spy(title: str, description: str | None, stack: str):
        stacks.append(stack)
        return original(title, description, stack)

    extractor.extract = spy  # type: ignore[method-assign]
    monkeypatch.setattr(
        FixedProfile,
        "read",
        lambda self: "## Dominado\nPython\n\n## Qué busco\nSecreto ficticio\n",
    )
    setup = _shortlist([offer("1", HIGH)], extractor=extractor)

    setup.execute()

    assert stacks
    assert all("Python" in s for s in stacks)
    assert all("Qué busco" not in s and "Secreto" not in s for s in stacks)
    saved = setup.recorder.catalog[0]
    assert saved.subscores.stack_fit == 100
    assert tuple(s.coverage for s in saved.skills) == (Coverage.FULL, Coverage.FULL)
