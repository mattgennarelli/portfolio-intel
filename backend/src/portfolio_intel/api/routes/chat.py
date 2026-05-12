"""Conversational chat endpoint — frontend can also call Anthropic directly via Vercel AI SDK.

This route is for non-streaming server-side calls (CLI, tests, batch).
Streaming flows live in the Next.js app/api/chat route.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from psycopg.types.json import Json
from pydantic import BaseModel

from ...db.client import get_db
from ...llm.client import LLMClient
from ..deps import CurrentUserId

router = APIRouter()


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None


CHAT_SYSTEM_PROMPT = (
    "You are the user's personal portfolio assistant for the portfolio-intel platform. "
    "Answer briefly and ground claims in the data shown. Do not give investment advice. "
    "If asked to update profile (themes, risk tolerance, constraints), confirm clearly and "
    "summarize the change for the user to apply via the dashboard."
)


@router.post("")
def chat(payload: ChatRequest, user_id: CurrentUserId) -> dict[str, Any]:
    session_id = payload.session_id
    if not session_id:
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO chat_sessions (user_id) VALUES (%s) RETURNING id",
                    (str(user_id),),
                )
                session_id = str(cur.fetchone()["id"])

    with get_db() as conn:
        conn.execute(
            "INSERT INTO chat_messages (session_id, role, content) VALUES (%s, 'user', %s)",
            (session_id, payload.message),
        )

    llm = LLMClient()
    result = llm.call(
        purpose="dashboard_chat",
        system_prompt=CHAT_SYSTEM_PROMPT,
        cached_static_context="",
        dynamic_context="",
        instruction=payload.message,
        max_tokens=2048,
    )
    text = result["text"]

    with get_db() as conn:
        conn.execute(
            "INSERT INTO chat_messages (session_id, role, content) VALUES (%s, 'assistant', %s)",
            (session_id, text),
        )
        conn.execute(
            "UPDATE chat_sessions SET message_count = message_count + 2 WHERE id = %s",
            (session_id,),
        )

    return {"session_id": session_id, "text": text, "cost_usd": result["cost_usd"]}
