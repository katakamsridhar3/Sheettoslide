"""Configuration utilities for the Sheets-to-Slides service."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional


def _get_env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "t", "yes", "y"}


def _get_env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Environment variable {name} must be an integer") from exc


@dataclass(frozen=True)
class Settings:
    """Environment-driven settings for the application."""

    project_id: Optional[str] = field(default_factory=lambda: os.getenv("PROJECT_ID"))
    default_sheet_range: str = field(
        default_factory=lambda: os.getenv("DEFAULT_SHEET_RANGE", "A1:AF30")
    )
    max_sample_rows: int = field(
        default_factory=lambda: _get_env_int("MAX_SAMPLE_ROWS", 40)
    )
    vertex_model_name: str = field(
        default_factory=lambda: os.getenv("VERTEX_MODEL_NAME", "gemini-1.5-pro")
    )
    vertex_location: str = field(
        default_factory=lambda: os.getenv("VERTEX_LOCATION", "us-central1")
    )
    presentation_template_id: Optional[str] = field(
        default_factory=lambda: os.getenv("PRESENTATION_TEMPLATE_ID")
    )
    title_prefix: str = field(
        default_factory=lambda: os.getenv("TITLE_PREFIX", "Automated Summary")
    )
    default_summary_goal: str = field(
        default_factory=lambda: os.getenv(
            "DEFAULT_SUMMARY_OBJECTIVE",
            (
                "Summarize the provided spreadsheet data focusing on key insights, "
                "trends, risks, and recommended actions."
            ),
        )
    )
    enable_bigquery: bool = field(
        default_factory=lambda: _get_env_bool("ENABLE_BIGQUERY", False)
    )
    bigquery_dataset: Optional[str] = field(
        default_factory=lambda: os.getenv("BIGQUERY_DATASET")
    )
    bigquery_table: Optional[str] = field(
        default_factory=lambda: os.getenv("BIGQUERY_TABLE")
    )
    impersonated_user_email: Optional[str] = field(
        default_factory=lambda: os.getenv("IMPERSONATED_USER_EMAIL")
    )
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))
    chunk_char_limit: int = field(
        default_factory=lambda: _get_env_int("CHUNK_CHAR_LIMIT", 4000)
    )


def get_settings() -> Settings:
    """Return cached application settings."""

    if not hasattr(get_settings, "_cached"):
        setattr(get_settings, "_cached", Settings())
    return getattr(get_settings, "_cached")


__all__ = ["Settings", "get_settings"]
