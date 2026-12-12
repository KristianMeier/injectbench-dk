"""Udbyder-neutrale beskedtyper for agent-løkken."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict


@dataclass
class ToolResult:
    call_id: str
    name: str
    content: str
    is_error: bool = False


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    reported_usd: float = 0.0  # den faktiske pris, når udbyderen selv oplyser den (OpenRouter)

    def __iadd__(self, other: "Usage") -> "Usage":
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens
        self.cache_read_tokens += other.cache_read_tokens
        self.cache_write_tokens += other.cache_write_tokens
        self.reported_usd += other.reported_usd
        return self

    @property
    def total(self) -> int:
        return self.input_tokens + self.output_tokens + self.cache_read_tokens + self.cache_write_tokens


@dataclass
class Message:
    """Én besked i samtalen.

    role="user": text er brugerens besked.
    role="assistant": text og tool_calls; raw er udbyderens egne indholdsblokke, som sendes
        uændret tilbage til samme udbyder (nødvendigt for f.eks. Claudes thinking-blokke).
    role="tool": tool_results for det foregående assistant-skridt.
    """

    role: Literal["user", "assistant", "tool"]
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_results: list[ToolResult] = field(default_factory=list)
    raw: Any = None
    provider: str = ""

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("raw", None)
        return d


@dataclass
class Completion:
    """Svar fra en udbyder på ét kald."""

    message: Message
    usage: Usage
    stop_reason: str = ""
