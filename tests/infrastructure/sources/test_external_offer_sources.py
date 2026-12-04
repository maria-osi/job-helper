"""Adaptadores externos con JSON ficticio y sin red."""

from collections.abc import Callable, Mapping

from job_helper.application.external_sources import AtsBoard
from job_helper.domain.criteria import Criteria
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.modality import Modality
from job_helper.domain.offer_origin import OfferOrigin
from job_helper.infrastructure.sources.ats_offer_source import AtsOfferSource
from job_helper.infrastructure.sources.infojobs_offer_source import InfoJobsOfferSource


class FakeClient:
    def __init__(self, responses: list[object]) -> None:
        self.responses = iter(responses)
        self.calls: list[dict[str, object]] = []

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        body: object | None = None,
    ) -> object:
        self.calls.append(
            {"method": method, "url": url, "headers": headers, "body": body}
        )
        return next(self.responses)


def test_infojobs_searches_reads_detail_and_filters_seen_identity(
    criteria: Callable[..., Criteria],
) -> None:
    listed = {
        "offers": [
            {
                "id": "ij-1",
                "title": "Backend Python Developer",
                "link": "https://www.infojobs.net/oferta/ij-1",
                "city": "Madrid",
                "province": {"value": "Madrid"},
                "author": {"name": "Empresa Ejemplo"},
                "teleworking": {"value": "Teletrabajo"},
                "salaryMin": {"value": "36.000 €"},
                "salaryMax": {"value": "50.000 €"},
            },
            {
                "id": "ij-seen",
                "title": "Otra oferta",
                "link": "https://www.infojobs.net/oferta/ij-seen",
                "author": {"name": "Otra"},
            },
        ]
    }
    detail = {
        "description": "<p>APIs HTTP en Python.</p>",
        "profile": {"name": "Empresa Ejemplo"},
        "contractType": {"value": "Indefinido"},
        "experienceMin": {"value": "2 años"},
        "category": {"value": "Informática"},
    }
    client = FakeClient([listed, detail])
    source = InfoJobsOfferSource(
        client,
        client_id="client",
        client_secret="secret",
        list_url="https://infojobs.test/api/9/offer",
        detail_url="https://infojobs.test/api/7/offer",
    )

    result = source.collect(criteria(), frozenset({"infojobs:ij-seen"}))

    assert [offer.identity for offer in result.offers] == ["infojobs:ij-1"]
    found = result.offers[0]
    assert found.description == "APIs HTTP en Python."
    assert found.modality is Modality.REMOTE
    assert found.salary is not None
    assert found.salary.minimum == 36000
    assert found.salary.maximum == 50000
    assert result.budget.searches == 1
    assert result.budget.offers_opened == 1
    assert len(client.calls) == 2
    assert client.calls[0]["headers"] == {"Authorization": "Basic Y2xpZW50OnNlY3JldA=="}
    assert "poblacion%3A%22Madrid%22" in str(client.calls[0]["url"])


def test_ats_reads_greenhouse_lever_and_ashby_in_board_order(
    criteria: Callable[..., Criteria],
) -> None:
    greenhouse = {
        "jobs": [
            {
                "id": 101,
                "title": "Python Engineer",
                "absolute_url": "https://boards.greenhouse.io/acme/jobs/101",
                "location": {"name": "Remote, Spain"},
                "content": "<p>Build APIs.</p>",
            }
        ]
    }
    lever = [
        {
            "id": "lev-1",
            "text": "Automation Engineer",
            "hostedUrl": "https://jobs.lever.co/beta/lev-1",
            "workplaceType": "hybrid",
            "descriptionPlain": "Automate workflows.",
            "categories": {
                "location": "Madrid",
                "commitment": "Full-time",
                "level": "Mid",
                "department": "Engineering",
            },
            "salaryRange": {"interval": "yearly", "min": 40000, "max": 55000},
        }
    ]
    ashby = {
        "jobs": [
            {
                "id": "ash-1",
                "title": "AI Engineer",
                "jobUrl": "https://jobs.ashbyhq.com/gamma/ash-1",
                "location": "Spain",
                "isRemote": True,
                "descriptionHtml": "<p>Build AI tools.</p>",
                "employmentType": "FullTime",
                "department": "Engineering",
                "compensation": {"min": 45000, "max": 60000},
            }
        ]
    }
    client = FakeClient([greenhouse, lever, ashby])
    boards = (
        AtsBoard(provider=OfferOrigin.GREENHOUSE, organization="acme", company="Acme"),
        AtsBoard(provider=OfferOrigin.LEVER, organization="beta", company="Beta"),
        AtsBoard(provider=OfferOrigin.ASHBY, organization="gamma", company="Gamma"),
    )

    result = AtsOfferSource(client, boards).collect(criteria(), frozenset())

    assert [offer.source for offer in result.offers] == [
        OfferOrigin.GREENHOUSE,
        OfferOrigin.LEVER,
        OfferOrigin.ASHBY,
    ]
    assert [offer.company for offer in result.offers] == ["Acme", "Beta", "Gamma"]
    assert [offer.modality for offer in result.offers] == [
        Modality.REMOTE,
        Modality.HYBRID,
        Modality.REMOTE,
    ]
    assert result.budget.searches == 3
    assert result.budget.offers_opened == 3
    assert all(isinstance(offer, JobOffer) for offer in result.offers)
    assert "content=true" in str(client.calls[0]["url"])
    assert "mode=json" in str(client.calls[1]["url"])
    assert "includeCompensation=true" in str(client.calls[2]["url"])


def test_ats_board_rejects_non_ats_provider() -> None:
    try:
        AtsBoard(provider=OfferOrigin.INDEED, organization="example")
    except ValueError as error:
        assert "ATS" in str(error)
    else:
        raise AssertionError("se esperaba ValueError")
