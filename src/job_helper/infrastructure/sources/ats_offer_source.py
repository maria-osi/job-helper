"""Fuente unificada de tableros públicos Greenhouse, Lever y Ashby."""

from dataclasses import replace
from urllib.parse import quote

from job_helper.application.external_sources import AtsBoard
from job_helper.application.json_http import JsonHttpClient
from job_helper.application.offer_source import CollectionResult
from job_helper.domain.criteria import Criteria
from job_helper.domain.exclusion import exclude_offer
from job_helper.domain.job_offer import AnnualSalary, JobOffer
from job_helper.domain.modality import Modality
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


class AtsOfferSource:
    """Lee ofertas publicadas por una lista explícita de tableros de empresa."""

    def __init__(self, client: JsonHttpClient, boards: tuple[AtsBoard, ...]) -> None:
        self._client = client
        self._boards = boards

    def collect(self, criteria: Criteria, seen_ids: frozenset[str]) -> CollectionResult:
        budget = volume_budget(cap_limits(criteria.limits))
        processed = set(seen_ids)
        offers: list[JobOffer] = []

        for board in self._boards:
            if budget.search_limit_reached or budget.offer_limit_reached:
                break
            budget = budget.record_search()
            payload = self._client.request("GET", _board_url(board))
            for offer in _map_board(board, payload):
                if budget.offer_limit_reached:
                    break
                if offer.identity in processed:
                    continue
                processed.add(offer.identity)
                card = replace(offer, description=None)
                if exclude_offer(card, criteria).discarded:
                    continue
                budget = budget.record_offer_opened()
                if not exclude_offer(offer, criteria).discarded:
                    offers.append(offer)

        return CollectionResult(offers=tuple(offers), budget=budget)


def _board_url(board: AtsBoard) -> str:
    organization = quote(board.organization.strip(), safe="")
    if board.provider is OfferOrigin.GREENHOUSE:
        return (
            "https://boards-api.greenhouse.io/v1/boards/"
            f"{organization}/jobs?content=true"
        )
    if board.provider is OfferOrigin.LEVER:
        host = "api.eu.lever.co" if board.region == "eu" else "api.lever.co"
        return f"https://{host}/v0/postings/{organization}?mode=json"
    return (
        "https://api.ashbyhq.com/posting-api/job-board/"
        f"{organization}?includeCompensation=true"
    )


def _map_board(board: AtsBoard, payload: object) -> tuple[JobOffer, ...]:
    if board.provider is OfferOrigin.GREENHOUSE:
        values = as_list(as_dict(payload, "Greenhouse").get("jobs"), "Greenhouse")
        return tuple(_greenhouse_offer(board, value) for value in values)
    if board.provider is OfferOrigin.LEVER:
        values = as_list(payload, "Lever")
        return tuple(_lever_offer(board, value) for value in values)
    values = as_list(as_dict(payload, "Ashby").get("jobs"), "Ashby")
    return tuple(_ashby_offer(board, value) for value in values)


def _greenhouse_offer(board: AtsBoard, value: object) -> JobOffer:
    item = as_dict(value, "Greenhouse")
    external_id = str(item.get("id", "")).strip()
    title = text(item.get("title"))
    url = text(item.get("absolute_url"))
    if not external_id or not title or not url:
        raise OfferSourceResponseError("Greenhouse")
    location = nested_text(item.get("location"), "name") or None
    description = plain_text(item.get("content"))
    return JobOffer(
        linkedin_id=external_id,
        external_id=external_id,
        source=OfferOrigin.GREENHOUSE,
        title=title,
        company=board.company or board.organization,
        location=location,
        modality=modality_from_text(location or "", description or ""),
        description=description,
        url=url,
    )


def _lever_offer(board: AtsBoard, value: object) -> JobOffer:
    item = as_dict(value, "Lever")
    external_id = text(item.get("id"))
    title = text(item.get("text"))
    url = text(item.get("hostedUrl"))
    if not external_id or not title or not url:
        raise OfferSourceResponseError("Lever")
    categories = item.get("categories")
    categories = categories if isinstance(categories, dict) else {}
    workplace = text(item.get("workplaceType"))
    salary_range = item.get("salaryRange")
    salary = None
    if isinstance(salary_range, dict):
        interval = text(salary_range.get("interval")).casefold()
        if not interval or interval in {"year", "yearly", "annual"}:
            salary = annual_salary(salary_range.get("min"), salary_range.get("max"))
    return JobOffer(
        linkedin_id=external_id,
        external_id=external_id,
        source=OfferOrigin.LEVER,
        title=title,
        company=board.company or board.organization,
        location=text(categories.get("location")) or None,
        modality=modality_from_text(workplace),
        description=(
            plain_text(item.get("descriptionPlain"))
            or plain_text(item.get("description"))
        ),
        salary=salary,
        seniority=text(categories.get("level")) or None,
        contract_type=text(categories.get("commitment")) or None,
        sector=text(categories.get("department")) or None,
        url=url,
    )


def _ashby_offer(board: AtsBoard, value: object) -> JobOffer:
    item = as_dict(value, "Ashby")
    external_id = (
        text(item.get("id")) or text(item.get("jobUrl")).rstrip("/").split("/")[-1]
    )
    title = text(item.get("title"))
    url = text(item.get("jobUrl")) or text(item.get("applyUrl"))
    if not external_id or not title or not url:
        raise OfferSourceResponseError("Ashby")
    workplace = text(item.get("workplaceType"))
    if item.get("isRemote") is True:
        modality = Modality.REMOTE
    else:
        modality = modality_from_text(workplace)
    salary = _ashby_salary(item.get("compensation"))
    return JobOffer(
        linkedin_id=external_id,
        external_id=external_id,
        source=OfferOrigin.ASHBY,
        title=title,
        company=board.company or board.organization,
        location=text(item.get("location")) or None,
        modality=modality,
        description=(
            plain_text(item.get("descriptionPlain"))
            or plain_text(item.get("descriptionHtml"))
        ),
        salary=salary,
        contract_type=text(item.get("employmentType")) or None,
        sector=text(item.get("department")) or None,
        url=url,
    )


def _ashby_salary(value: object) -> AnnualSalary | None:
    if not isinstance(value, dict):
        return None
    return annual_salary(
        value.get("min") or value.get("minimum"),
        value.get("max") or value.get("maximum"),
    )
