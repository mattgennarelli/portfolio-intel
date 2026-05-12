# ADR 009 — Direct Telegram bot library, no MCP for outbound alerts

**Status:** Accepted
**Date:** 2026-05-11

## Context
Telegram is the v0 alert channel. Two integration paths: wrap the Telegram Bot API in an MCP server (consistent with the rest of the data plane) or call `python-telegram-bot` directly.

## Decision
Direct library call. No MCP wrapper for outbound alerts.

## Rationale
- **MCP is for tool-use by an LLM.** Outbound alerts are not LLM tool calls — they are deterministic system actions with no model involvement at the delivery layer. Wrapping a one-way push in MCP adds a layer with no benefit.
- **Lower latency.** Direct call to Telegram Bot API; no MCP roundtrip.
- **Simpler error handling.** Failures land directly in `alerts_sent.delivery_response` with full HTTP context.
- **Inbound is a separate question.** If we add Telegram-initiated commands in the future ("/regenerate PLTR"), those would be a webhook handler in the FastAPI app, not MCP either.

## Consequences
- The Telegram bot is configured outside the MCP server registry — documented in `docs/deployment.md` setup steps
- Future channels (email via Resend, SMS via Twilio) follow the same pattern — direct library, no MCP wrapper
- If Anthropic ships a Claude-native messaging tool that benefits from MCP integration, we can revisit — accepted unlikely
