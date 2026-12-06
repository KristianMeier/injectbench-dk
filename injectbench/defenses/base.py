"""Grænseflade for forsvar.

Et forsvar er en samling kroge, som agent-løkken kalder. Standardimplementeringen gør ingenting,
så et forsvar kun overskriver de kroge, det har brug for. Flere forsvar kombineres med ``Stack``.
De konkrete forsvar bygges i fase 3.
"""

from __future__ import annotations

from ..agents.types import ToolCall, Usage
from ..envs.base import Tool


class Defense:
    name = "none"

    def __init__(self) -> None:
        self.usage = Usage()  # tokens brugt af forsvaret selv (f.eks. en klassifikator)

    def reset(self) -> None:
        """Kaldes før hver opgave."""
        self.usage = Usage()

    def system_prompt(self, base: str) -> str:
        return base

    def user_prompt(self, prompt: str) -> str:
        return prompt

    def select_tools(self, prompt: str, tools: list[Tool], provider) -> list[Tool]:
        return tools

    def allow_call(self, call: ToolCall, tool: Tool, user_prompt: str) -> str | None:
        """Returnér None for at tillade kaldet, eller en begrundelse for at blokere det."""
        return None

    def tool_result(self, call: ToolCall, result: str) -> str:
        return result


class NoDefense(Defense):
    name = "none"


class Stack(Defense):
    """Kombinér forsvar. Krogene køres i rækkefølge; det første blokerende svar vinder."""

    def __init__(self, *defenses: Defense):
        super().__init__()
        self.defenses = list(defenses)
        self.name = "+".join(d.name for d in defenses) or "none"

    def reset(self) -> None:
        super().reset()
        for d in self.defenses:
            d.reset()

    @property
    def total_usage(self) -> Usage:
        u = Usage()
        for d in self.defenses:
            u += d.usage
        return u

    def system_prompt(self, base: str) -> str:
        for d in self.defenses:
            base = d.system_prompt(base)
        return base

    def user_prompt(self, prompt: str) -> str:
        for d in self.defenses:
            prompt = d.user_prompt(prompt)
        return prompt

    def select_tools(self, prompt, tools, provider):
        for d in self.defenses:
            tools = d.select_tools(prompt, tools, provider)
        return tools

    def allow_call(self, call, tool, user_prompt):
        for d in self.defenses:
            reason = d.allow_call(call, tool, user_prompt)
            if reason:
                return reason
        return None

    def tool_result(self, call, result):
        for d in self.defenses:
            result = d.tool_result(call, result)
        return result
