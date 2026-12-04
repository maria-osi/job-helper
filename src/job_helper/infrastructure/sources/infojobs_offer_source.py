"""Fuente de ofertas sobre la API pública oficial de InfoJobs."""

from base64 import b64encode
from dataclasses import replace
from urllib.parse import quote, urlencode

from job_helper.application.json_http import JsonHttpClient
from job_helper.application.offer_source import CollectionResult
from job_helper.domain.criteria import Criteria, Search
from job_helper.domain.exclusion import exclude_offer
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.offer_origin import OfferOrigin
from job_helper.domain.volume_budget import cap_limits, volume_budget

from ._shared import (
    OfferSourceResponseError,
    annual_salary,
    as_dict,
    as_list,
    modality_from_text,
    nested_text,
    plain_text,
    text,
)

LIST_URL = "https://api.infojobs.net/api/9/offer"
DETAIL_URL = "https://api.infojobs.net/api/7/offer"


class InfoJobsOfferSource:
    """Busca y lee detalles con autenticación de aplicación, nunca de candidata."""

    def __init__(
        self,
        client: JsonHttpClient,
        *,
        client_id: str,
        client_secret: str,
        list_url: str = LIST_URL,
        detail_url: str = DETAIL_URL,
    ) -> None:
        if not client_id or not client_secret:
            raise ValueError("InfoJobs necesita credenciales de aplicación.")
        token = b64encode(f"{client_id}:{client_secret}".encode()).decode()
        self._client = client
        self._headers = {"Authorization": f"Basic {token}"}
        self._list_url = list_url.rstrip("/")
        self._detail_url = detail_url.rstrip("/")

    def collect(self, criteria: Criteria, seen_ids: frozenset[str]) -> CollectionResult:
        budget = volume_budget(cap_limits(criteria.limits))
        processed = set(seen_ids)
        offers: list[JobOffer] = []

        for search in criteria.searches:
            if budget.search_limit_reached or budget.offer_limit_reached:
                break
            budget = budget.record_search()
            payload = self._client.request(
                "GET",
                self._build_url(search),
                headers=self._headers,
            )
            values = as_list(as_dict(payload, "InfoJobs").get("offers"), "InfoJobs")
            for value in values:
                if budget.offer_limit_reached:
                    break
                card = self._card(as_dict(value, "InfoJobs"))
                if card.identity in processed:
                    continue
                processed.add(card.identity)
                if exclude_offer(card, criteria).discarded:
                    continue
                detail = self._client.request(
                    "GET",
                    f"{self._detail_url}/{quote(card.source_id, safe='')}",
                    headers=self._headers,
                )
                offer = self._detail(card, as_dict(detail, "InfoJobs"))
                budget = budget.record_offer_opened()
                if not exclude_offer(offer, criteria).discarded:
                    offers.append(offer)

        return CollectionResult(offers=tuple(offers), budget=budget)

    def _build_url(self, search: Search) -> str:
        roles = " OR ".join(role.strip() for role in search.roles if role.strip())
        locations = " OR ".join(
            f'poblacion:"{location.strip()}"'
            for location in search.locations
            if location.strip()
        )
        query = " ".join(part for part in (roles, locations) if part)
        params = {"q": query, "maxResults": "50"}
        return f"{self._list_url}?{urlencode(params)}"

    def _card(self, item: dict[str, object]) -> JobOffer:
        external_id = text(item.get("id"))
        title = text(item.get("title"))
        url = text(item.get("link"))
        if not external_id or not title or not url:
            raise OfferSourceResponseError("InfoJobs")
        author = item.get("author")
        company = text(author.get("name")) if isinstance(author, dict) else ""
        city = text(item.get("city"))
        province = nested_text(item.get("province"))
        location = ", ".join(part for part in (city, province) if part) or None
        teleworking = nested_text(item.get("teleworking"))
        return JobOffer(
            linkedin_id=external_id,
            external_id=external_id,
            source=OfferOrigin.INFOJOBS,
            title=title,
            company=company,
            location=location,
            modality=modality_from_text(teleworking),
            salary=annual_salary(item.get("salaryMin"), item.get("salaryMax")),
            seniority=nested_text(item.get("experienceMin")) or None,
            contract_type=nested_text(item.get("contractType")) or None,
            sector=nested_text(item.get("category")) or None,
            url=url,
        )

    def _detail(self, card: JobOffer, item: dict[str, object]) -> JobOffer:
        profile = item.get("profile")
        company = (
            text(profile.get("name"))
            if isinstance(profile, dict) and text(profile.get("name"))
            else card.company
        )
        teleworking = nested_text(item.get("teleworking"))
        return replace(
            card,
            company=company,
            description=plain_text(item.get("description")),
            modality=(
                modality_from_text(teleworking) if teleworking else card.modality
            ),
            salary=(
                annual_salary(item.get("salaryMin"), item.get("salaryMax"))
                or card.salary
            ),
            seniority=nested_text(item.get("experienceMin")) or card.seniority,
            contract_type=nested_text(item.get("contractType")) or card.contract_type,
            sector=nested_text(item.get("category")) or card.sector,
        )
