"""Google Slides and Drive client helpers."""

from __future__ import annotations

import logging
from typing import Dict

from googleapiclient.discovery import build

from .auth import get_credentials
from .config import get_settings

logger = logging.getLogger(__name__)


class SlidesClient:
    """Encapsulates presentation creation and population."""

    def __init__(self):
        scopes = [
            "https://www.googleapis.com/auth/presentations",
            "https://www.googleapis.com/auth/drive",
            "https://www.googleapis.com/auth/drive.file",
        ]
        credentials = get_credentials(scopes=scopes)
        self._slides = build("slides", "v1", credentials=credentials, cache_discovery=False)
        self._drive = build("drive", "v3", credentials=credentials, cache_discovery=False)
        self._settings = get_settings()

    def create_presentation(self, title: str) -> Dict[str, str]:
        template_id = self._settings.presentation_template_id

        if template_id:
            logger.info("Copying presentation template", extra={"template_id": template_id})
            copied = (
                self._drive.files()
                .copy(fileId=template_id, body={"name": title})
                .execute()
            )
            presentation_id = copied["id"]
            using_template = True
        else:
            presentation = (
                self._slides.presentations()
                .create(body={"title": title})
                .execute()
            )
            presentation_id = presentation["presentationId"]
            using_template = False

        link_info = (
            self._drive.files()
            .get(fileId=presentation_id, fields="id,webViewLink,webContentLink")
            .execute()
        )

        presentation_url = link_info.get("webViewLink") or f"https://docs.google.com/presentation/d/{presentation_id}/edit"

        return {
            "presentation_id": presentation_id,
            "presentation_url": presentation_url,
            "using_template": using_template,
        }

    def populate_slides(
        self,
        presentation_id: str,
        *,
        title: str,
        sheet_identifier: str,
        summary_text: str,
        data_excerpt: str,
        remove_default_slide: bool = True,
    ) -> None:
        logger.info("Populating slides", extra={"presentation_id": presentation_id})

        title_slide_id = "title_slide"
        title_box_id = "title_box"
        subtitle_box_id = "subtitle_box"

        summary_slide_id = "summary_slide"
        summary_title_id = "summary_title_box"
        summary_body_id = "summary_body_box"

        data_slide_id = "data_slide"
        data_title_id = "data_title_box"
        data_body_id = "data_body_box"

        requests = []

        if remove_default_slide:
            current = (
                self._slides.presentations()
                .get(presentationId=presentation_id, fields="slides(objectId)")
                .execute()
            )
            if current.get("slides"):
                default_slide_id = current["slides"][0]["objectId"]
                requests.append({"deleteObject": {"objectId": default_slide_id}})

        requests.extend([
            {
                "createSlide": {
                    "objectId": title_slide_id,
                    "insertionIndex": 0,
                    "slideLayoutReference": {"predefinedLayout": "TITLE_AND_SUBTITLE"},
                    "placeholderIdMappings": [
                        {
                            "layoutPlaceholder": {"type": "TITLE"},
                            "objectId": title_box_id,
                        },
                        {
                            "layoutPlaceholder": {"type": "SUBTITLE"},
                            "objectId": subtitle_box_id,
                        },
                    ],
                }
            },
            {
                "insertText": {
                    "objectId": title_box_id,
                    "insertionIndex": 0,
                    "text": title,
                }
            },
            {
                "insertText": {
                    "objectId": subtitle_box_id,
                    "insertionIndex": 0,
                    "text": sheet_identifier,
                }
            },
            {
                "createSlide": {
                    "objectId": summary_slide_id,
                    "slideLayoutReference": {"predefinedLayout": "TITLE_AND_BODY"},
                    "placeholderIdMappings": [
                        {
                            "layoutPlaceholder": {"type": "TITLE"},
                            "objectId": summary_title_id,
                        },
                        {
                            "layoutPlaceholder": {"type": "BODY"},
                            "objectId": summary_body_id,
                        },
                    ],
                }
            },
            {
                "insertText": {
                    "objectId": summary_title_id,
                    "insertionIndex": 0,
                    "text": "Key Insights",
                }
            },
            {
                "insertText": {
                    "objectId": summary_body_id,
                    "insertionIndex": 0,
                    "text": summary_text,
                }
            },
            {
                "createParagraphBullets": {
                    "objectId": summary_body_id,
                    "textRange": {"type": "ALL"},
                    "bulletPreset": "BULLET_DISC_CIRCLE_SQUARE",
                }
            },
            {
                "createSlide": {
                    "objectId": data_slide_id,
                    "slideLayoutReference": {"predefinedLayout": "TITLE_AND_BODY"},
                    "placeholderIdMappings": [
                        {
                            "layoutPlaceholder": {"type": "TITLE"},
                            "objectId": data_title_id,
                        },
                        {
                            "layoutPlaceholder": {"type": "BODY"},
                            "objectId": data_body_id,
                        },
                    ],
                }
            },
            {
                "insertText": {
                    "objectId": data_title_id,
                    "insertionIndex": 0,
                    "text": "Data Excerpt",
                }
            },
            {
                "insertText": {
                    "objectId": data_body_id,
                    "insertionIndex": 0,
                    "text": data_excerpt,
                }
            },
        ])

        self._slides.presentations().batchUpdate(
            presentationId=presentation_id, body={"requests": requests}
        ).execute()


__all__ = ["SlidesClient"]
