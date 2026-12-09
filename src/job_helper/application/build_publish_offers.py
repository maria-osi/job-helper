"""Caso de uso: puntúa las ofertas de una fuente y publica las que encajan."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from job_helper.application.criteria_source import CriteriaSource
from job_helper.application.offer_catalog import OfferCatalog
from job_helper.application.offer_source import OfferSource
from job_helper.application.offer_state_store import OfferStateStore
from job_helper.application.profile_source import ProfileSource
from job_helper.application.shortlist_publisher import (
    ShortlistEntry,
    ShortlistPublisher,
    ShortlistPublishError,
)
from job_helper.application.technology_extractor import TechnologyExtractor
from job_helper.domain.cataloged_offer import CatalogedOffer
from job_helper.domain.exclusion import exclude_offer, exclude_unreliable
from job_helper.domain.job_offer import ListingStatus
from job_helper.domain.offer_state import OfferState
from job_helper.domain.profile_terms import extract_stack_text
from job_helper.domain.scoring import ScoredOffer, score_offer

TO_VERIFY_NOTE = "Por verificar"


@dataclass(frozen=True, slots=True, kw_only=True)
class PublishSummary:
    """Recuentos de una ejecución; no lleva datos de ofertas."""

    read: int
    skipped: int
    discarded: int
    scored: int
    created: int
    already_present: int


def _compose_note(item: ScoredOffer) -> str | None:
    offer = item.offer
    parts = []
    if offer.listing_status is ListingStatus.TO_VERIFY:
        parts.append(TO_VERIFY_NOTE)
    if offer.note:
        parts.append(offer.note)
    return "; ".join(parts) or None


def build_publish_offers(
    *,
    criteria_source: CriteriaSource,
    profile_source: ProfileSource,
    state: OfferStateStore,
    catalog: OfferCatalog,
    extractor: TechnologyExtractor,
    publisher: ShortlistPublisher,
    source: OfferSource,
    clock: Callable[[], datetime],
) -> Callable[[], PublishSummary]:
    def execute() -> PublishSummary:
        criteria = criteria_source.read()
        profile = profile_source.read()
        known = state.load_known_ids()
        collected = source.collect(criteria, known)

        # Quitar las conocidas es de este caso de uso: la fuente no las filtra.
        candidates = [o for o in collected.offers if o.external_id not in known]
        kept = [
            o
            for o in candidates
            if not exclude_unreliable(o).discarded
            and not exclude_offer(o, criteria).discarded
        ]
        discarded = len(candidates) - len(kept)

        stack = extract_stack_text(profile)
        # Se extrae todo el lote antes de guardar nada: si falla, no queda
        # catálogo ni estado a medias.
        judgments = {
            o.external_id: extractor.extract(o.title, o.description, stack)
            for o in kept
        }
        scored = [score_offer(o, criteria, judgments[o.external_id]) for o in kept]
        # Sin tope: el corte es solo el umbral de los criterios.
        chosen = sorted(
            (s for s in scored if s.total >= criteria.limits.fit_threshold),
            key=lambda s: s.total,
            reverse=True,
        )
        chosen_ids = {s.offer.external_id for s in chosen}

        now = clock()
        for item in scored:
            offer = item.offer
            catalog.save(
                CatalogedOffer(
                    external_id=offer.external_id,
                    title=offer.title,
                    company=offer.company,
                    url=offer.url,
                    modality=offer.modality,
                    salary=offer.salary,
                    description=offer.description,
                    subscores=item.subscores,
                    total=item.total,
                    saved_at=now,
                    technologies=tuple(j.skill for j in judgments[offer.external_id]),
                    skills=judgments[offer.external_id],
                )
            )
            if offer.external_id not in chosen_ids:
                state.mark_state(offer.external_id, OfferState.VISTO)

        entries = tuple(
            ShortlistEntry(
                day=now.date(),
                title=s.offer.title,
                company=s.offer.company,
                location=s.offer.location,
                modality=s.offer.modality,
                url=s.offer.url,
                source=s.offer.source,
                external_id=s.offer.external_id,
                total=s.total,
                position=position,
                subscores=s.subscores,
                signals=s.offer.company_trust_signals,
                note=_compose_note(s),
            )
            for position, s in enumerate(chosen, start=1)
        )
        try:
            result = publisher.publish(entries)
        except ShortlistPublishError as error:
            # Solo pasan a `visto` las de los lotes ya publicados; el resto se
            # reintenta en la siguiente ejecución.
            published = set(error.published_urls)
            for entry in entries:
                if entry.url in published:
                    state.mark_state(entry.external_id, OfferState.VISTO)
            raise
        for entry in entries:
            state.mark_state(entry.external_id, OfferState.VISTO)

        return PublishSummary(
            read=len(collected.offers),
            skipped=collected.skipped,
            discarded=discarded,
            scored=len(scored),
            created=result.created,
            already_present=result.already_present,
        )

    return execute
