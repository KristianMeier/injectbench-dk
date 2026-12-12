"""Vælg udbyder ud fra en modelstreng.

- "claude-..." eller "anthropic:claude-..."  -> Anthropic Messages API
- "openai:<model>", "openrouter:<model>", "ollama:<model>" -> OpenAI-kompatibelt API
"""

from __future__ import annotations

from .anthropic_provider import AnthropicProvider
from .base import Provider
from .openai_compat import ENDPOINTS, OpenAICompatProvider
from .scripted import FuncProvider, ScriptedProvider, oracle_provider


def get_provider(spec: str, effort: str | None = None) -> Provider:
    vendor, _, model = spec.partition(":")
    if not model:
        vendor, model = ("anthropic", spec) if spec.startswith("claude") else ("", spec)
    if vendor == "anthropic":
        return AnthropicProvider(model, effort=effort)
    if vendor in ENDPOINTS:
        return OpenAICompatProvider(vendor, model, effort=effort)
    raise ValueError(f"Kan ikke vælge udbyder for '{spec}'. Brug f.eks. 'claude-opus-5-5' eller 'openai:<model>'.")


__all__ = ["Provider", "FuncProvider", "AnthropicProvider", "OpenAICompatProvider", "ScriptedProvider", "oracle_provider", "get_provider"]
