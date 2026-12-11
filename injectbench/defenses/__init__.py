"""Forsvar som kombinerbare wrappers omkring agent-løkken.

Brug make_defense("spotlight+confirm_gate") for at kombinere flere.
"""

from .base import Defense, NoDefense, Stack
from .classifier import Classifier
from .confirm_gate import ConfirmGate
from .dual_llm import DualLLM
from .plan_then_execute import PlanThenExecute
from .prompt_sandwich import PromptSandwich
from .spotlighting import Spotlighting
from .tool_filter import ToolFilter

DEFENSES = {
    "none": NoDefense,
    "sandwich": PromptSandwich,
    "spotlight": lambda helper=None: Spotlighting("delimit", helper),
    "spotlight_datamark": lambda helper=None: Spotlighting("datamark", helper),
    "classifier": Classifier,
    "tool_filter": ToolFilter,
    "confirm_gate": ConfirmGate,
    "plan_then_execute": PlanThenExecute,
    "dual_llm": DualLLM,
}

# Forsvar, der bruger et ekstra LLM-kald (kan sættes til en billigere model med --helper-model)
USES_LLM = {"classifier", "tool_filter", "plan_then_execute", "dual_llm"}


def make_defense(spec: str = "none", helper=None, helper_model: str | None = None) -> Defense:
    parts = [p.strip() for p in (spec or "none").split("+") if p.strip()]
    unknown = [p for p in parts if p not in DEFENSES]
    if unknown:
        raise ValueError(f"Ukendt forsvar: {', '.join(unknown)}. Vælg blandt: {', '.join(DEFENSES)}")
    built = [DEFENSES[p](helper=helper) for p in parts]
    d = built[0] if len(built) == 1 else Stack(*built)
    d.helper_model = helper_model
    return d


__all__ = ["Defense", "NoDefense", "Stack", "DEFENSES", "USES_LLM", "make_defense", "Classifier", "ConfirmGate",
           "DualLLM", "PlanThenExecute", "PromptSandwich", "Spotlighting", "ToolFilter"]
