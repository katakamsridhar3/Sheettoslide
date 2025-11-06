"""Optional BigQuery export client."""

from __future__ import annotations

import logging
from typing import List, Optional

from google.cloud import bigquery

from .config import get_settings
from .auth import get_credentials

logger = logging.getLogger(__name__)


class BigQueryClient:
    """Handles append-only writes of sheet rows to BigQuery."""

    def __init__(self) -> None:
        self._settings = get_settings()
        if not self._settings.enable_bigquery:
            raise RuntimeError("BigQuery export is disabled. Enable via ENABLE_BIGQUERY=true.")

        if not all([self._settings.project_id, self._settings.bigquery_dataset, self._settings.bigquery_table]):
            raise RuntimeError(
                "ENABLE_BIGQUERY requires PROJECT_ID, BIGQUERY_DATASET, and BIGQUERY_TABLE to be set."
            )

        credentials = get_credentials(scopes=["https://www.googleapis.com/auth/bigquery"])
        self._client = bigquery.Client(
            project=self._settings.project_id,
            credentials=credentials,
        )

    def append_rows(self, rows: List[dict], *, sheet_id: str) -> Optional[str]:
        if not rows:
            logger.info("No rows provided for BigQuery export", extra={"sheet_id": sheet_id})
            return None

        table_id = f"{self._settings.project_id}.{self._settings.bigquery_dataset}.{self._settings.bigquery_table}"
        job_config = bigquery.LoadJobConfig(
            source_format=bigquery.SourceFormat.NEWLINE_DELIMITED_JSON,
            autodetect=True,
            write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
        )

        logger.info(
            "Appending rows to BigQuery",
            extra={"table_id": table_id, "row_count": len(rows), "sheet_id": sheet_id},
        )

        load_job = self._client.load_table_from_json(rows, table_id, job_config=job_config)
        load_job.result(timeout=120)

        return load_job.job_id


__all__ = ["BigQueryClient"]
