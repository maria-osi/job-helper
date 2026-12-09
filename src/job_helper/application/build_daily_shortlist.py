"""Caso de uso: la lista diaria de ofertas que mejor encajan."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from job_helper.application.criteria_source import CriteriaSource
from job_helper.application.offer_catalog import OfferCatalog
from job_helper.application.offer_source import OfferSource
from job_helper.application.offer_state_store import OfferStateStore
from job_helper.application.profile_source import ProfileSource
from job_helper.application.run_brake import RunBrake
from job_helper.application.run_log import RunResult
from job_helper.application.semantic_memory import MemorizedOffer, SemanticMemory
from job_helper.application.technology_extractor import TechnologyExtractor
from job_helper.domain.cataloged_offer import CatalogedOffer
from job_helper.domain.offer_state import OfferState
from job_helper.domain.profile_terms import extract_stack_text
from job_helper.domain.scoring import ScoredOffer, score_offer

SHORTLIST_SIZE = 5


@dataclass(frozen=True)
class Run:
    """Freno y fuente de una ejecución; comparten instancia de freno."""

    brake: RunBrake
    source: OfferSource


def build_daily_shortlist(
    *,
    criteria_source: CriteriaSource,
    profile_source: ProfileSource,
    state: OfferStateStore,
    memory: SemanticMemory,
    catalog: OfferCatalog,
    extractor: TechnologyExtractor,
    clock: Callable[[], datetime],
    new_run: Callable[[], Run],
) -> Callable[[], tuple[ScoredOffer, ...]]:
    def execute() -> tuple[ScoredOffer, ...]:
        criteria = criteria_source.read()
        profile = profile_source.read()
        run = new_run()
        known = state.load_known_ids()
        run.brake.start(criteria.limits)
        collected = run.source.collect(criteria, known)
        run.brake.finish(RunResult.COMPLETED)

        stack = extract_stack_text(profile)
        threshold = criteria.limits.fit_threshold
        new_offers = [o for o in collected.offers if o.external_id not in known]
        # Se extrae todo el lote antes de guardar nada: si falla, no queda
        # memoria, catálogo ni estado a medias.
        judgments = {
            o.external_id: extractor.extract(o.title, o.description, stack)
            for o in new_offers
        }
        scored = [
            score_offer(o, criteria, judgments[o.external_id]) for o in new_offers
        ]
        passing = [s for s in scored if s.total >= threshold]
        shortlist = tuple(
            sorted(passing, key=lambda s: s.total, reverse=True)[:SHORTLIST_SIZE]
        )

        memory.save_profile(profile)
        for item in scored:
            offer = item.offer
            memory.save_offer(
                MemorizedOffer(
                    external_id=offer.external_id,
                    title=offer.title,
                    company=offer.company,
                    url=offer.url,
                    description=offer.description,
                    total=item.total,
                )
            )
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
                    saved_at=clock(),
                    technologies=tuple(j.skill for j in judgments[offer.external_id]),
                    skills=judgments[offer.external_id],
                )
            )
            state.mark_state(offer.external_id, OfferState.VISTO)
        return shortlist

    return execute
