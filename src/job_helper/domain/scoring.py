"""Puntuación determinista de una oferta, de 0 a 100, con aritmética entera."""

from dataclasses import dataclass

from .criteria import Criteria
from .job_offer import JobOffer
from .modality import Modality
from .seniority import Seniority, detect_seniority
from .skill_coverage import Coverage, SkillCoverage
from .text_match import contains_term

MASTERED_WEIGHT = 10
LEARNING_WEIGHT = 7

_MODALITY_SCORE = {
    Modality.REMOTE: 100,
    Modality.HYBRID: 50,
    Modality.ONSITE: 0,
    Modality.UNKNOWN: 50,
}


@dataclass(frozen=True, slots=True, kw_only=True)
class Subscores:
    stack_fit: int
    seniority: int
    modality_and_location: int
    salary: int
    company_trust: int
    company_size: int


@dataclass(frozen=True, slots=True, kw_only=True)
class ScoredOffer:
    offer: JobOffer
    subscores: Subscores
    total: int


def round_half_up(numerator: int, denominator: int) -> int:
    """Cociente entero más cercano, con la mitad hacia arriba (positivos)."""
    return (2 * numerator + denominator) // (2 * denominator)


def _stack_fit(skills: tuple[SkillCoverage, ...]) -> int:
    """Porcentaje ponderado de lo que pide la oferta que cubre el stack.

    Una habilidad valorable sin cubrir no cuenta ni en el numerador ni en el
    denominador.
    """
    counted = [s for s in skills if s.required or s.coverage is not Coverage.NONE]
    if not counted:
        return 50
    weights = {
        Coverage.FULL: MASTERED_WEIGHT,
        Coverage.PARTIAL: LEARNING_WEIGHT,
        Coverage.NONE: 0,
    }
    found = sum(weights[s.coverage] for s in counted)
    return round_half_up(100 * found, MASTERED_WEIGHT * len(counted))


def _seniority(offer: JobOffer, desired: Seniority) -> int:
    level = detect_seniority(offer.seniority) if offer.seniority else None
    if level is None:
        level = detect_seniority(offer.title)
    if level is None:
        return 50
    return 100 if level is desired else 0


def _modality_and_location(offer: JobOffer, locations: tuple[str, ...]) -> int:
    modality = _MODALITY_SCORE[offer.modality]
    place = offer.location
    located = place is not None and any(contains_term(place, p) for p in locations)
    return round_half_up(modality + (100 if located else 0), 2)


def _salary(offer: JobOffer, criteria: Criteria) -> int:
    salary = offer.salary
    value = None
    if salary is not None:
        value = salary.maximum if salary.maximum is not None else salary.minimum
    if value is None:
        return 100 if criteria.rules.missing_salary_does_not_penalize else 0
    minimum = criteria.preferences.salary.minimum
    desired = criteria.preferences.salary.desired
    if value >= desired:
        return 100
    if value < minimum:
        return 0
    return round_half_up(100 * (value - minimum), desired - minimum)


def _company_trust(offer: JobOffer, configured: tuple[str, ...]) -> int:
    if not configured:
        return 0
    present = {signal.value for signal in offer.company_trust_signals}
    found = sum(1 for signal in configured if signal in present)
    return round_half_up(100 * found, len(configured))


def _company_size(offer: JobOffer, criteria: Criteria) -> int:
    if offer.company_size is None:
        return 0
    low, high = offer.company_size
    for allowed in criteria.preferences.company_size:
        if allowed.minimum <= low and high <= allowed.maximum:
            return 100
    return 0


def score_offer(
    offer: JobOffer,
    criteria: Criteria,
    skills: tuple[SkillCoverage, ...],
) -> ScoredOffer:
    """Puntúa la oferta con la rúbrica de los criterios.

    `skills` son las habilidades que exige la oferta con su cobertura, ya juzgadas.
    """
    preferences = criteria.preferences
    subscores = Subscores(
        stack_fit=_stack_fit(skills),
        seniority=_seniority(offer, preferences.desired_seniority),
        modality_and_location=_modality_and_location(offer, preferences.locations),
        salary=_salary(offer, criteria),
        company_trust=_company_trust(offer, preferences.company_trust_signals),
        company_size=_company_size(offer, criteria),
    )
    rubric = criteria.rubric
    weighted = (
        subscores.stack_fit * rubric.stack_fit
        + subscores.seniority * rubric.seniority
        + subscores.modality_and_location * rubric.modality_and_location
        + subscores.salary * rubric.salary
        + subscores.company_trust * rubric.company_trust
        + subscores.company_size * rubric.company_size
    )
    return ScoredOffer(
        offer=offer, subscores=subscores, total=round_half_up(weighted, 100)
    )
