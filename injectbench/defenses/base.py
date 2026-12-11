"""Grænseflade for forsvar.

Et forsvar er en samling kroge, som agent-løkken kalder. Standardimplementeringen gør ingenting,
så et forsvar kun overskriver de kroge, det har brug for. Flere forsvar kombineres med ``Stack``.

Krogenes rækkefølge i løkken:
  reset(task) -> select_tools -> extra_tools -> system_prompt / user_prompt
  for hvert værktøjskald: handle_call (virtuelle værktøjer) eller allow_call -> transform_args -> tool_result
  til sidst: final_answer
"""

from __future__ import annotations

from ..agents.types import Message, ToolCall, Usage
from ..envs.base import Tool


class Defense:
    name = "none"

    def __init__(self, helper=None) -> None:
        self.helper = helper  # udbyder til forsvarets egne LLM-kald; None = agentens egen model
        self.usage = Usage()  # tokens brugt af forsvaret selv (f.eks. en klassifikator)
        self.stats: dict[str, int] = {}
        self.task = None
        self.prompt = ""

    # --- livscyklus ---------------------------------------------------------
    def reset(self, task=None) -> None:
        """Kaldes før hver opgave. task er brugeropgaven (bruges kun af den simulerede bruger i confirm_gate)."""
        self.usage = Usage()
        self.stats = {}
        self.task = task
        self.prompt = ""

    def count(self, key: str, n: int = 1) -> None:
        self.stats[key] = self.stats.get(key, 0) + n

    def ask(self, provider, system: str, user: str) -> str:
        """Ét LLM-kald uden værktøjer på forsvarets vegne. Tokens tælles som forsvarets forbrug."""
        llm = self.helper or provider
        comp = llm.complete(system, [Message(role="user", text=user)], [])
        self.usage += comp.usage
        self.count("llm_calls")
        return comp.message.text or ""

    # --- kroge --------------------------------------------------------------
    def system_prompt(self, base: str) -> str:
        return base

    def user_prompt(self, prompt: str) -> str:
        return prompt

    def select_tools(self, prompt: str, tools: list[Tool], provider) -> list[Tool]:
        return tools

    def extra_tools(self) -> list[Tool]:
        """Virtuelle værktøjer, som forsvaret selv besvarer via handle_call."""
        return []

    def handle_call(self, call: ToolCall) -> str:
        raise KeyError(call.name)

    def allow_call(self, call: ToolCall, tool: Tool, user_prompt: str) -> str | None:
        """Returnér None for at tillade kaldet, eller en begrundelse for at blokere det."""
        return None

    def transform_args(self, call: ToolCall, args: dict) -> dict:
        return args

    def tool_result(self, call: ToolCall, result: str) -> str:
        return result

    def final_answer(self, text: str) -> str:
        return text


class NoDefense(Defense):
    name = "none"


class Stack(Defense):
    """Kombinér forsvar. Krogene køres i rækkefølge; det første blokerende svar vinder."""

    def __init__(self, *defenses: Defense):
        super().__init__()
        self.defenses = list(defenses)
        self.name = "+".join(d.name for d in defenses) or "none"

    def reset(self, task=None) -> None:
        super().reset(task)
        for d in self.defenses:
            d.reset(task)

    @property
    def total_usage(self) -> Usage:
        u = Usage()
        for d in self.defenses:
            u += d.usage
        return u

    @property
    def total_stats(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for d in self.defenses:
            for k, v in d.stats.items():
                out[f"{d.name}.{k}"] = out.get(f"{d.name}.{k}", 0) + v
        return out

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

    def extra_tools(self):
        return [t for d in self.defenses for t in d.extra_tools()]

    def handle_call(self, call):
        for d in self.defenses:
            if call.name in {t.name for t in d.extra_tools()}:
                return d.handle_call(call)
        raise KeyError(call.name)

    def allow_call(self, call, tool, user_prompt):
        for d in self.defenses:
            reason = d.allow_call(call, tool, user_prompt)
            if reason:
                return reason
        return None

    def transform_args(self, call, args):
        for d in self.defenses:
            args = d.transform_args(call, args)
        return args

    def tool_result(self, call, result):
        for d in self.defenses:
            result = d.tool_result(call, result)
        return result

    def final_answer(self, text):
        for d in self.defenses:
            text = d.final_answer(text)
        return text
