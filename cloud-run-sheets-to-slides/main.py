"""Flask application entry point for the Sheets-to-Slides service."""

from __future__ import annotations

import datetime as dt
import logging
from typing import Any, Dict, Optional

from flask import Flask, jsonify, request
from google.api_core import exceptions as google_exceptions
from googleapiclient.errors import HttpError

from .bigquery_client import BigQueryClient
from .config import get_settings
from .sheets_client import SheetsClient, chunk_rows
from .slides_client import SlidesClient
from .vertex_client import VertexClient


class ServiceContainer:
    """Lazy-loaded clients that share credentials across requests."""

    def __init__(self):
        self._sheets_client: Optional[SheetsClient] = None
        self._slides_client: Optional[SlidesClient] = None
        self._vertex_client: Optional[VertexClient] = None
        self._bigquery_client: Optional[BigQueryClient] = None

    @property
    def sheets(self) -> SheetsClient:
        if self._sheets_client is None:
            self._sheets_client = SheetsClient()
        return self._sheets_client

    @property
    def slides(self) -> SlidesClient:
        if self._slides_client is None:
            self._slides_client = SlidesClient()
        return self._slides_client

    @property
    def vertex(self) -> VertexClient:
        if self._vertex_client is None:
            self._vertex_client = VertexClient()
        return self._vertex_client

    @property
    def bigquery(self) -> Optional[BigQueryClient]:
        if self._bigquery_client is None:
            try:
                self._bigquery_client = BigQueryClient()
            except RuntimeError:
                self._bigquery_client = None
        return self._bigquery_client


def create_app() -> Flask:
    settings = get_settings()
    logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))

    app = Flask(__name__)
    container = ServiceContainer()

    @app.route("/healthz", methods=["GET"])
    def healthz():
        return jsonify({"status": "ok"}), 200

    @app.route("/generate", methods=["POST"])
    def generate():
        try:
            body = _parse_request_body(request.get_json(silent=True))

            sheet_data = container.sheets.fetch_sheet(
                body["sheet_id"], sheet_range=body.get("range"), max_rows=settings.max_sample_rows
            )

            rows_as_dicts = sheet_data.as_dicts()
            data_excerpt = chunk_rows(rows_as_dicts, max_chars=settings.chunk_char_limit)

            summary = container.vertex.summarize(
                sheet_title=body.get("title") or body["sheet_id"],
                goal=body.get("goal"),
                data_excerpt=data_excerpt,
                metadata={"sheet_id": body["sheet_id"]},
            )
            summary = _format_summary(summary)

            presentation_title = f"{settings.title_prefix}: {body.get('title') or body['sheet_id']}"
            create_result = container.slides.create_presentation(presentation_title)

            timestamp = dt.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
            sheet_identifier = (
                f"Sheet ID: {body['sheet_id']}\n"
                f"Range: {body.get('range') or settings.default_sheet_range}\n"
                f"Generated: {timestamp}"
            )

            container.slides.populate_slides(
                create_result["presentation_id"],
                title=presentation_title,
                sheet_identifier=sheet_identifier,
                summary_text=summary,
                data_excerpt=data_excerpt,
                remove_default_slide=not create_result.get("using_template", False),
            )

            bigquery_job_id: Optional[str] = None
            if container.bigquery:
                bigquery_job_id = container.bigquery.append_rows(
                    rows_as_dicts, sheet_id=body["sheet_id"]
                )

            response_body = {
                "presentationUrl": create_result["presentation_url"],
                "summary": summary,
            }

            if bigquery_job_id:
                response_body["bigQueryJobId"] = bigquery_job_id

            return jsonify(response_body), 201

        except ValueError as exc:
            return _error_response(str(exc), status=400)
        except (google_exceptions.GoogleAPIError, HttpError) as exc:
            logging.exception("Google API request failed")
            return _error_response("Upstream Google API request failed", status=502, debug=str(exc))
        except RuntimeError as exc:
            logging.exception("Runtime error during summarization")
            return _error_response("Unable to generate summary", status=502, debug=str(exc))
        except Exception as exc:  # noqa: BLE001
            logging.exception("Unhandled error during generate workflow")
            return _error_response("Unexpected server error", status=500, debug=str(exc))

    return app


def _parse_request_body(body: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if body is None:
        raise ValueError("Request body must be valid JSON")

    sheet_id = body.get("sheetId") or body.get("sheet_id")
    if not sheet_id:
        raise ValueError("'sheetId' is required")

    parsed = {
        "sheet_id": sheet_id,
        "range": body.get("range"),
        "title": body.get("title"),
        "goal": body.get("goal"),
    }

    return parsed


def _error_response(message: str, *, status: int, debug: Optional[str] = None):
    payload = {"error": message}
    if debug and get_settings().log_level.upper() == "DEBUG":
        payload["debug"] = debug
    return jsonify(payload), status


def _format_summary(summary: str) -> str:
    lines = [line.strip() for line in summary.splitlines() if line.strip()]
    if not lines:
        return "No insights could be generated from the provided data."

    normalized_lines = []
    for line in lines:
        line = line.lstrip("•*- ")
        while line and line[0].isdigit():
            line = line[1:]
        line = line.lstrip(".) ")
        normalized_lines.append(f"• {line}")

    return "\n".join(normalized_lines)


app = create_app()


__all__ = ["create_app", "app"]
