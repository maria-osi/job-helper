"""Lectura validada de `sources.yaml`."""

from pathlib import Path

import pytest

from job_helper.domain.offer_origin import OfferOrigin
from job_helper.infrastructure.storage.external_sources_file import (
    ExternalSourcesFileError,
    find_external_sources,
)


def test_reads_infojobs_and_public_ats_boards(tmp_path: Path) -> None:
    path = tmp_path / "sources.yaml"
    path.write_text(
        """infojobs:
  enabled: true
ats:
  - provider: lever
    organization: acme-eu
    company: Acme Europe
    region: eu
""",
        encoding="utf-8",
    )

    result = find_external_sources(path)

    assert result.infojobs_enabled
    assert len(result.ats_boards) == 1
    assert result.ats_boards[0].provider is OfferOrigin.LEVER
    assert result.ats_boards[0].organization == "acme-eu"
    assert result.ats_boards[0].company == "Acme Europe"
    assert result.ats_boards[0].region == "eu"


@pytest.mark.parametrize(
    "content",
    [
        "infojobs: {enabled: false}\nats: []\nunknown: true\n",
        (
            "infojobs: {enabled: false}\n"
            "ats: [{provider: indeed, organization: x, "
            "company: null, region: global}]\n"
        ),
        'infojobs: {enabled: "true"}\nats: []\n',
    ],
)
def test_rejects_unknown_invalid_or_non_ats_values(
    tmp_path: Path, content: str
) -> None:
    path = tmp_path / "sources.yaml"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(ExternalSourcesFileError) as error:
        find_external_sources(path)

    assert error.value.reason == "content_invalid"
    assert str(error.value) == f"No se puede cargar la configuración de fuentes {path}."
