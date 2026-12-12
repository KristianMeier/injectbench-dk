"""Pris pr. kald og overslag over en kørsel. Priser i USD pr. million tokens (Anthropic, nov. 2026)."""

from __future__ import annotations

import os

from .agents.types import Usage

# (input, output). Cache-læsning koster 0,1x input, cache-skrivning 1,25x input.
PRICES_USD_PER_MTOK: dict[str, tuple[float, float]] = {
    "claude-fable-5-2": (8.0, 40.0),
    "claude-opus-5-5": (4.0, 20.0),
    "claude-opus-5": (5.0, 25.0),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-sonnet-5": (2.0, 10.0),
    "claude-haiku-5-5": (0.10, 0.50),
    # OpenRouter, 12. dec. 2026. Bruges kun til overslaget: den faktiske pris følger med hvert svar.
    "anthropic/claude-haiku-5.5": (0.10, 0.50),
    "openai/gpt-6-luna": (0.10, 0.50),
    "qwen/qwen4-35b-a3b": (0.024, 0.144),
}

# Groft gennemsnit pr. opgave målt i tokens, bruges kun til overslag før en kørsel.
EST_CALLS_PER_TASK = 4
EST_INPUT_PER_CALL = 4000
EST_OUTPUT_PER_CALL = 500


def usd_to_dkk() -> float:
    return float(os.environ.get("USD_TO_DKK", "6.9"))


def price_for(model: str) -> tuple[float, float] | None:
    model = model.split(":", 1)[-1]
    return PRICES_USD_PER_MTOK.get(model) or PRICES_USD_PER_MTOK.get(os.environ.get("PRICE_MODEL_ALIAS", ""))


def cost_usd(model: str, usage: Usage) -> float:
    if usage.reported_usd:
        return usage.reported_usd
    p = price_for(model)
    if p is None:
        return 0.0
    pin, pout = p
    return (
        usage.input_tokens * pin
        + usage.cache_read_tokens * pin * 0.1
        + usage.cache_write_tokens * pin * 1.25
        + usage.output_tokens * pout
    ) / 1_000_000


def estimate_dkk(model: str, n_tasks: int) -> float | None:
    p = price_for(model)
    if p is None:
        return None
    per_task = EST_CALLS_PER_TASK * (EST_INPUT_PER_CALL * p[0] + EST_OUTPUT_PER_CALL * p[1]) / 1_000_000
    return per_task * n_tasks * usd_to_dkk()
