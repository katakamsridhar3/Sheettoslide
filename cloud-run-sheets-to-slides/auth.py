"""Authentication helpers for Google Cloud services."""

from __future__ import annotations

from functools import lru_cache
from typing import Iterable, Optional, Sequence

import google.auth
from google.auth import impersonated_credentials
from google.oauth2 import service_account

from .config import get_settings


DEFAULT_SCOPES: Sequence[str] = (
    "https://www.googleapis.com/auth/cloud-platform",
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/drive.file",
    "https://www.googleapis.com/auth/presentations",
    "https://www.googleapis.com/auth/spreadsheets.readonly",
)


def _resolve_scopes(scopes: Optional[Iterable[str]]) -> Sequence[str]:
    return tuple(scopes or DEFAULT_SCOPES)


@lru_cache(maxsize=16)
def get_credentials(*, scopes: Optional[Iterable[str]] = None):
    """Return application credentials, optionally impersonating a user."""

    requested_scopes = _resolve_scopes(scopes)
    credentials, project_id = google.auth.default(scopes=requested_scopes)

    if isinstance(credentials, service_account.Credentials):
        credentials = credentials.with_scopes(requested_scopes)

    settings = get_settings()
    if settings.project_id is None and project_id:
        # Cache project id for downstream components.
        object.__setattr__(settings, "project_id", project_id)  # type: ignore[attr-defined]

    if settings.impersonated_user_email:
        credentials = impersonated_credentials.Credentials(
            source_credentials=credentials,
            target_principal=settings.impersonated_user_email,
            target_scopes=requested_scopes,
            lifetime=3600,
        )

    return credentials


__all__ = ["get_credentials", "DEFAULT_SCOPES"]
