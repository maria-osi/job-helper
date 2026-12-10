"""LinkedInOfferSource con página falsa, RunBrake real y esperas registradas."""

import random
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest

from job_helper.application.offer_source import OfferSource
from job_helper.application.run_brake import RunBrake
from job_helper.application.run_log import RunRecord, RunResult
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
from job_helper.domain.errors import RiskDetectedError, RunBlockedError
from job_helper.domain.human_pacer import KEYSTROKE_GAP_RANGE, HumanPacer
from job_helper.domain.modality import Modality
from job_helper.domain.offer_detail import extract_offer_detail
from job_helper.domain.risk import RiskSignal
from job_helper.domain.scoring import score_offer
from job_helper.domain.search_urls import build_search_targets
from job_helper.domain.seniority import Seniority
from job_helper.domain.skill_coverage import Coverage, SkillCoverage
from job_helper.infrastructure.browser.linkedin_offer_source import (
    LinkedInOfferSource,
)

FIXTURES = Path(__file__).parents[2] / "fixtures"
SEARCH_HTML = (FIXTURES / "search_results.html").read_text(encoding="utf-8")
DETAIL_HTML = (FIXTURES / "offer_detail.html").read_text(encoding="utf-8")
CHIPS_HTML = (FIXTURES / "offer_detail_linkedin_chips.html").read_text(encoding="utf-8")
SEED = 7
STEPS = 3
SEARCH_BASE = "https://www.linkedin.com/jobs/search/"
VIEW_BASE = "https://www.linkedin.com/jobs/view/"


class FakeBlock:
    def __init__(self, blocked: bool = False) -> None:
        self.blocked = blocked
        self.calls: list[RiskSignal] = []

    def is_blocked(self) -> bool:
        return self.blocked

    def block(self, signal: RiskSignal, at: datetime) -> None:
        self.calls.append(signal)


class FakeLog:
    def __init__(self) -> None:
        self.records: list[RunRecord] = []

    def append(self, record: RunRecord) -> None:
        self.records.append(record)


class FakeClock:
    def __init__(self) -> None:
        self.now = datetime(2026, 1, 1, tzinfo=UTC)

    def __call__(self) -> datetime:
        self.now += timedelta(seconds=1)
        return self.now


class FakePage:
    """Sirve el HTML por URL y registra el tecleo. `risky` sustituye url y título.

    `risky_after_submit` activa esa sustitución al enviar la búsqueda.
    """

    def __init__(
        self,
        search_html: str = SEARCH_HTML,
        risky: dict[str, tuple[str, str]] | None = None,
        events: list[str] | None = None,
        detail_html: str = DETAIL_HTML,
        risky_after_submit: tuple[str, str] | None = None,
    ) -> None:
        self.search_html = search_html
        self.detail_html = detail_html
        self.risky = risky or {}
        self.events = events if events is not None else []
        self.gotos: list[str] = []
        self.typed: list[str] = []
        self.risky_after_submit = risky_after_submit
        self.frames: tuple[str, ...] = ()
        self.frame_reads = 0
        self._url = "about:blank"
        self._requested = ""

    @property
    def url(self) -> str:
        return self.risky.get(self._requested, (self._url, ""))[0]

    def goto(self, url: str) -> None:
        self.events.append("goto")
        self.gotos.append(url)
        self._requested = url
        self._url = url

    def title(self) -> str:
        self.events.append("title")
        return self.risky.get(self._requested, ("", "Página"))[1]

    def content(self) -> str:
        self.events.append("content")
        return (
            self.detail_html
            if self._requested.startswith(VIEW_BASE)
            else self.search_html
        )

    def frame_urls(self) -> tuple[str, ...]:
        self.frame_reads += 1
        return self.frames

    def scroll(self, pixels: int) -> None:
        self.events.append("scroll")

    def clear_search(self) -> None:
        self.events.append("clear")

    def type_character(self, character: str) -> None:
        self.events.append("type")
        self.typed.append(character)

    def submit_search(self) -> None:
        self.events.append("submit")
        if self.risky_after_submit is not None:
            self.risky[self._requested] = self.risky_after_submit


