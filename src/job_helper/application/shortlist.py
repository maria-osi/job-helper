"""Valores que el scoring entrega a las salidas de la shortlist."""

from dataclasses import dataclass

from job_helper.domain.job_offer import JobOffer
from job_helper.domain.scoring import OfferScore


@dataclass(frozen=True, slots=True, kw_only=True)
class ShortlistItem:
    offer: JobOffer
    score: OfferScore
