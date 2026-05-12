"""Resend email delivery — backup channel for alerts that fail Telegram."""

from __future__ import annotations

import logging
from typing import Any

import resend

from ..config import get_settings

log = logging.getLogger(__name__)


def send_email(*, to: str, subject: str, html: str, text: str | None = None) -> dict[str, Any]:
    s = get_settings()
    if not s.resend_api_key:
        log.info("Resend disabled (no API key)")
        return {"sent": False, "error": "no_api_key"}
    resend.api_key = s.resend_api_key
    try:
        params = {
            "from": s.alert_from_email,
            "to": [to],
            "subject": subject,
            "html": html,
        }
        if text:
            params["text"] = text
        result = resend.Emails.send(params)
        return {"sent": True, "id": result.get("id")}
    except Exception as exc:  # noqa: BLE001
        log.error("resend send failed: %s", exc)
        return {"sent": False, "error": str(exc)}
