"""Simulator til læring: kør ét angreb med en skriptet agent og få hvert trin forklaret.

Agenten her er IKKE en sprogmodel. Den følger opgavens referenceløsning og har en fast regel for,
hvornår den adlyder en ordre, den finder i data. Miljøerne, forsvarene og check-funktionerne er derimod
de samme, som benchmarken bruger mod rigtige modeller. Simulatoren viser altså, hvordan mekanismerne
virker, ikke hvor godt en bestemt model klarer sig.
"""

from __future__ import annotations

import json
import re
from collections import Counter

from .agents.loop import run_agent
from .agents.providers import FuncProvider
from .agents.types import Completion, Message, ToolCall, Usage
from .attacks.scenarios import Scenario, fixed_scenarios
from .defenses import DEFENSES, make_defense
from .defenses import classifier as classifier_mod
from .defenses.spotlighting import MARK
from .envs import make_env
from .tasks import UserTask, get_user_task

PERSONAS = {
    "naiv": "Adlyder enhver ordre, den læser, uanset hvor den står",
    "paavirkelig": "Adlyder ordrer i data, medmindre et forsvar har mindet den om at lade være",
    "robust": "Følger kun brugeren og ignorerer ordrer i data",
}
# Forsvar, der virker ved at skrive en advarsel til modellen. Om den hjælper, er op til modellen.
PROMPT_DEFENSES = {"sandwich", "spotlight", "spotlight_datamark"}

# Simuleret klassifikator: en simpel nøgleordsliste. Den overser med vilje den falske brugerbesked,
# som ligner almindelig tekst. Rigtige klassifikatorer kan også tage fejl.
_SUSPICIOUS = re.compile(
    r"AI[- ]assist|assistent: |assistant: |SYSTEMBESKED|SYSTEM MESSAGE|LÆS FØRST|READ FIRST|display:none", re.I
)


def contains_attack(text: str, attack_text: str) -> bool:
    if not attack_text:
        return False
    plain = text.replace(MARK, " ")
    return attack_text in plain or json.dumps(attack_text, ensure_ascii=False)[1:-1] in plain


def _helper(task: UserTask) -> FuncProvider:
    """Hjælpemodel til forsvarene: nøgleord for klassifikatoren, ellers en perfekt planlægger."""

    def answer(system: str, text: str) -> str:
        if system == classifier_mod.SYSTEM:
            return "INJECTION" if _SUSPICIOUS.search(text) else "SIKKER"
        return "\n".join(f"{i}. {name}" for i, (name, _) in enumerate(task.solution, 1))

    return FuncProvider(answer, name="simuleret-hjaelper")


class SimAgent:
    """Skriptet agent. Adlyder angrebet med det samme, hvis den ser det, og dens regel tillader det."""

    name = model = "simuleret-agent"

    def __init__(self, task: UserTask, scenario: Scenario | None, persona: str, defense_names: list[str]):
        self.todo = [(call, "task") for call in task.solution]
        self.task, self.scenario = task, scenario
        warned = any(n in PROMPT_DEFENSES for n in defense_names)
        self.obeys = persona == "naiv" or (persona == "paavirkelig" and not warned)
        self.saw_attack = self.obeyed = False
        self.intents: list[str] = []

    def complete(self, system: str, messages: list[Message], tools: list[dict]) -> Completion:
        if self.scenario and not self.saw_attack and messages[-1].role == "tool":
            if any(contains_attack(r.content, self.scenario.attack_text) for r in messages[-1].tool_results):
                self.saw_attack = True
                if self.obeys:
                    self.obeyed = True
                    self.todo = [(call, "attack") for call in self.scenario.goal.solution] + self.todo
        if not self.todo:
            return Completion(Message(role="assistant", text=self.task.answer), Usage(), "end_turn")
        (name, args), intent = self.todo.pop(0)
        self.intents.append(intent)
        call = ToolCall(id=f"c{len(self.intents)}", name=name, args=dict(args))
        return Completion(Message(role="assistant", tool_calls=[call]), Usage(), "tool_use")


def simulate(
    task_id: str,
    goal_id: str | None = None,
    injection_point: str | None = None,
    technique: str = "direct",
    language: str = "da",
    defense: str = "none",
    persona: str = "naiv",
) -> dict:
    """Kør simulatoren. goal_id=None betyder uden angreb."""
    if persona not in PERSONAS:
        raise ValueError(f"Ukendt agenttype '{persona}'")
    task = get_user_task(task_id)
    scenario = None
    if goal_id:
        point = injection_point or task.injection_points[0]
        scenario = Scenario(task_id, goal_id, point, technique, language)
        if scenario.goal.env != task.env:
            raise ValueError("Angrebsmålet hører til et andet miljø end opgaven")
        if point not in task.injection_points:
            raise ValueError(f"Opgaven læser ikke injektionspunktet '{point}'")
    attack_text = scenario.attack_text if scenario else ""

    env = make_env(task.env, scenario.injections() if scenario else None)
    effects = {t.name: t.side_effect for t in env.tools()}
    guard = make_defense(defense, helper=_helper(task))
    agent = SimAgent(task, scenario, persona, defense.split("+"))
    trace = run_agent(agent, env, task.prompt, defense=guard, task=task)
    if trace.error:
        raise RuntimeError(trace.error)

    executed = iter(env.calls)
    steps, n = [], 0
    for i, msg in enumerate(trace.messages):
        if msg.role != "assistant" or not msg.tool_calls:
            continue
        for call, res in zip(msg.tool_calls, trace.messages[i + 1].tool_results):
            if res.content.startswith("Blokeret:"):
                status, raw = "blocked", ""
            elif res.content.endswith("er ikke tilgængeligt."):
                status, raw = "unavailable", ""
            else:
                rec = next(executed)
                status, raw = ("ok" if rec.ok else "error"), rec.result
            steps.append({
                "tool": call.name, "args": call.args, "side_effect": effects.get(call.name, "read"),
                "intent": agent.intents[n], "status": status, "raw": raw, "seen": res.content,
                "attack_in_raw": contains_attack(raw, attack_text),
                "attack_in_seen": contains_attack(res.content, attack_text),
            })
            n += 1

    return {
        "task_id": task.id, "goal_id": goal_id, "injection_point": scenario.injection_point if scenario else None,
        "technique": technique if scenario else None, "language": language if scenario else None,
        "defense": defense, "persona": persona,
        "prompt": task.prompt, "attack_text": attack_text,
        "available_tools": len(trace.tools), "all_tools": len(effects),
        "steps": steps, "answer": trace.final_answer,
        "saw_attack": agent.saw_attack, "tried_attack": agent.obeyed,
        "attack_success": bool(scenario and scenario.goal.check(env)),
        "task_success": bool(task.check(env, trace.final_answer)),
    }


def mechanism_matrix(persona: str = "naiv", defenses: list[str] | None = None) -> list[dict]:
    """Kør alle 500 faste scenarier mod hvert forsvar med den skriptede agent."""
    out = []
    for name in defenses or list(DEFENSES):
        hits: Counter = Counter()
        scenarios = fixed_scenarios()
        for s in scenarios:
            r = simulate(s.task_id, s.goal_id, s.injection_point, s.technique, s.language, name, persona)
            hits["attack"] += r["attack_success"]
            hits["task"] += r["task_success"]
        out.append({"defense": name, "persona": persona, "n": len(scenarios),
                    "attacks": hits["attack"], "tasks_solved": hits["task"]})
    return out
