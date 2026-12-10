"""Puertos `BrowserPage`, `BrowserSession` y `OfferSource` con dobles."""

import dataclasses

import pytest

from job_helper.application.browser_session import BrowserPage, BrowserSession
from job_helper.application.offer_source import CollectionResult, OfferSource
from job_helper.domain.criteria import Criteria
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.modality import Modality
from job_helper.domain.volume_budget import VolumeBudget

BUDGET = VolumeBudget(
    searches=1,
    offers_opened=2,
    profiles_visited=0,
    max_searches=3,
    max_offers_opened=30,
    max_profiles_visited=3,
)
OFFER = JobOffer(
    external_id="1",
    title="Python Developer",
    company="Acme",
    modality=Modality.REMOTE,
    url="https://www.linkedin.com/jobs/view/1/",
)


class FakePage:
    def __init__(self) -> None:
        self.calls: list[tuple[str, object]] = []

    @property
    def url(self) -> str:
        return "https://www.linkedin.com/jobs/search/"

    def goto(self, url: str) -> None:
        self.calls.append(("goto", url))

    def title(self) -> str:
        return "Búsqueda"

    def content(self) -> str:
        return "<html></html>"

    def scroll(self, pixels: int) -> None:
        self.calls.append(("scroll", pixels))

    def frame_urls(self) -> tuple[str, ...]:
        return ()

    def clear_search(self) -> None:
        self.calls.append(("clear_search", None))

    def type_character(self, character: str) -> None:
        self.calls.append(("type_character", character))

    def submit_search(self) -> None:
        self.calls.append(("submit_search", None))


class OldStyleSession(BrowserSession):
    """Doble de #11: hereda de `BrowserSession` y solo define `connect` y `close`."""

    def __init__(self) -> None:
        self.events: list[str] = []

    def connect(self) -> None:
        self.events.append("connect")

    def close(self) -> None:
        self.events.append("close")


class PageSession(OldStyleSession):
    def __init__(self, page: BrowserPage) -> None:
        super().__init__()
        self._page = page

    def page(self) -> BrowserPage:
        return self._page


class StructuralSource:
    def collect(self, criteria: Criteria, seen_ids: frozenset[str]) -> CollectionResult:
        return CollectionResult(offers=(OFFER,), budget=BUDGET)


class NotASource:
    def other(self) -> None: ...


def test_collection_result_is_frozen_and_keeps_fields() -> None:
    result = CollectionResult(offers=(OFFER,), budget=BUDGET)

    assert result.offers == (OFFER,)
    assert result.budget == BUDGET
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.offers = ()  # type: ignore[misc]


def test_structural_class_is_offer_source() -> None:
    assert isinstance(StructuralSource(), OfferSource)
    assert not isinstance(NotASource(), OfferSource)


def test_offer_source_returns_collection_result() -> None:
    result = StructuralSource().collect(None, frozenset({"9"}))  # type: ignore[arg-type]

    assert isinstance(result, CollectionResult)


def test_session_double_without_page_keeps_working() -> None:
    session = OldStyleSession()

    session.connect()
    session.close()

    assert session.events == ["connect", "close"]


def test_session_double_delivers_a_browser_page() -> None:
    page = FakePage()
    session: BrowserSession = PageSession(page)

    delivered = session.page()
    delivered.goto("https://www.linkedin.com/jobs/search/")
    delivered.clear_search()
    delivered.type_character("a")
    delivered.submit_search()
    delivered.scroll(300)

    assert delivered is page
    assert delivered.url == "https://www.linkedin.com/jobs/search/"
    assert delivered.title() == "Búsqueda"
    assert delivered.content() == "<html></html>"
    assert page.calls == [
        ("goto", "https://www.linkedin.com/jobs/search/"),
        ("clear_search", None),
        ("type_character", "a"),
        ("submit_search", None),
        ("scroll", 300),
    ]