@dataclass
class Rig:
    source: LinkedInOfferSource
    page: FakePage
    brake: RunBrake
    block: FakeBlock
    log: FakeLog
    waits: list[float]
    events: list[str]


def make_criteria(
    searches: int = 1,
    limits: tuple[int, int, int] = (3, 30, 3),
    **exclusions: tuple[str, ...],
) -> Criteria:
    fields: dict[str, Any] = {
        "title_words": (),
        "description_words": (),
        "technologies": (),
        "required_languages": (),
        "seniority": (),
        "companies": (),
        "sectors": (),
        "contract_types": (),
    }
    fields.update(exclusions)
    trust = ("verified_page",)
    return Criteria(
        searches=tuple(
            Search(
                roles=(f"rol {n}",),
                locations=("Madrid",),
                modalities=(Modality.REMOTE,),
                posted_within="r86400",
            )
            for n in range(searches)
        ),
        limits=Limits(
            max_searches=limits[0],
            max_offers_opened=limits[1],
            max_profiles_visited=limits[2],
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
        exclusions=Exclusions(**fields),
        rubric=Rubric(
            stack_fit=30,
            seniority=15,
            modality_and_location=15,
            salary=15,
            company_trust=15,
            company_size=10,
        ),
        rules=Rules(missing_salary_does_not_penalize=True, company_trust_signals=trust),
        accepted_languages=("español", "inglés"),
        must_mention=(),
    )


def make_rig(
    criteria: Criteria,
    page: FakePage | None = None,
    blocked: bool = False,
) -> Rig:
    events: list[str] = []
    page = page or FakePage(events=events)
    events = page.events
    block = FakeBlock(blocked)
    log = FakeLog()
    brake = RunBrake(block, log, FakeClock())
    waits: list[float] = []

    def wait(seconds: float) -> None:
        events.append("wait")
        waits.append(seconds)

    brake.start(criteria.limits)
    source = LinkedInOfferSource(
        page,
        brake,
        HumanPacer(random.Random(SEED)),
        wait=wait,
        scroll_steps=STEPS,
        scroll_pixels=500,
    )
    return Rig(source, page, brake, block, log, waits, events)


def cards_html(count: int) -> str:
    return "".join(
        f'<div><a href="/jobs/view/{n}">Rol {n}</a><span>Acme</span>'
        f"<span>Madrid</span></div>"
        for n in range(1, count + 1)
    )


def test_order_per_search_and_per_detail() -> None:
    rig = make_rig(make_criteria())

    result = rig.source.collect(make_criteria(), frozenset())

    keywords = build_search_targets(make_criteria())[0].keywords
    scrolls = ["scroll", "wait"] * STEPS
    assert rig.events == [
        *["goto", "title", "clear", "type"],
        *(["wait", "type"] * (len(keywords) - 1)),
        *["submit", "title", "wait"],
        *scrolls,
        "content",
        *(["goto", "title", "wait", *scrolls, "content", "wait"] * 3),
    ]
    pacer = HumanPacer(random.Random(SEED))
    description = extract_offer_detail(DETAIL_HTML).description
    assert description is not None
    expected = [pacer.keystroke_gap() for _ in keywords[1:]]
    expected += [pacer.initial_wait()] + [pacer.step_gap() for _ in range(STEPS)]
    assert rig.waits[: len(expected)] == expected
    assert [o.external_id for o in result.offers] == ["111", "222", "333"]
    assert rig.page.gotos[1:] == [f"{VIEW_BASE}{n}" for n in (111, 222, 333)]
    assert result.budget.searches == 1
    assert result.budget.offers_opened == 3
    assert all(o.description == description for o in result.offers)


def test_detail_is_scrolled_before_reading() -> None:
    rig = make_rig(make_criteria())

    rig.source.collect(make_criteria(), frozenset())

    detail_events = rig.events[rig.events.index("content") + 1 :]
    assert detail_events.count("scroll") == 3 * STEPS
    assert rig.events.count("scroll") == 4 * STEPS
    for start in range(0, len(detail_events), 5 + 2 * STEPS):
        block = detail_events[start : start + 5 + 2 * STEPS]
        assert block.index("scroll") < block.index("content")


@pytest.mark.parametrize("where", ["search", "detail"])
@pytest.mark.parametrize(
    ("real_url", "title", "signal"),
    [
        ("https://www.linkedin.com/checkpoint/x", "Página", RiskSignal.CAPTCHA),
        (
            "https://www.linkedin.com/feed/",
            "Actividad inusual",
            RiskSignal.UNUSUAL_ACTIVITY,
        ),
        ("https://www.linkedin.com/login", "Página", RiskSignal.SESSION_CLOSED),
    ],
)
def test_brake_signal_propagates_and_stops(
    where: str, real_url: str, title: str, signal: RiskSignal
) -> None:
    criteria = make_criteria()
    page = FakePage()
    rig = make_rig(criteria, page)
    original_goto = page.goto

    def goto(url: str) -> None:
        original_goto(url)
        is_search = url.startswith(SEARCH_BASE)
        if (where == "search") == is_search:
            page.risky[url] = (real_url, title)

    page.goto = goto  # type: ignore[method-assign]

    with pytest.raises(RiskDetectedError) as raised:
        rig.source.collect(criteria, frozenset())

    assert raised.value.signal is signal
    assert rig.block.calls == [signal]
    assert rig.log.records[-1].result is RunResult.BRAKED
    assert rig.events[-1] == "title"
    assert len(page.gotos) == (1 if where == "search" else 2)
    assert "Ana Ficticia" not in repr(raised.value) + str(raised.value)


def test_previous_block_stops_before_any_page() -> None:
    criteria = make_criteria()
    page = FakePage()
    block = FakeBlock(blocked=True)
    brake = RunBrake(block, FakeLog(), FakeClock())
    source = LinkedInOfferSource(
        page, brake, HumanPacer(random.Random(SEED)), wait=lambda _: None
    )

    with pytest.raises(RunBlockedError):
        brake.start(criteria.limits)
        source.collect(criteria, frozenset())

    assert page.gotos == []


@pytest.mark.parametrize(
    ("searches", "limits", "html", "gotos_search", "opened"),
    [
        (5, (10, 100, 10), "", 3, 0),
        (1, (3, 100, 10), cards_html(40), 1, 30),
        (5, (-1, 30, 3), "", 0, 0),
        (1, (3, -1, 3), cards_html(5), 0, 0),
    ],
)
def test_hard_caps_and_negative_values(
    searches: int,
    limits: tuple[int, int, int],
    html: str,
    gotos_search: int,
    opened: int,
) -> None:
    criteria = make_criteria(searches=searches, limits=limits)
    page = FakePage(search_html=html)
    rig = make_rig(criteria, page)

    result = rig.source.collect(criteria, frozenset())

    searches_opened = [u for u in page.gotos if u.startswith(SEARCH_BASE)]
    assert len(searches_opened) == gotos_search
    assert result.budget.searches == gotos_search
    assert result.budget.offers_opened == opened
    assert len(page.gotos) - gotos_search == opened


def test_seen_id_and_first_filter_do_not_consume_opening() -> None:
    criteria = make_criteria(title_words=("Data Engineer",))
    seen = frozenset({"111"})
    rig = make_rig(criteria)

    result = rig.source.collect(criteria, seen)

    assert rig.page.gotos[1:] == [f"{VIEW_BASE}333"]
    assert [o.external_id for o in result.offers] == ["333"]
    assert result.budget.offers_opened == 1
    assert seen == frozenset({"111"})


def test_second_filter_consumes_opening_without_emitting() -> None:
    criteria = make_criteria(description_words=("Segunda línea",))
    rig = make_rig(criteria)

    result = rig.source.collect(criteria, frozenset())

    assert result.offers == ()
    assert result.budget.offers_opened == 3


def test_repeated_id_in_other_search_is_opened_once() -> None:
    criteria = make_criteria(searches=2)
    rig = make_rig(criteria)

    result = rig.source.collect(criteria, frozenset())

    assert result.budget.searches == 2
    assert result.budget.offers_opened == 3
    assert len([u for u in rig.page.gotos if u.startswith(VIEW_BASE)]) == 3


def test_hiring_contact_stays_in_memory_only() -> None:
    criteria = make_criteria()
    rig = make_rig(criteria)

    result = rig.source.collect(criteria, frozenset())
    rig.brake.finish(RunResult.COMPLETED)

    contacts = {o.hiring_contact for o in result.offers}
    assert contacts != {None}
    for contact in contacts:
        assert contact is not None
        assert "Ana Ficticia" in contact
    assert "Ficticia" not in repr(rig.log.records)
    assert not hasattr(rig.page, "click")


def test_satisfies_offer_source_port() -> None:
    rig = make_rig(make_criteria())

    assert isinstance(rig.source, OfferSource)


def test_offer_takes_modality_and_location_from_detail() -> None:
    criteria = make_criteria()
    rig = make_rig(criteria, FakePage(detail_html=CHIPS_HTML))

    result = rig.source.collect(criteria, frozenset())

    assert result.offers
    for offer in result.offers:
        assert offer.modality is Modality.REMOTE
        assert offer.location == "Ciudad Inventada, Región Falsa"


def test_offer_keeps_card_modality_and_location() -> None:
    criteria = make_criteria()
    rig = make_rig(criteria)

    result = rig.source.collect(criteria, frozenset())

    first = next(o for o in result.offers if o.external_id == "111")
    assert first.location == "Madrid, España"
    assert first.modality is Modality.UNKNOWN


def test_offer_gets_description_from_linkedin_heading() -> None:
    criteria = make_criteria()
    html = (
        "<html><body><h2>Acerca del empleo</h2>"
        "<ul><li>Buscamos experiencia con Python.</li></ul></body></html>"
    )
    rig = make_rig(criteria, FakePage(detail_html=html))

    result = rig.source.collect(criteria, frozenset())

    judged = (SkillCoverage("Python", Coverage.FULL),)
    assert result.offers
    for offer in result.offers:
        assert offer.description == "Buscamos experiencia con Python."
        assert score_offer(offer, criteria, judged).subscores.stack_fit > 0


def with_roles(criteria: Criteria, *roles: str) -> Criteria:
    return replace(criteria, searches=(replace(criteria.searches[0], roles=roles),))


@pytest.mark.parametrize(
    "roles",
    [
        ("Python Developer", "Data Engineer"),
        ("Ingeniería de Datos", "Diseño UX \U0001d400 数据"),
    ],
)
def test_keywords_are_typed_one_character_at_a_time(roles: tuple[str, ...]) -> None:
    criteria = with_roles(make_criteria(), *roles)
    text = build_search_targets(criteria)[0].keywords
    rig = make_rig(criteria)

    rig.source.collect(criteria, frozenset())

    query = parse_qs(urlsplit(rig.page.gotos[0]).query)
    assert rig.page.gotos[0].startswith(SEARCH_BASE)
    assert set(query) == {"location", "f_TPR", "f_WT"}
    assert all(role in text for role in roles)
    assert rig.page.typed == list(text)
    typing = ["clear", "type", *(["wait", "type"] * (len(text) - 1)), "submit"]
    start = rig.events.index("clear")
    assert rig.events[:start] == ["goto", "title"]
    assert rig.events[start : start + len(typing)] == typing
    assert rig.events.index("submit") < rig.events.index("scroll")


def test_box_is_cleared_once_per_search_before_typing() -> None:
    criteria = make_criteria(searches=2)
    rig = make_rig(criteria)

    rig.source.collect(criteria, frozenset())

    typing = [e for e in rig.events if e in ("clear", "type", "submit")]
    expected: list[str] = []
    for target in build_search_targets(criteria):
        expected += ["clear", *["type"] * len(target.keywords), "submit"]
    assert typing == expected


def test_typing_waits_come_from_the_pacer() -> None:
    criteria = with_roles(make_criteria(), "Python Developer")
    rig = make_rig(criteria)

    rig.source.collect(criteria, frozenset())

    pacer = HumanPacer(random.Random(SEED))
    gaps = len(build_search_targets(criteria)[0].keywords) - 1
    assert rig.waits[:gaps] == [pacer.keystroke_gap() for _ in range(gaps)]
    low, high = KEYSTROKE_GAP_RANGE
    assert all(low <= seconds <= high for seconds in rig.waits[:gaps])
    assert rig.waits[gaps] == pacer.initial_wait()


def test_search_without_text_clears_types_and_submits_nothing() -> None:
    base = make_criteria()
    empty = Search(roles=(), locations=(), modalities=(), posted_within="")
    criteria = replace(base, searches=(empty,))
    rig = make_rig(criteria)

    result = rig.source.collect(criteria, frozenset())

    assert not {"clear", "type", "submit"} & set(rig.events)
    assert rig.events[:3] == ["goto", "title", "wait"]
    assert result.budget.searches == 1
    assert result.budget.offers_opened == 3


@pytest.mark.parametrize(
    ("real_url", "title", "signal"),
    [
        ("https://www.linkedin.com/checkpoint/x", "Página", RiskSignal.CAPTCHA),
        (
            "https://www.linkedin.com/feed/",
            "Actividad inusual",
            RiskSignal.UNUSUAL_ACTIVITY,
        ),
        ("https://www.linkedin.com/login", "Página", RiskSignal.SESSION_CLOSED),
    ],
)
def test_brake_observes_results_page_after_submit(
    real_url: str, title: str, signal: RiskSignal
) -> None:
    criteria = make_criteria()
    page = FakePage(risky_after_submit=(real_url, title))
    rig = make_rig(criteria, page)

    with pytest.raises(RiskDetectedError) as raised:
        rig.source.collect(criteria, frozenset())

    assert raised.value.signal is signal
    assert rig.block.calls == [signal]
    assert rig.events[-2:] == ["submit", "title"]
    assert "scroll" not in rig.events
    assert "content" not in rig.events
    assert len(page.gotos) == 1
    assert "rol 0" not in repr(raised.value) + str(raised.value)


@pytest.mark.parametrize(
    ("rule", "term", "opened", "emitted"),
    [
        ("title_words", "Data Engineer", ["111", "333"], ["111", "333"]),
        ("companies", "Ejemplo S.L.", ["111", "333"], ["111", "333"]),
        ("technologies", "Data Engineer", ["111", "222", "333"], ["111", "333"]),
        ("technologies", "Segunda línea", ["111", "222", "333"], []),
    ],
)
def test_first_filter_is_lenient_second_filter_still_strict(
    rule: str, term: str, opened: list[str], emitted: list[str]
) -> None:
    criteria = make_criteria(**{rule: (term,)})
    rig = make_rig(criteria)

    result = rig.source.collect(criteria, frozenset())

    assert rig.page.gotos[1:] == [f"{VIEW_BASE}{n}" for n in opened]
    assert result.budget.offers_opened == len(opened)
    assert [o.external_id for o in result.offers] == emitted


def test_passes_frame_urls_to_brake(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[tuple[str, str, tuple[str, ...]]] = []
    page = FakePage()
    page.frames = ("https://frames.example/a",)
    rig = make_rig(make_criteria(), page)
    real = rig.brake.observe

    def spy(url: str, title: str, frame_urls: Any = ()) -> None:
        seen.append((url, title, tuple(frame_urls)))
        real(url, title, frame_urls)

    monkeypatch.setattr(rig.brake, "observe", spy)

    rig.source.collect(make_criteria(), frozenset())

    # búsqueda, tras enviarla y 3 detalles
    assert len(seen) == 5
    assert all(frames == page.frames for _, _, frames in seen)
    assert page.frame_reads == 5


def test_challenge_frame_stops_the_source() -> None:
    page = FakePage()
    page.frames = ("https://www.linkedin.com/checkpoint/challenge/1",)
    rig = make_rig(make_criteria(), page)

    with pytest.raises(RiskDetectedError):
        rig.source.collect(make_criteria(), frozenset())

    assert page.gotos == [build_search_targets(make_criteria())[0].url]
