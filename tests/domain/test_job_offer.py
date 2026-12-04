"""Oferta de LinkedIn: campos obligatorios y opcionales."""

from collections.abc import Callable

from job_helper.domain.job_offer import AnnualSalary, JobOffer, TrustSignal
from job_helper.domain.modality import Modality
from job_helper.domain.offer_origin import OfferOrigin


def test_job_offer_optional_fields_stay_empty(
    offer: Callable[..., JobOffer],
) -> None:
    bare = offer(
        modality=Modality.UNKNOWN,
        location=None,
        description=None,
        salary=None,
        seniority=None,
        contract_type=None,
        sector=None,
    )
    full = offer(
        salary=AnnualSalary(minimum=36000, maximum=50000),
        location="Madrid",
        description="APIs HTTP en Python.",
        seniority="mid",
        contract_type="indefinido",
        sector="software",
    )

    assert bare.linkedin_id == "1001"
    assert bare.title == "Desarrollador backend"
    assert bare.company == "Ejemplo Software S.L."
    assert bare.modality == "unknown"
    assert bare.url == "https://www.linkedin.com/jobs/view/1001"
    assert bare.location is None
    assert bare.description is None
    assert bare.salary is None
    assert bare.seniority is None
    assert bare.contract_type is None
    assert bare.sector is None
    assert full.salary is not None
    assert full.salary.minimum == 36000
    assert full.salary.maximum == 50000
    assert full.location == "Madrid"
    assert full.description == "APIs HTTP en Python."
    assert full.seniority == "mid"
    assert full.contract_type == "indefinido"
    assert full.sector == "software"
    assert set(Modality) == {
        Modality.REMOTE,
        Modality.HYBRID,
        Modality.ONSITE,
        Modality.UNKNOWN,
    }
    assert Modality.REMOTE == "remote"
    assert Modality.HYBRID == "hybrid"
    assert Modality.ONSITE == "onsite"
    assert Modality.UNKNOWN == "unknown"


def test_new_fields_default_to_compatible_values(
    offer: Callable[..., JobOffer],
) -> None:
    plain = offer()

    assert plain.hiring_contact is None
    assert plain.company_trust_signals == ()
    assert plain.company_size is None


def test_new_fields_hold_given_values(offer: Callable[..., JobOffer]) -> None:
    rich = offer(
        hiring_contact="Ana Ejemplo",
        company_trust_signals=(TrustSignal.VERIFIED_PAGE, TrustSignal.REPOST),
        company_size=(51, 200),
    )

    assert rich.hiring_contact == "Ana Ejemplo"
    assert rich.company_trust_signals == (
        TrustSignal.VERIFIED_PAGE,
        TrustSignal.REPOST,
    )
    assert rich.company_size == (51, 200)


def test_trust_signal_identifiers() -> None:
    assert {signal.value for signal in TrustSignal} == {
        "verified_page",
        "employee_count",
        "company_age",
        "recruitment_agency_or_consultancy",
        "repost",
    }
    assert TrustSignal.VERIFIED_PAGE == "verified_page"
    assert TrustSignal("repost") is TrustSignal.REPOST


def test_offer_has_global_identity_without_breaking_linkedin_id(
    offer: Callable[..., JobOffer],
) -> None:
    linkedin = offer()
    infojobs = offer(
        linkedin_id="ij-1",
        external_id="ij-1",
        source=OfferOrigin.INFOJOBS,
        url="https://www.infojobs.net/oferta/ij-1",
    )

    assert linkedin.source_id == "1001"
    assert linkedin.identity == "linkedin:1001"
    assert infojobs.linkedin_id == "ij-1"
    assert infojobs.source_id == "ij-1"
    assert infojobs.identity == "infojobs:ij-1"
