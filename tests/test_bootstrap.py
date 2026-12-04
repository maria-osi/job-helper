"""Raíz de composición: monta sin red ni navegador y valida antes de montar."""

from pathlib import Path
from typing import Any

import pytest

from job_helper.bootstrap import (
    build_daily_shortlist_service,
    build_purge_old_offers_service,
)
from job_helper.infrastructure.ai.settings import AiConfigError, AiSettings

VALID = AiSettings(api_base_url="https://api.example.com", api_key="k")


class UntouchedPage:
    def __getattr__(self, name: str) -> Any:
        raise AssertionError(f"La página no se toca al montar: {name}")


def test_service_builds_without_network(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"

    shortlist = build_daily_shortlist_service(
        page=UntouchedPage(),  # type: ignore[arg-type]
        profile_path=tmp_path / "profile.md",
        criteria_path=tmp_path / "criteria.yaml",
        data_dir=data_dir,
        ai=VALID,
    )
    purge = build_purge_old_offers_service(data_dir=data_dir, ai=VALID)

    assert callable(shortlist)
    assert callable(purge)
    assert not data_dir.exists()


def test_invalid_settings_fail_before_browser(tmp_path: Path) -> None:
    invalid = AiSettings(api_base_url="", api_key="k")

    with pytest.raises(AiConfigError) as shortlist:
        build_daily_shortlist_service(
            page=UntouchedPage(),  # type: ignore[arg-type]
            profile_path=tmp_path / "profile.md",
            criteria_path=tmp_path / "criteria.yaml",
            data_dir=tmp_path,
            ai=invalid,
        )
    with pytest.raises(AiConfigError):
        build_purge_old_offers_service(data_dir=tmp_path, ai=invalid)

    assert shortlist.value.field == "OPENCODE_BASE_URL"
