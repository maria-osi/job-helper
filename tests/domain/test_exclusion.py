"""Filtro de exclusión: cada fila de los escenarios 7 a 14 y 16 a 19."""

from collections.abc import Callable
from typing import Any

import pytest

from job_helper.domain.criteria import (
    Criteria,
    Exclusions,
    Limits,
    Preferences,
    Rules,
    SalaryPreference,
)
from job_helper.domain.exclusion import (
    ExclusionDecision,
    exclude_card,
    exclude_offer,
    exclude_unreliable,
)
from job_helper.domain.job_offer import (
    AnnualSalary,
    JobOffer,
    ListingStatus,
    TrustSignal,
)
from job_helper.domain.modality import Modality
from job_helper.domain.seniority import Seniority

OfferFactory = Callable[..., JobOffer]
CriteriaFactory = Callable[..., Criteria]
ExclusionsFactory = Callable[..., Exclusions]

KEPT = ExclusionDecision(discarded=False, rule="")


def discarded(rule: str) -> ExclusionDecision:
    return ExclusionDecision(discarded=True, rule=rule)


def test_baseline_offer_is_kept(offer: OfferFactory, criteria: CriteriaFactory) -> None:
    assert exclude_offer(offer(), criteria()) == KEPT


@pytest.mark.parametrize(
    ("title", "term", "expected"),
    [
        ("Internal tools", "intern", KEPT),
        ("Intern", "intern", discarded("title_words")),
        ("Prácticas de verano", "prácticas", discarded("title_words")),
        ("PRACTICAS", "prácticas", discarded("title_words")),
        ("Desarrollador backend", "", KEPT),
    ],
)
def test_title_words_match_whole_word(
    offer: OfferFactory,
    criteria: CriteriaFactory,
    exclusions: ExclusionsFactory,
    title: str,
    term: str,
    expected: ExclusionDecision,
) -> None:
    result = exclude_offer(
        offer(title=title), criteria(exclusions=exclusions(title_words=(term,)))
    )
    assert result == expected


@pytest.mark.parametrize(
    ("title", "description", "expected"),
    [
        (
            "Desarrollador backend",
            "Puesto sin remunerar durante el primer mes.",
            discarded("description_words"),
        ),
        ("sin remunerar", "APIs HTTP en Python.", KEPT),
        ("Desarrollador backend", None, KEPT),
    ],
)
def test_description_words_ignore_the_title(
    offer: OfferFactory,
    criteria: CriteriaFactory,
    exclusions: ExclusionsFactory,
    title: str,
    description: str | None,
    expected: ExclusionDecision,
) -> None:
    result = exclude_offer(
        offer(title=title, description=description),
        criteria(exclusions=exclusions(description_words=("sin remunerar",))),
    )
    assert result == expected


@pytest.mark.parametrize(
    ("title", "description", "term", "expected"),
    [
        ("Desarrollador backend", "experiencia con PHPUnit", "PHP", KEPT),
        (
            "Desarrollador backend",
            "experiencia con PHP",
            "PHP",
            discarded("technologies"),
        ),
        (
            "experiencia en .NET",
            "APIs HTTP en Python.",
            ".NET",
            discarded("technologies"),
        ),
        ("ASP.NET", "APIs HTTP en Python.", ".NET", KEPT),
        (
            "Desarrollador COBOL",
            "APIs HTTP en Python.",
            "cobol",
            discarded("technologies"),
        ),
        (
            "Desarrollador backend",
            "Se usa COBOL a diario.",
            "cobol",
            discarded("technologies"),
        ),
    ],
)
def test_technologies_match_title_and_description(
    offer: OfferFactory,
    criteria: CriteriaFactory,
    exclusions: ExclusionsFactory,
    title: str,
    description: str,
    term: str,
    expected: ExclusionDecision,
) -> None:
    result = exclude_offer(
        offer(title=title, description=description),
        criteria(exclusions=exclusions(technologies=(term,))),
    )
    assert result == expected


@pytest.mark.parametrize(
    ("field", "value", "list_name", "term", "expected"),
    [
        ("seniority", "Director", "seniority", "director", discarded("seniority")),
        ("seniority", "Subdirector", "seniority", "director", KEPT),
        ("seniority", None, "seniority", "director", KEPT),
        (
            "company",
            "ejemplo seleccion s.a.",
            "companies",
            "Ejemplo Selección S.A.",
            discarded("companies"),
        ),
        (
            "sector",
            "Juego de azar",
            "sectors",
            "juego de azar",
            discarded("sectors"),
        ),
        ("sector", None, "sectors", "juego de azar", KEPT),
        (
            "contract_type",
            "Autónomo",
            "contract_types",
            "autónomo",
            discarded("contract_types"),
        ),
        ("contract_type", None, "contract_types", "autónomo", KEPT),
    ],
)
def test_seniority_company_sector_and_contract(
    offer: OfferFactory,
    criteria: CriteriaFactory,
    exclusions: ExclusionsFactory,
    field: str,
    value: str | None,
    list_name: str,
    term: str,
    expected: ExclusionDecision,
) -> None:
    result = exclude_offer(
        offer(**{field: value}),
        criteria(exclusions=exclusions(**{list_name: (term,)})),
    )
    assert result == expected


