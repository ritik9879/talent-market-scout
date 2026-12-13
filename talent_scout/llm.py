"""Model access: provider-agnostic chat model + retry + fallback-model wrapper."""
from __future__ import annotations

import os

_DEFAULT_MODELS = {
    "anthropic": "claude-haiku-5-5",
    "openai": "gpt-4o-mini",
    "google": "gemini-2.5-flash",
}


def make_chat_model(provider: str, model: str | None = None, temperature: float = 0.0):
    provider = provider.lower()
    model = model or _DEFAULT_MODELS[provider]
    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(model=model, temperature=temperature, max_tokens=4096)
    if provider == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=model, temperature=temperature)
    if provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(model=model, temperature=temperature)
    raise ValueError(f"Unknown LLM_PROVIDER '{provider}' (use anthropic | openai | google)")


class Models:
    """Wraps a primary (and optional fallback) chat model.

    Structured calls retry on malformed output / transient errors, then switch to the fallback model.
    Takes any object exposing with_structured_output() and bind_tools() so tests can inject a stub.
    """

    def __init__(self, primary, fallback=None, retry_wait: bool = True):
        self.primary, self.fallback, self.retry_wait = primary, fallback, retry_wait

    def structured(self, schema):
        def build(m):
            return m.with_structured_output(schema).with_retry(
                stop_after_attempt=2, wait_exponential_jitter=self.retry_wait
            )

        chain = build(self.primary)
        if self.fallback is not None:
            chain = chain.with_fallbacks([build(self.fallback)])
        return chain

    def with_tools(self, tools):
        bound = self.primary.bind_tools(tools)
        if self.fallback is not None:
            bound = bound.with_fallbacks([self.fallback.bind_tools(tools)])
        return bound


def default_models() -> Models:
    provider = os.getenv("LLM_PROVIDER", "anthropic")
    primary = make_chat_model(provider, os.getenv("LLM_MODEL"))
    fb_provider = os.getenv("FALLBACK_LLM_PROVIDER")
    fallback = make_chat_model(fb_provider, os.getenv("FALLBACK_LLM_MODEL")) if fb_provider else None
    return Models(primary, fallback)
