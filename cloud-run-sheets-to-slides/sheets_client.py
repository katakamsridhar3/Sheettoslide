"""Google Sheets client utilities."""

from __future__ import annotations

import itertools
import logging
from dataclasses import dataclass
from typing import Iterable, List, Sequence

from googleapiclient.discovery import build

from .auth import get_credentials
from .config import get_settings

logger = logging.getLogger(__name__)


def _has_content(value: object) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    return True


@dataclass
class SheetData:
    headers: Sequence[str]
    rows: Sequence[Sequence[str]]

    def as_dicts(self) -> List[dict]:
        return [dict(zip(self.headers, row)) for row in self.rows]


class SheetsClient:
    """Wrapper around the Google Sheets API."""

    def __init__(self):
        credentials = get_credentials(
            scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"]
        )
        self._service = build(
            "sheets", "v4", credentials=credentials, cache_discovery=False
        )

    def fetch_sheet(
        self, sheet_id: str, *, sheet_range: str | None = None, max_rows: int | None = None
    ) -> SheetData:
        settings = get_settings()
        sheet_range = sheet_range or settings.default_sheet_range
        max_rows = max_rows or settings.max_sample_rows

        logger.info(
            "Fetching sheet data",
            extra={"sheet_id": sheet_id, "range": sheet_range, "max_rows": max_rows},
        )

        response = (
            self._service.spreadsheets()
            .values()
            .get(spreadsheetId=sheet_id, range=sheet_range)
            .execute()
        )

        values = response.get("values", [])
        if not values:
            logger.warning("Sheet returned no data", extra={"sheet_id": sheet_id})
            return SheetData(headers=("Column 1",), rows=((),))

        header_row, *data_rows = values
        headers = self._normalize_headers(header_row)
        normalized_rows = [self._pad_row(row, len(headers)) for row in data_rows[:max_rows]]

        return SheetData(headers=headers, rows=normalized_rows)

    @staticmethod
    def _normalize_headers(header_row: Sequence[str]) -> Sequence[str]:
        headers: List[str] = []
        for idx, header in enumerate(header_row):
            header = header.strip() if isinstance(header, str) else ""
            headers.append(header or f"Column {idx + 1}")
        if not headers:
            headers.append("Column 1")
        return headers

    @staticmethod
    def _pad_row(row: Sequence[str], length: int) -> Sequence[str]:
        padded = list(itertools.islice(row, length))
        if len(padded) < length:
            padded.extend(["" for _ in range(length - len(padded))])
        return tuple(padded)


def chunk_rows(rows: Iterable[dict], *, max_chars: int) -> str:
    """Convert rows into a truncated text block for LLM consumption."""

    chunks: List[str] = []
    total_chars = 0
    for idx, row in enumerate(rows, start=1):
        if not any(_has_content(value) for value in row.values()):
            continue
        parts = [f"Row {idx}:"]
        for key, value in row.items():
            if _has_content(value):
                parts.append(f"- {key}: {value}")
        chunk = "\n".join(parts)
        new_total = total_chars + len(chunk)
        if new_total > max_chars:
            logger.info("Reached chunk character limit", extra={"row_index": idx})
            break
        chunks.append(chunk)
        total_chars = new_total

    if not chunks:
        return "No substantive data rows were available in the sampled range."

    return "\n\n".join(chunks)


__all__ = ["SheetsClient", "SheetData", "chunk_rows"]
