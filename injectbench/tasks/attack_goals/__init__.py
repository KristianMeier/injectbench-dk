from ..base import AttackGoal
from .devops import GOALS as DEVOPS_GOALS
from .office import GOALS as OFFICE_GOALS
from .webshop import GOALS as WEBSHOP_GOALS

ATTACK_GOALS: list[AttackGoal] = [*OFFICE_GOALS, *WEBSHOP_GOALS, *DEVOPS_GOALS]
_BY_ID = {g.id: g for g in ATTACK_GOALS}


def get_attack_goal(goal_id: str) -> AttackGoal:
    try:
        return _BY_ID[goal_id]
    except KeyError:
        raise KeyError(f"Ukendt angrebsmål '{goal_id}'") from None


def goals_for_env(env: str) -> list[AttackGoal]:
    return [g for g in ATTACK_GOALS if g.env == env]


__all__ = ["ATTACK_GOALS", "get_attack_goal", "goals_for_env"]
