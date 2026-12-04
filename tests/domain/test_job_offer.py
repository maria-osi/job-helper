"""Oferta de LinkedIn: campos obligatorios y opcionales."""

from collections.abc import Callable

from job_helper.domain.job_offer import AnnualSalary, JobOffer
from job_helper.domain.modality import Modality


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
