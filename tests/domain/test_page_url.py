"""Saneación de URLs: sin consulta, fragmento ni alias de perfil."""

import pytest

from job_helper.domain.page_url import sanitize_url

HOST = "https://www.linkedin.com"


@pytest.mark.parametrize(
    "path",
    ["/in/ana", "/in/ana/", "/IN/ana?x=1#y", "/in/"],
)
def test_profile_alias_is_redacted(path: str) -> None:
    assert sanitize_url(f"{HOST}{path}") == f"{HOST}/in/"


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/jobs/search/?keywords=x", "/jobs/search/"),
        ("/jobs/view/123?a=b#c", "/jobs/view/123"),
        ("/jobs/view/123/", "/jobs/view/123/"),
        ("/JOBS/View/123", "/jobs/view/123"),
    ],
)
def test_whitelisted_paths_are_kept(path: str, expected: str) -> None:
    assert sanitize_url(f"{HOST}{path}") == f"{HOST}{expected}"


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/company/acme", "/company/"),
        ("/pub/ana-garcia/1/2/3", "/pub/"),
        ("/school/uni", "/school/"),
        ("/posts/ana_post-123", "/posts/"),
        ("/feed/update/urn:li:activity:1", "/feed/"),
        ("/in/ana", "/in/"),
    ],
)
def test_other_paths_are_reduced_to_first_segment(path: str, expected: str) -> None:
    result = sanitize_url(f"{HOST}{path}")

    assert result == f"{HOST}{expected}"
    assert result.count("/") == 4


def test_other_paths_keep_origin_and_path_only() -> None:
    assert sanitize_url(f"{HOST}/jobs/in/view/1") == f"{HOST}/jobs/"
    assert sanitize_url(f"{HOST}/jobs/view/1?a=b#c") == f"{HOST}/jobs/view/1"
    assert sanitize_url("http://[invalid") == ""


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        (f"{HOST}/in", f"{HOST}/in/"),
        (f"{HOST}//x", f"{HOST}/"),
        (HOST, f"{HOST}/"),
        (f"{HOST}/", f"{HOST}/"),
        ("https://user:secret@www.linkedin.com/jobs/view/1", f"{HOST}/jobs/view/1"),
        ("http://[invalid", ""),
    ],
)
def test_edge_paths(url: str, expected: str) -> None:
    assert sanitize_url(url) == expected


@pytest.mark.parametrize(
    "path",
    [
        "/jobs/view/senior-dev-123",
        "/jobs/view/123abc",
        "/jobs/search-results/",
        "/jobs/in/view/1",
    ],
)
def test_near_miss_paths_reduce_to_jobs(path: str) -> None:
    assert sanitize_url(f"{HOST}{path}") == f"{HOST}/jobs/"


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/login", "/login/"),
        ("/uas/login", "/uas/"),
        ("/authwall", "/authwall/"),
        ("/checkpoint/challenge/x", "/checkpoint/"),
    ],
)
def test_session_paths_are_reduced(path: str, expected: str) -> None:
    assert sanitize_url(f"{HOST}{path}") == f"{HOST}{expected}"
