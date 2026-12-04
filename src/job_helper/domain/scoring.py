"""Puntuación determinista de una oferta entre 0 y 100."""

import re
from dataclasses import dataclass

from .criteria import Criteria
from .job_offer import JobOffer
from .modality import Modality
from .text_match import contains_term, normalize

_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_TERM_SEPARATOR = re.compile(r",|\s+y\s+", re.IGNORECASE)
_SENIORITY_TERMS = {
    "junior": ("junior", "jr"),
    "mid": ("mid",),
    "senior": ("senior", "sr"),
}


@dataclass(frozen=True, slots=True, kw_only=True)
class ProfileTerms:
    mastered: tuple[str, ...]
    learning: tuple[str, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class OfferScore:
    stack_fit: int
    seniority: int
    modality_and_location: int
    salary: int
    company_trust: int
    company_size: int
    total: int


def extract_profile_terms(profile: str) -> ProfileTerms:
    """Extrae términos de «Dominado» y «En aprendizaje» sin cambiar el perfil."""
    sections: dict[str, list[str]] = {}
    current: str | None = None
    level = 0
    for line in profile.splitlines():
        match = _HEADING.match(line)
        if match:
            heading_level = len(match.group(1))
            heading = normalize(match.group(2))
            if heading in {"dominado", "en aprendizaje"}:
                current = heading
                level = heading_level
                sections.setdefault(heading, [])
            elif current is not None and heading_level <= level:
                current = None
            continue
        if current is not None:
            sections[current].append(line)
    return ProfileTerms(
        mastered=_split_terms(" ".join(sections.get("dominado", []))),
        learning=_split_terms(" ".join(sections.get("en aprendizaje", []))),
    )


def score_offer(
    offer: JobOffer, criteria: Criteria, profile: ProfileTerms
) -> OfferScore:
    """Calcula las seis subpuntuaciones y el total ponderado."""
    values = {
        "stack_fit": _stack_fit(offer, profile),
        "seniority": _seniority(offer, criteria),
        "modality_and_location": _modality_and_location(offer, criteria),
        "salary": _salary(offer, criteria),
        "company_trust": _company_trust(offer, criteria),
        "company_size": _company_size(offer, criteria),
    }
    rubric = criteria.rubric
    weighted = sum(values[name] * getattr(rubric, name) for name in values)
    return OfferScore(**values, total=(weighted + 50) // 100)


def _split_terms(value: str) -> tuple[str, ...]:
    terms: list[str] = []
    seen: set[str] = set()
    for item in _TERM_SEPARATOR.split(value):
        term = item.strip(" \t\r\n.-–—;:•*")
        key = normalize(term)
        if key and key not in seen:
            seen.add(key)
            terms.append(term)
    return tuple(terms)


def _stack_fit(offer: JobOffer, profile: ProfileTerms) -> int:
    text = f"{offer.title}\n{offer.description or ''}"
    weights: dict[str, tuple[str, int]] = {}
    for term in profile.learning:
        weights[normalize(term)] = (term, 7)
    for term in profile.mastered:
        weights[normalize(term)] = (term, 10)
    total = sum(weight for _, weight in weights.values())
    if total == 0:
        return 0
    found = sum(
        weight for term, weight in weights.values() if contains_term(text, term)
    )
    return (found * 100 + total // 2) // total


def _seniority(offer: JobOffer, criteria: Criteria) -> int:
    detected = _detect_seniority(offer.seniority or "") or _detect_seniority(
        offer.title
    )
    if detected is None:
        return 50
    return 100 if detected == criteria.preferences.desired_seniority else 0


def _detect_seniority(value: str) -> str | None:
    for level, terms in _SENIORITY_TERMS.items():
        if any(contains_term(value, term) for term in terms):
            return level
    return None


def _modality_and_location(offer: JobOffer, criteria: Criteria) -> int:
    modality_score = {
        Modality.REMOTE: 100,
        Modality.HYBRID: 50,
        Modality.ONSITE: 0,
        Modality.UNKNOWN: 50,
    }[offer.modality]
    location = offer.location or ""
    location_score = (
        100
        if any(
            contains_term(location, expected)
            for expected in criteria.preferences.locations
        )
        else 0
    )
    return (modality_score + location_score) // 2


def _salary(offer: JobOffer, criteria: Criteria) -> int:
    if offer.salary is None:
        return 100 if criteria.rules.missing_salary_does_not_penalize else 0
    value = offer.salary.maximum
    if value is None:
        value = offer.salary.minimum
    if value is None:
        return 100 if criteria.rules.missing_salary_does_not_penalize else 0
    preference = criteria.preferences.salary
    if value < preference.minimum:
        return 0
    if value >= preference.desired or preference.desired <= preference.minimum:
        return 100
    numerator = (value - preference.minimum) * 100
    denominator = preference.desired - preference.minimum
    return (numerator + denominator // 2) // denominator


def _company_trust(offer: JobOffer, criteria: Criteria) -> int:
    configured = set(criteria.preferences.company_trust_signals)
    if not configured:
        return 0
    present = {signal.value for signal in offer.company_trust_signals}
    return (len(configured & present) * 100 + len(configured) // 2) // len(configured)


def _company_size(offer: JobOffer, criteria: Criteria) -> int:
    if offer.company_size is None:
        return 0
    minimum, maximum = offer.company_size
    return (
        100
        if any(
            expected.minimum <= minimum and maximum <= expected.maximum
            for expected in criteria.preferences.company_size
        )
        else 0
    )
