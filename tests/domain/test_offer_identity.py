"""Identidad de la oferta: fuente e identificador sacados de la URL (RF-05)."""

import pytest

from job_helper.domain.offer_identity import OfferIdentity, identify_offer

LINKEDIN_1001 = OfferIdentity(source="linkedin", external_id="1001")


@pytest.mark.parametrize(
    "url",
    [
        "https://www.linkedin.com/jobs/view/desarrollador-backend-at-acme-1001",
        "https://www.linkedin.com/jobs/view/1001",
        "https://www.linkedin.com/jobs/view/1001/",
        "https://es.linkedin.com/jobs/view/desarrollador-1001",
        "https://linkedin.com/jobs/view/desarrollador-1001",
        "https://WWW.LinkedIn.com/jobs/view/desarrollador-1001?trk=x&refId=2#top",
        "  https://www.linkedin.com/jobs/view/desarrollador-1001  ",
    ],
)
def test_identify_offer_linkedin_gives_numeric_id(url: str) -> None:
    assert identify_offer(url) == LINKEDIN_1001


@pytest.mark.parametrize(
    "url",
    [
        "https://www.linkedin.com/jobs/view/sin-id-numerico",
        "https://www.linkedin.com/jobs/view/1001/extra",
        "https://www.linkedin.com/company/acme",
    ],
)
def test_identify_offer_linkedin_without_final_id_uses_generic_branch(
    url: str,
) -> None:
    identity = identify_offer(url)

    assert identity.source == "www.linkedin.com"
    assert identity.external_id.startswith("https://www.linkedin.com/")


def test_identify_offer_other_site_is_canonical() -> None:
    url = "HTTPS://Empleo.Example.COM/ofertas/42/?utm=1&x=2#detalle"

    assert identify_offer(url) == OfferIdentity(
        source="empleo.example.com",
        external_id="https://empleo.example.com/ofertas/42",
    )


def test_identify_offer_port_is_kept_in_id_but_not_in_source() -> None:
    identity = identify_offer("https://Example.com:8443/jobs/7/")

    assert identity.source == "example.com"
    assert identity.external_id == "https://example.com:8443/jobs/7"


def test_identify_offer_without_path_has_no_trailing_slash() -> None:
    assert identify_offer("https://example.com/").external_id == "https://example.com"


def test_identify_offer_canonically_equal_urls_share_identity() -> None:
    variants = [
        "https://Example.com/jobs/7",
        "https://example.com/jobs/7/",
        "https://example.com/jobs/7?utm_source=a",
        "https://example.com/jobs/7#apply",
        "https://EXAMPLE.com/jobs/7/?a=1#b",
    ]

    assert len({identify_offer(url) for url in variants}) == 1


def test_identify_offer_different_paths_differ() -> None:
    assert identify_offer("https://example.com/jobs/7") != identify_offer(
        "https://example.com/jobs/8"
    )


def test_identify_offer_is_frozen() -> None:
    identity = identify_offer("https://example.com/jobs/7")

    with pytest.raises(AttributeError):
        identity.source = "otra"  # type: ignore[misc]
