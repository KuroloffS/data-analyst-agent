"""Chat model factory: any OpenAI-compatible endpoint (Gemini, Groq, OpenRouter, Ollama...).

The model must support tool calling (function calling)."""

from __future__ import annotations

from langchain_core.language_models import BaseChatModel

from analyst.config import Settings


def make_llm(settings: Settings) -> BaseChatModel | None:
    if not settings.llm_configured:
        return None
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        model=settings.llm_model,
        base_url=settings.llm_base_url or None,
        api_key=settings.llm_api_key or "not-needed",
        temperature=0,
        max_retries=2,
        timeout=90,
    )
