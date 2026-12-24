# ADR 001 — Call the Anthropic API directly, no agent framework

**Status:** Accepted, revised 2026-12-24
**Date:** 2026-05-11

## Context
Thesis generation and chat need model calls. The options were an orchestration framework such as LangGraph, the Claude Agent SDK, or the plain API client.

## Decision
Use the Anthropic Python SDK directly for theses, and the Vercel AI SDK for the chat route. An earlier version of this record chose the Claude Agent SDK and custom MCP servers. Neither was built.

## Rationale
- Direct calls keep control of prompt caching and model routing per call.
- The system uses one provider, so a provider-neutral layer adds little.
- Each thesis is one call with a validated JSON reply. There is no multi-step agent to orchestrate.

## Consequences
- Retries, validation and cost tracking are our own code (`backend/src/portfolio_intel/llm/`, `theses/generate.py`).
- Changing providers would mean rewriting that layer.
