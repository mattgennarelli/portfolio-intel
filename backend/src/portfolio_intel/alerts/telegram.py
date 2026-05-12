"""Telegram bot delivery — direct python-telegram-bot, no MCP. See ADR 009."""

from __future__ import annotations

import asyncio
import logging
import sys
from typing import Any

from telegram import Bot
from telegram.constants import ParseMode

from ..config import get_settings

log = logging.getLogger(__name__)


def send_message(text: str, *, chat_id: str | None = None) -> dict[str, Any]:
    """Send a Telegram message. Returns delivery metadata (or error)."""
    s = get_settings()
    chat_id = chat_id or s.telegram_chat_id
    if not s.telegram_bot_token or not chat_id:
        log.warning("telegram credentials missing — message not sent")
        return {"sent": False, "error": "missing_credentials"}

    bot = Bot(token=s.telegram_bot_token)

    async def _send() -> Any:
        return await bot.send_message(chat_id=chat_id, text=text, parse_mode=None)

    try:
        msg = asyncio.run(_send())
        return {"sent": True, "message_id": msg.message_id, "chat_id": str(msg.chat_id)}
    except Exception as exc:  # noqa: BLE001
        log.error("telegram send failed: %s", exc)
        return {"sent": False, "error": str(exc)}


def main() -> None:
    """CLI: python -m portfolio_intel.alerts.telegram --test 'hello'."""
    if "--test" in sys.argv:
        idx = sys.argv.index("--test")
        text = " ".join(sys.argv[idx + 1 :]) or "test from portfolio-intel"
        print(send_message(text))


if __name__ == "__main__":
    main()
