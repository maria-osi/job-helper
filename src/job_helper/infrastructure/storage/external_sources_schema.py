"""Forma de `sources.yaml` y conversión a configuración de aplicación."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from job_helper.application.external_sources import AtsBoard, ExternalSources
from job_helper.domain.offer_origin import OfferOrigin

_Provider = Annotated[OfferOrigin, Field(strict=False)]


class _Block(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class _InfoJobsSchema(_Block):
    enabled: bool


class _AtsBoardSchema(_Block):
    provider: _Provider
    organization: str
    company: str | None = None
    region: str = "global"


class ExternalSourcesSchema(_Block):
    infojobs: _InfoJobsSchema
    ats: list[_AtsBoardSchema]

    def to_application(self) -> ExternalSources:
        return ExternalSources(
            infojobs_enabled=self.infojobs.enabled,
            ats_boards=tuple(
                AtsBoard(
                    provider=item.provider,
                    organization=item.organization,
                    company=item.company,
                    region=item.region,
                )
                for item in self.ats
            ),
        )