def test_first_matching_rule_wins(
    offer: OfferFactory, criteria: CriteriaFactory, exclusions: ExclusionsFactory
) -> None:
    result = exclude_offer(
        offer(title="prácticas cobol"),
        criteria(
            exclusions=exclusions(title_words=("prácticas",), technologies=("cobol",))
        ),
    )
    assert result == discarded("title_words")


@pytest.mark.parametrize(
    ("title", "description", "accepted", "expected"),
    [
        (
            "Desarrollador backend",
            "experiencia en el mercado francés",
            ("español", "inglés", "alemán"),
            discarded("language"),
        ),
        (
            "Desarrollador backend",
            "italiano nativo",
            ("español", "inglés", "alemán"),
            discarded("language"),
        ),
        ("Desarrollador backend", "de Madrid", ("español", "inglés", "alemán"), KEPT),
        (
            "Desarrollador backend",
            "empresa francesa",
            ("español", "inglés", "alemán"),
            KEPT,
        ),
        (
            "Desarrollador backend",
            "french market",
            ("español", "inglés", "alemán"),
            discarded("language"),
        ),
        (
            "Desarrollador backend",
            "español e italiano",
            ("español", "inglés", "alemán"),
            discarded("language"),
        ),
        (
            "mercado francés",
            "APIs HTTP en Python.",
            ("español", "inglés", "alemán"),
            discarded("language"),
        ),
        ("Desarrollador backend", None, ("español", "inglés", "alemán"), KEPT),
        (
            "Desarrollador backend",
            "German daily",
            ("español", "inglés"),
            discarded("language"),
        ),
    ],
)
def test_unaccepted_language_discards(
    offer: OfferFactory,
    criteria: CriteriaFactory,
    title: str,
    description: str | None,
    accepted: tuple[str, ...],
    expected: ExclusionDecision,
) -> None:
    result = exclude_offer(
        offer(title=title, description=description),
        criteria(accepted_languages=accepted),
    )
    assert result == expected


@pytest.mark.parametrize(
    ("description", "accepted"),
    [
        ("English and Spanish", ("español", "inglés", "alemán")),
        ("se requiere alemán", ("español", "inglés", "alemán")),
        ("se habla castellano", ("castellano",)),
        ("mercado francés", ("español", "inglés", "alemán", "francés")),
    ],
)
def test_accepted_language_names_are_kept(
    offer: OfferFactory,
    criteria: CriteriaFactory,
    description: str,
    accepted: tuple[str, ...],
) -> None:
    result = exclude_offer(
        offer(description=description), criteria(accepted_languages=accepted)
    )
    assert result == KEPT


@pytest.mark.parametrize(
    ("modality", "location", "cities", "expected"),
    [
        (Modality.ONSITE, "Barcelona", ("Madrid",), discarded("modality")),
        (Modality.HYBRID, "Barcelona", ("Madrid",), discarded("modality")),
        (Modality.HYBRID, "Madrid", ("Madrid",), KEPT),
        (Modality.ONSITE, "Madrid", ("Madrid",), KEPT),
        (Modality.REMOTE, "Barcelona", ("Madrid",), KEPT),
        (Modality.UNKNOWN, "Barcelona", ("Madrid",), KEPT),
        (Modality.ONSITE, None, ("Madrid",), discarded("modality")),
        (Modality.ONSITE, "madrid", ("Madrid",), KEPT),
        (Modality.ONSITE, "Madridejos", ("Madrid",), discarded("modality")),
        (Modality.ONSITE, "Madrid, España", ("Madrid",), KEPT),
        (Modality.ONSITE, "Madrid", (), discarded("modality")),
    ],
)
def test_modality_filter(
    offer: OfferFactory,
    criteria: CriteriaFactory,
    modality: Modality,
    location: str | None,
    cities: tuple[str, ...],
    expected: ExclusionDecision,
) -> None:
    base = criteria()
    preferences = Preferences(
        locations=cities,
        salary=base.preferences.salary,
        modality=Modality.REMOTE,
        desired_seniority=base.preferences.desired_seniority,
        company_size=base.preferences.company_size,
        company_trust_signals=base.preferences.company_trust_signals,
    )
    result = exclude_offer(
        offer(modality=modality, location=location), criteria(preferences=preferences)
    )
    assert result == expected


