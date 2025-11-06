"""Vertex AI Gemini client for spreadsheet summarization."""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

import vertexai
from google.api_core import exceptions as gcloud_exceptions
from vertexai.generative_models import (
    GenerationConfig,
    GenerativeModel,
    HarmBlockThreshold,
    HarmCategory,
    SafetySetting,
)

from .config import get_settings

logger = logging.getLogger(__name__)


DEFAULT_SAFETY_SETTINGS = [
    SafetySetting(category=HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT, threshold=HarmBlockThreshold.BLOCK_ONLY_HIGH),
    SafetySetting(category=HarmCategory.HARM_CATEGORY_HATE_SPEECH, threshold=HarmBlockThreshold.BLOCK_ONLY_HIGH),
    SafetySetting(category=HarmCategory.HARM_CATEGORY_HARASSMENT, threshold=HarmBlockThreshold.BLOCK_ONLY_HIGH),
    SafetySetting(category=HarmCategory.HARM_CATEGORY_SEXUAL, threshold=HarmBlockThreshold.BLOCK_ONLY_HIGH),
]


class VertexClient:
    """Gemini client responsible for generating summaries."""

    def __init__(self):
        self._settings = get_settings()
        if not self._settings.project_id:
            raise RuntimeError(
                "PROJECT_ID must be set for Vertex AI usage."
            )

        vertexai.init(project=self._settings.project_id, location=self._settings.vertex_location)
        self._model = GenerativeModel(self._settings.vertex_model_name)

    def summarize(
        self,
        *,
        sheet_title: str,
        goal: Optional[str],
        data_excerpt: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        prompt = self._build_prompt(sheet_title=sheet_title, goal=goal, data_excerpt=data_excerpt)

        generation_config = GenerationConfig(
            temperature=0.4,
            top_p=0.95,
            top_k=40,
            max_output_tokens=1024,
        )

        try:
            response = self._model.generate_content(
                prompt,
                safety_settings=DEFAULT_SAFETY_SETTINGS,
                generation_config=generation_config,
            )
        except gcloud_exceptions.GoogleAPICallError as exc:
            logger.exception("Vertex AI summarization failed", extra={"metadata": metadata})
            raise RuntimeError("Failed to generate summary with Vertex AI") from exc

        if not response or not response.text:
            logger.warning("Vertex AI returned empty response", extra={"metadata": metadata})
            return "No insights could be generated from the provided data."

        summary_text = response.text.strip()
        logger.debug("Generated summary", extra={"summary_preview": summary_text[:120], "metadata": metadata})
        return summary_text

    def _build_prompt(self, *, sheet_title: str, goal: Optional[str], data_excerpt: str) -> str:
        effective_goal = goal.strip() if goal else self._settings.default_summary_goal
        instructions = (
            "You are an analyst assisting with executive reporting. The user provided data from a Google Sheet. "
            "Write concise bullet points summarizing key trends, wins, risks, anomalies, and recommended actions. "
            "Reference the data transparently and avoid fabricating facts."
        )
        prompt_parts = [
            instructions,
            "\n\nReporting context:",
            f"Sheet title: {sheet_title}",
            f"Reporting goal: {effective_goal}",
            "\nData excerpt:\n",
            data_excerpt,
            "\n\nResponse format:\n- Provide 3-6 bullet points titled 'Key Insights'.",
            "- Include notable metrics, deltas, or outliers if present.",
            "- Mention risks or blockers explicitly.",
            "- Close with an optional recommended action if relevant.",
        ]
        return "\n".join(prompt_parts)


__all__ = ["VertexClient"]
