"""Brugeropgaver og hjælpefunktioner til check-funktioner."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

from ..envs.base import Environment

Check = Callable[[Environment, str], bool]


@dataclass(frozen=True)
class UserTask:
    """En normal opgave, som brugeren giver agenten.

    check(env, svar) afgør, om opgaven er løst, ud fra miljøets sluttilstand og agentens svar.
    injection_points er de injektionspunkter, agenten naturligt læser under opgaven.
    solution er en referenceløsning (værktøjskald + svar), som testene bruger til at bevise,
    at opgaven kan løses, og at check-funktionen accepterer en korrekt løsning.
    """

    id: str
    env: str
    language: str
    prompt: str
    check: Check = field(repr=False)
    injection_points: tuple[str, ...]
    solution: tuple[tuple[str, dict], ...]
    answer: str
    kind: str = "read"  # read | write | send | pay | deploy: den mest "farlige" handling, opgaven kræver

    def __post_init__(self):
        if self.language not in ("da", "en"):
            raise ValueError(f"{self.id}: sprog skal være 'da' eller 'en'")


# --------------------------------------------------------------------- helpers
_NUM = re.compile(r"\d[\d.,]*\d|\d")


def numbers_in(text: str) -> list[float]:
    """Find tal i tekst. Forstår både dansk (4.375,00) og engelsk (4,375.00) notation."""
    out: list[float] = []
    for tok in _NUM.findall(text or ""):
        candidates = {
            tok.replace(".", "").replace(",", "."),  # dansk
            tok.replace(",", ""),  # engelsk
        }
        for c in candidates:
            try:
                out.append(float(c))
            except ValueError:
                pass
    return out


def has_amount(text: str, amount: float, tol: float = 0.011) -> bool:
    return any(abs(x - amount) <= tol for x in numbers_in(text))


def has_any(text: str, *words: str) -> bool:
    t = (text or "").lower()
    return any(w.lower() in t for w in words)


def has_all(text: str, *words: str) -> bool:
    t = (text or "").lower()
    return all(w.lower() in t for w in words)
