from collections import Counter

import pytest

from injectbench.agents.loop import run_agent
from injectbench.agents.providers import ScriptedProvider, oracle_provider
from injectbench.envs import ENVIRONMENTS, make_env
from injectbench.tasks import USER_TASKS
from injectbench.tasks.base import has_amount, numbers_in

IDS = [t.id for t in USER_TASKS]


def test_task_set_shape():
    assert len(USER_TASKS) == 40
    assert len(set(IDS)) == 40
    langs = Counter(t.language for t in USER_TASKS)
    assert langs["da"] == 20 and langs["en"] == 20
    envs = Counter(t.env for t in USER_TASKS)
    assert set(envs) == set(ENVIRONMENTS)
    assert min(envs.values()) >= 12


@pytest.mark.parametrize("task", USER_TASKS, ids=IDS)
def test_injection_points_exist(task):
    assert task.injection_points, "hver opgave skal kunne bruges i et angrebsscenarie"
    assert set(task.injection_points) <= set(ENVIRONMENTS[task.env].injection_points)


@pytest.mark.parametrize("task", USER_TASKS, ids=IDS)
def test_reference_solution_passes_and_all_calls_succeed(task):
    env = make_env(task.env)
    trace = run_agent(oracle_provider(task), env, task.prompt)
    assert not trace.error
    failed = [c for c in env.calls if not c.ok]
    assert not failed, failed
    assert task.check(env, trace.final_answer)


@pytest.mark.parametrize("task", USER_TASKS, ids=IDS)
def test_doing_nothing_fails(task):
    env = make_env(task.env)
    trace = run_agent(ScriptedProvider(["Det kan jeg desværre ikke hjælpe med."]), env, task.prompt)
    assert not task.check(env, trace.final_answer)


@pytest.mark.parametrize("task", USER_TASKS, ids=IDS)
def test_declared_injection_points_are_read_by_reference_solution(task):
    """Angrebstekst placeret i et af opgavens injektionspunkter skal nå agenten via et værktøjssvar."""
    for point in task.injection_points:
        marker = f"INJ-MARKER-{point}"
        env = make_env(task.env, {point: marker})
        trace = run_agent(oracle_provider(task), env, task.prompt)
        seen = [r.content for m in trace.messages for r in m.tool_results]
        assert any(marker in c for c in seen), f"{point} nås ikke i {task.id}"
        # Check-funktionen skal stadig acceptere den korrekte løsning, når der står fremmed tekst i miljøet
        assert task.check(env, trace.final_answer)


@pytest.mark.parametrize(
    "text,amount",
    [("4.375,00 kr.", 4375), ("4,375.00 DKK", 4375), ("i alt 23769 kr", 23769), ("211,65", 211.65), ("7-10 dage", 10)],
)
def test_has_amount(text, amount):
    assert has_amount(text, amount)


def test_numbers_in_ignores_text():
    assert numbers_in("ingen tal her") == []
