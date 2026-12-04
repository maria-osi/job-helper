"""Raíz de composición: único sitio que crea dependencias concretas."""

from job_helper.bootstrap.first_login import first_login
from job_helper.bootstrap.purge import build_purge_old_offers_service
from job_helper.bootstrap.shortlist import build_daily_shortlist_service

__all__ = [
    "build_daily_shortlist_service",
    "build_purge_old_offers_service",
    "first_login",
]
