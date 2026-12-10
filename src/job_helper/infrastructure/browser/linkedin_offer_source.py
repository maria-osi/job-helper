"""Fuente de ofertas de LinkedIn sobre una página de navegador.

Recorre las búsquedas de los criterios, lee las tarjetas y abre el detalle de
las que pasan el primer filtro. Solo vacía el cuadro de búsqueda y escribe en él
la frase de la búsqueda; no hace clic, no inicia sesión y no visita perfiles.
`hiring_contact` solo vive en memoria: el adaptador no guarda nada ni añade
texto de la página a ningún error.
"""

from collections.abc import Callable
from dataclasses import replace

from job_helper.application.browser_session import BrowserPage
from job_helper.application.offer_source import CollectionResult
from job_helper.application.run_brake import RunBrake
from job_helper.domain.criteria import Criteria
from job_helper.domain.exclusion import exclude_card, exclude_offer
from job_helper.domain.human_pacer import HumanPacer
from job_helper.domain.job_cards import extract_cards
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.offer_detail import extract_offer_detail
from job_helper.domain.search_urls import SearchTarget, build_search_targets
from job_helper.domain.volume_budget import cap_limits, volume_budget
from job_helper.infrastructure.browser.pause import pause

DEFAULT_SCROLL_STEPS = 5
DEFAULT_SCROLL_PIXELS = 800


class LinkedInOfferSource:
    """Recoge ofertas de LinkedIn; satisface `OfferSource` de forma estructural.

    La página, el freno, el ritmo y la espera entran por parámetro. Cada
    `collect` lleva su propio conjunto de IDs procesados y su presupuesto.
    """

    def __init__(
        self,
        page: BrowserPage,
        brake: RunBrake,
        pacer: HumanPacer,
        wait: Callable[[float], None] = pause,
        scroll_steps: int = DEFAULT_SCROLL_STEPS,
        scroll_pixels: int = DEFAULT_SCROLL_PIXELS,
    ) -> None:
        self._page = page
        self._brake = brake
        self._pacer = pacer
        self._wait = wait
        self._scroll_steps = scroll_steps
        self._scroll_pixels = scroll_pixels

    def collect(self, criteria: Criteria, seen_ids: frozenset[str]) -> CollectionResult:
        """Recoge las ofertas nuevas que superan el segundo filtro, en orden.

        `seen_ids` no se modifica. `RiskDetectedError` y `RunBlockedError` se
        propagan y paran todo; los fallos técnicos de la página suben tal cual.
        Devuelve las ofertas y el presupuesto final.
        """
        budget = volume_budget(cap_limits(criteria.limits))
        processed = set(seen_ids)
        offers: list[JobOffer] = []
        for target in build_search_targets(criteria):
            if budget.search_limit_reached or budget.offer_limit_reached:
                break
            budget = budget.record_search()
            cards = self._open_search(target)
            for card in cards:
                if budget.offer_limit_reached:
                    break
                if card.external_id in processed:
                    continue
                processed.add(card.external_id)
                if exclude_card(card, criteria).discarded:
                    continue
                offer = self._open_detail(card)
                budget = budget.record_offer_opened()
                if not exclude_offer(offer, criteria).discarded:
                    offers.append(offer)
        return CollectionResult(offers=tuple(offers), budget=budget)

    def _open_search(self, target: SearchTarget) -> tuple[JobOffer, ...]:
        self._page.goto(target.url)
        self._brake.observe(self._page.url, self._page.title(), self._page.frame_urls())
        if target.keywords:
            self._page.clear_search()
            self._type_keywords(target.keywords)
            self._page.submit_search()
            self._brake.observe(
                self._page.url, self._page.title(), self._page.frame_urls()
            )
        self._scroll_page()
        return extract_cards(self._page.content())

    def _type_keywords(self, keywords: str) -> None:
        for index, character in enumerate(keywords):
            if index:
                self._wait(self._pacer.keystroke_gap())
            self._page.type_character(character)

    def _scroll_page(self) -> None:
        self._wait(self._pacer.initial_wait())
        for _ in range(self._scroll_steps):
            self._page.scroll(self._scroll_pixels)
            self._wait(self._pacer.step_gap())

    def _open_detail(self, card: JobOffer) -> JobOffer:
        self._page.goto(card.url)
        self._brake.observe(self._page.url, self._page.title(), self._page.frame_urls())
        self._scroll_page()
        detail = extract_offer_detail(self._page.content())
        self._wait(self._pacer.reading_time(detail.description or ""))
        return replace(
            card,
            description=detail.description,
            hiring_contact=detail.hiring_contact,
            company_trust_signals=detail.company_trust_signals,
            company_size=detail.company_size,
            modality=detail.modality or card.modality,
            location=detail.location or card.location,
        )
