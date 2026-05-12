# ADR 001 — Claude Agent SDK + direct MCP over LangGraph

**Status:** Accepted
**Date:** 2026-05-11

## Context
We need orchestration for: nightly thesis generation across N tickers, event-triggered deep theses, anomaly scanning, alert dedup, conversational chat with tool use. Two reasonable choices: LangGraph (graph-based agent orchestration with broad provider support) or Claude Agent SDK with direct MCP servers (Anthropic's native pattern).

## Decision
Use Claude Agent SDK with direct Anthropic API calls and custom MCP servers where MCP adds value (read-side: position state, ticker data). For one-way alert delivery (Telegram), call the bot library directly — no MCP wrapper.

## Rationale
- **Prompt control:** Direct API access means full control over prompt caching, Batch API submission, and model routing per call. LangGraph adds an abstraction layer that obscures cache hit rates and complicates Batch usage.
- **Single provider:** This system commits to Anthropic models. Provider-agnostic frameworks pay an abstraction tax we don't benefit from.
- **Forward Deployed Engineer signal:** Anthropic's FDE org publishes patterns built on the Agent SDK. Building on the same primitives demonstrates fluency in the patterns recruiters want.
- **Resume framing:** "Built on Claude Agent SDK + custom MCP servers" reads sharper than "LangGraph wrapping Anthropic" for the roles being targeted.

## Consequences
- We write more glue code than LangGraph would generate
- Conversation state management is our responsibility (handled in `theses/context.py` and the dashboard chat route)
- Switching providers in the future requires a meaningful rewrite — accepted given the strategic intent
- Better observability and cost control as side effects
