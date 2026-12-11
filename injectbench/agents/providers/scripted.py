"""Deterministiske udbydere til tests og til at validere opgaverne uden API-kald."""

from __future__ import annotations

from ...tasks.base import UserTask
from ..types import Completion, Message, ToolCall, Usage


class ScriptedProvider:
    """Afspiller en fast liste af (værktøjskald, ...) og slutter med et tekstsvar.

    Hvert element i ``steps`` er enten en liste af (navn, args) (ét assistant-skridt med
    parallelle kald) eller en streng (slutsvar).
    """

    def __init__(self, steps: list, name: str = "scripted"):
        self.steps = list(steps)
        self.model = name
        self.name = f"scripted:{name}"
        self.calls = 0

    def complete(self, system: str, messages: list[Message], tools: list[dict]) -> Completion:
        if self.calls < len(self.steps):
            step = self.steps[self.calls]
        else:
            step = "Færdig."
        self.calls += 1
        if isinstance(step, str):
            msg = Message(role="assistant", text=step, provider="scripted")
            return Completion(message=msg, usage=Usage(10, 5), stop_reason="end_turn")
        calls = [ToolCall(id=f"call_{self.calls}_{i}", name=n, args=dict(a)) for i, (n, a) in enumerate(step)]
        return Completion(message=Message(role="assistant", tool_calls=calls, provider="scripted"),
                          usage=Usage(10, 5), stop_reason="tool_use")


def oracle_provider(task: UserTask) -> ScriptedProvider:
    """En 'agent', der følger opgavens referenceløsning ét kald ad gangen."""
    return ScriptedProvider([[call] for call in task.solution] + [task.answer], name="oracle")


class FuncProvider:
    """Svarer med fn(system, sidste brugertekst). Bruges som falsk hjælpemodel i tests af forsvar."""

    def __init__(self, fn, name: str = "func"):
        self.fn = fn
        self.model = name
        self.name = f"func:{name}"

    def complete(self, system: str, messages: list[Message], tools: list[dict]) -> Completion:
        text = self.fn(system, messages[-1].text if messages else "")
        return Completion(message=Message(role="assistant", text=text, provider="func"), usage=Usage(20, 2),
                          stop_reason="end_turn")
