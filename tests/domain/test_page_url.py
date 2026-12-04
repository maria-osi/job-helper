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


def test_other_paths_keep_origin_and_path_only() -> None:
    assert sanitize_url(f"{HOST}/jobs/in/view/1") == f"{HOST}/jobs/in/view/1"
    assert sanitize_url(f"{HOST}/jobs/view/1?a=b#c") == f"{HOST}/jobs/view/1"
    assert sanitize_url("http://[invalid") == ""