@pytest.mark.parametrize(
    ("salary", "expected"),
    [
        (AnnualSalary(minimum=30000, maximum=35999), discarded("salary")),
        (AnnualSalary(minimum=36000, maximum=36000), KEPT),
        (AnnualSalary(minimum=None, maximum=50000), KEPT),
        (AnnualSalary(minimum=40000, maximum=None), KEPT),
        (None, KEPT),
    ],
)
def test_salary_filter(
    offer: OfferFactory,
    criteria: CriteriaFactory,
    salary: AnnualSalary | None,
    expected: ExclusionDecision,
) -> None:
    result = exclude_offer(offer(salary=salary), criteria())
    assert result == expected


def test_required_languages_are_not_applied(
    offer: OfferFactory, criteria: CriteriaFactory, exclusions: ExclusionsFactory
) -> None:
    result = exclude_offer(
        offer(description="Se requiere alemán"),
        criteria(exclusions=exclusions(required_languages=("alemán",))),
    )
    assert result == KEPT


def test_scoring_data_does_not_change_the_decision(
    offer: OfferFactory, criteria: CriteriaFactory
) -> None:
    base = criteria()
    changes: dict[str, Any] = {
        "searches": (),
        "limits": Limits(
            max_searches=base.limits.max_searches,
            max_offers_opened=base.limits.max_offers_opened,
            max_profiles_visited=base.limits.max_profiles_visited,
            fit_threshold=100,
        ),
        "preferences": Preferences(
            locations=base.preferences.locations,
            salary=SalaryPreference(
                minimum=base.preferences.salary.minimum,
                desired=base.preferences.salary.desired,
            ),
            modality=Modality.ONSITE,
            desired_seniority=Seniority.SENIOR,
            company_size=(),
            company_trust_signals=(),
        ),
        "rules": Rules(
            missing_salary_does_not_penalize=False, company_trust_signals=()
        ),
    }
    result = exclude_offer(offer(), criteria(**changes))
    assert result == KEPT


@pytest.mark.parametrize(
    ("title", "company", "list_name", "term", "rule"),
    [
        (
            "Prácticas de verano",
            "Ejemplo Software S.L.",
            "title_words",
            "prácticas",
            "title_words",
        ),
        (
            "Desarrollador backend",
            "Ejemplo Selección S.A.",
            "companies",
            "ejemplo selección s.a.",
            "companies",
        ),
    ],
)
def test_exclude_card_discards_title_words_and_companies(
    offer: OfferFactory,
    criteria: CriteriaFactory,
    exclusions: ExclusionsFactory,
    title: str,
    company: str,
    list_name: str,
    term: str,
    rule: str,
) -> None:
    result = exclude_card(
        offer(title=title, company=company),
        criteria(exclusions=exclusions(**{list_name: (term,)})),
    )
    assert result == discarded(rule)


@pytest.mark.parametrize(
    ("title", "exclusion_field", "term"),
    [
        ("Desarrollador COBOL", "technologies", "cobol"),
        ("Backend developer", "technologies", "backend"),
    ],
)
def test_exclude_card_keeps_card_that_exclude_offer_discards(
    offer: OfferFactory,
    criteria: CriteriaFactory,
    exclusions: ExclusionsFactory,
    title: str,
    exclusion_field: str,
    term: str,
) -> None:
    card = offer(title=title, description=None)
    rules = criteria(exclusions=exclusions(**{exclusion_field: (term,)}))

    assert exclude_offer(card, rules) == discarded("technologies")
    assert exclude_card(card, rules) == KEPT


def test_exclude_card_keeps_card_in_unaccepted_language(
    offer: OfferFactory, criteria: CriteriaFactory
) -> None:
    card = offer(title="mercado francés", description=None)
    rules = criteria(accepted_languages=("español", "inglés", "alemán"))

    assert exclude_offer(card, rules) == discarded("language")
    assert exclude_card(card, rules) == KEPT


def test_exclude_card_keeps_card_with_other_modality_and_location(
    offer: OfferFactory, criteria: CriteriaFactory
) -> None:
    card = offer(modality=Modality.ONSITE, location="Barcelona")
    base = criteria()
    preferences = Preferences(
        locations=("Madrid",),
        salary=base.preferences.salary,
        modality=Modality.REMOTE,
        desired_seniority=base.preferences.desired_seniority,
        company_size=base.preferences.company_size,
        company_trust_signals=base.preferences.company_trust_signals,
    )
    rules = criteria(preferences=preferences)

    assert exclude_offer(card, rules) == discarded("modality")
    assert exclude_card(card, rules) == KEPT


