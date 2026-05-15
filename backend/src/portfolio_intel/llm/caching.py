"""Helpers for assembling prompt-cached message blocks.

Anthropic prompt caching: mark blocks with `cache_control: {"type": "ephemeral"}`.
The 5-minute TTL refreshes on every cache hit — caching is a no-op if the prefix changes.
"""

from __future__ import annotations

from typing import Any


def system_block(text: str, cache: bool = True) -> dict[str, Any]:
    block: dict[str, Any] = {"type": "text", "text": text}
    if cache:
        block["cache_control"] = {"type": "ephemeral"}
    return block


def user_text_block(text: str, cache: bool = False) -> dict[str, Any]:
    block: dict[str, Any] = {"type": "text", "text": text}
    if cache:
        block["cache_control"] = {"type": "ephemeral"}
    return block


def assemble_messages_with_cache(
    *,
    cached_static_context: str,
    dynamic_context: str,
    instruction: str,
) -> list[dict[str, Any]]:
    """Assemble user-side content blocks: cached static, then dynamic, then instruction.

    Empty blocks are dropped — Anthropic rejects cache_control on empty text.
    """
    content: list[dict[str, Any]] = []
    if cached_static_context:
        content.append(user_text_block(cached_static_context, cache=True))
    if dynamic_context:
        content.append(user_text_block(dynamic_context, cache=False))
    content.append(user_text_block(instruction, cache=False))
    return [{"role": "user", "content": content}]
