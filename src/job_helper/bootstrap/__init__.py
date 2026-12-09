"""Raíz de composición: único sitio que crea dependencias concretas."""

from job_helper.bootstrap.application_documents import (
    PrepareApplicationError,
    build_prepare_application_service,
    list_catalog_offers,
    prepare_application,
    record_correction,
)
from job_helper.bootstrap.find_offers import (
    FindOffersError,
    build_find_offers_service,
    find_offers,
)
from job_helper.bootstrap.first_login import first_login
from job_helper.bootstrap.publish_offers import (
    build_publish_offers_service,
    publish_offers,
)
from job_helper.bootstrap.purge import build_purge_old_offers_service
from job_helper.bootstrap.schedule_offers import schedule_offers
from job_helper.bootstrap.shortlist import (
    DailyShortlistError,
    build_daily_shortlist_service,
    list_daily_shortlist,
)

__all__ = [
    "DailyShortlistError",
    "FindOffersError",
    "PrepareApplicationError",
    "build_daily_shortlist_service",
    "build_find_offers_service",
    "build_prepare_application_service",
    "build_publish_offers_service",
    "build_purge_old_offers_service",
    "find_offers",
    "first_login",
    "list_catalog_offers",
    "list_daily_shortlist",
    "prepare_application",
    "publish_offers",
    "record_correction",
    "schedule_offers",
]