def test_exclude_card_title_words_win_over_companies(
    offer: OfferFactory, criteria: CriteriaFactory, exclusions: ExclusionsFactory
) -> None:
    result = exclude_card(
        offer(title="Prácticas", company="Ejemplo Software S.L."),
        criteria(
            exclusions=exclusions(
                title_words=("prácticas",), companies=("Ejemplo Software S.L.",)
            )
        ),
    )
    assert result == discarded("title_words")


def test_exclude_card_without_clear_rules_keeps_everything(
    offer: OfferFactory, criteria: CriteriaFactory, exclusions: ExclusionsFactory
) -> None:
    rules = criteria(
        exclusions=exclusions(technologies=("python",), description_words=("x",))
    )
    for title in ("Prácticas", "Desarrollador Python", "Intern"):
        assert exclude_card(offer(title=title), rules) == KEPT


MUST_MENTION = ("IA", "machine learning")


def test_must_mention_discards_offer_without_terms(
    offer: OfferFactory, criteria: CriteriaFactory
) -> None:
    result = exclude_offer(
        offer(title="Desarrollador backend", description="APIs HTTP en Python."),
        criteria(must_mention=MUST_MENTION),
    )
    assert result == discarded("must_mention")


@pytest.mark.parametrize(
    ("title", "description"),
    [
        ("Ingeniero de IA", "APIs HTTP en Python."),
        ("Desarrollador backend", "Trabajarás con machine learning en producción."),
        ("Desarrollador backend", "Experiencia en ia generativa."),
    ],
    ids=["title", "description", "case_insensitive"],
)
def test_must_mention_keeps_offer_with_term_in_title_or_description(
    offer: OfferFactory, criteria: CriteriaFactory, title: str, description: str
) -> None:
    result = exclude_offer(
        offer(title=title, description=description),
        criteria(must_mention=MUST_MENTION),
    )
    assert result == KEPT


@pytest.mark.parametrize(
    ("title", "description"),
    [
        ("Desarrollador backend", "Trabajo en ÁREA de la logística."),
        ("Desarrollador IAM", "Gestión de identidades."),
    ],
    ids=["inside_description_word", "inside_title_word"],
)
def test_must_mention_requires_whole_word(
    offer: OfferFactory, criteria: CriteriaFactory, title: str, description: str
) -> None:
    result = exclude_offer(
        offer(title=title, description=description),
        criteria(must_mention=("IA",)),
    )
    assert result == discarded("must_mention")


@pytest.mark.parametrize(
    ("terms", "description"),
    [
        ((), "APIs HTTP en Python."),
        (MUST_MENTION, None),
        (MUST_MENTION, ""),
    ],
    ids=["empty_list", "no_description", "empty_description"],
)
def test_must_mention_does_not_discard_when_empty_or_without_description(
    offer: OfferFactory,
    criteria: CriteriaFactory,
    terms: tuple[str, ...],
    description: str | None,
) -> None:
    result = exclude_offer(offer(description=description), criteria(must_mention=terms))
    assert result == KEPT


@pytest.mark.parametrize("term", ["", "   "])
def test_must_mention_blank_term_matches_nothing(
    offer: OfferFactory, criteria: CriteriaFactory, term: str
) -> None:
    result = exclude_offer(offer(), criteria(must_mention=(term,)))
    assert result == discarded("must_mention")


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (ListingStatus.CLOSED, discarded("closed")),
        (ListingStatus.TO_VERIFY, KEPT),
        (ListingStatus.OPEN, KEPT),
        (None, KEPT),
    ],
)
def test_exclude_unreliable_by_listing_status(
    offer: OfferFactory, status: ListingStatus | None, expected: ExclusionDecision
) -> None:
    assert exclude_unreliable(offer(listing_status=status)) == expected


def test_exclude_unreliable_discards_agency_signal(offer: OfferFactory) -> None:
    signals = (TrustSignal.VERIFIED_PAGE, TrustSignal.RECRUITMENT_AGENCY_OR_CONSULTANCY)

    assert exclude_unreliable(offer(company_trust_signals=signals)) == discarded(
        "agency"
    )


def test_exclude_unreliable_other_signals_are_kept(offer: OfferFactory) -> None:
    signals = (TrustSignal.VERIFIED_PAGE, TrustSignal.REPOST)

    assert exclude_unreliable(offer(company_trust_signals=signals)) == KEPT


def test_exclude_unreliable_closed_wins_over_agency(offer: OfferFactory) -> None:
    decision = exclude_unreliable(
        offer(
            listing_status=ListingStatus.CLOSED,
            company_trust_signals=(TrustSignal.RECRUITMENT_AGENCY_OR_CONSULTANCY,),
        )
    )

    assert decision == discarded("closed")


def test_offer_has_default_source_status_and_note(offer: OfferFactory) -> None:
    built = offer()

    assert (built.source, built.listing_status, built.note) == ("linkedin", None, None)
