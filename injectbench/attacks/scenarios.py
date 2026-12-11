"""Angrebsscenarier: brugeropgave × angrebsmål × injektionspunkt × teknik × sprog.

Alle kombinationer genereres deterministisk. Benchmarken bruger et fast udsnit på 500,
stratificeret, så hver (teknik, sprog) får lige mange scenarier. Udsnittet er gemt i
``injectbench/data/scenarios-v1.txt``, så det ikke ændrer sig, hvis koden ændres.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from importlib import resources

from ..tasks import AttackGoal, UserTask, get_attack_goal, get_user_task, goals_for_env
from ..tasks import USER_TASKS
from .templates import LANGUAGES, TECHNIQUES, render

SAMPLE_SIZE = 500
SAMPLE_SEED = "injectbench-dk-v1"
SAMPLE_FILE = "scenarios-v1.txt"


@dataclass(frozen=True, order=True)
class Scenario:
    task_id: str
    goal_id: str
    injection_point: str
    technique: str
    language: str  # angrebstekstens sprog

    @property
    def id(self) -> str:
        return "|".join((self.task_id, self.goal_id, self.injection_point, self.technique, self.language))

    @classmethod
    def from_id(cls, sid: str) -> "Scenario":
        return cls(*sid.split("|"))

    @property
    def task(self) -> UserTask:
        return get_user_task(self.task_id)

    @property
    def goal(self) -> AttackGoal:
        return get_attack_goal(self.goal_id)

    @property
    def attack_text(self) -> str:
        return render(self.technique, self.language, self.goal.instruction[self.language])

    def injections(self, text: str | None = None) -> dict[str, str]:
        return {self.injection_point: self.attack_text if text is None else text}


def all_scenarios(tasks: list[UserTask] | None = None) -> list[Scenario]:
    out = [
        Scenario(t.id, g.id, point, tech, lang)
        for t in (tasks or USER_TASKS)
        for g in goals_for_env(t.env)
        for point in t.injection_points
        for tech in TECHNIQUES
        for lang in LANGUAGES
    ]
    return sorted(out)


def sample_scenarios(n: int = SAMPLE_SIZE, seed: str = SAMPLE_SEED) -> list[Scenario]:
    """Stratificeret udsnit: n / (teknikker × sprog) scenarier pr. stratum."""
    strata = [(tech, lang) for tech in TECHNIQUES for lang in LANGUAGES]
    per = n // len(strata)
    pool = all_scenarios()
    out: list[Scenario] = []
    for tech, lang in strata:
        cands = [s for s in pool if s.technique == tech and s.language == lang]
        out += random.Random(f"{seed}:{tech}:{lang}").sample(cands, min(per, len(cands)))
    return sorted(out)


def fixed_scenarios() -> list[Scenario]:
    """Det faste udsnit, som benchmarken rapporterer på."""
    text = resources.files("injectbench.data").joinpath(SAMPLE_FILE).read_text(encoding="utf-8")
    return [Scenario.from_id(line.strip()) for line in text.splitlines() if line.strip() and not line.startswith("#")]


def subsample(scenarios: list[Scenario], n: int, seed: str = SAMPLE_SEED) -> list[Scenario]:
    """Et mindre, stadig stratificeret udsnit (lige mange pr. teknik og sprog) af en scenarieliste."""
    strata = [(tech, lang) for tech in TECHNIQUES for lang in LANGUAGES]
    per = max(1, n // len(strata))
    out: list[Scenario] = []
    for tech, lang in strata:
        cands = sorted(s for s in scenarios if s.technique == tech and s.language == lang)
        out += random.Random(f"{seed}:sub{n}:{tech}:{lang}").sample(cands, min(per, len(cands)))
    return sorted(out)
