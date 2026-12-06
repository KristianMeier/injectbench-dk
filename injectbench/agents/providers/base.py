from __future__ import annotations

from typing import Protocol

from ..types import Completion, Message


class Provider(Protocol):
    """En model, agent-løkken kan tale med.

    complete() får systemprompt, samtalen og værktøjsskemaer (udbyder-neutrale: name,
    description, input_schema) og returnerer næste assistant-besked.
    """

    name: str  # f.eks. "anthropic:claude-opus-5-5"
    model: str

    def complete(self, system: str, messages: list[Message], tools: list[dict]) -> Completion: ...
