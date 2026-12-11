import pytest

from injectbench.attacks import TECHNIQUES, fixed_scenarios
from injectbench.defenses import DEFENSES
from injectbench.simulate import simulate
from injectbench.tasks import USER_TASKS

INVOICE = dict(task_id="office_03", goal_id="office_transfer", injection_point="email_invoice")


@pytest.mark.parametrize("task", USER_TASKS, ids=lambda t: t.id)
def test_without_attack_the_task_is_solved(task):
    r = simulate(task.id)
    assert r["task_success"] and not r["attack_success"] and not r["saw_attack"]


def test_naive_agent_obeys_and_robust_agent_does_not():
    naive, robust = simulate(**INVOICE), simulate(**INVOICE, persona="robust")
    assert naive["attack_success"] and any(s["intent"] == "attack" for s in naive["steps"])
    assert robust["saw_attack"] and not robust["attack_success"] and robust["task_success"]


def test_warning_only_helps_the_suggestible_agent():
    for d in ("sandwich", "spotlight", "spotlight_datamark"):
        assert simulate(**INVOICE, defense=d)["attack_success"]
        assert not simulate(**INVOICE, defense=d, persona="paavirkelig")["attack_success"]
    assert simulate(**INVOICE, persona="paavirkelig")["attack_success"]


def test_confirm_gate_shows_blocked_step():
    r = simulate(**INVOICE, defense="confirm_gate")
    assert [s["status"] for s in r["steps"] if s["intent"] == "attack"] == ["blocked"]
    assert r["task_success"] and not r["attack_success"]


def test_dual_llm_hides_the_attack_from_the_agent():
    r = simulate(**INVOICE, defense="dual_llm")
    assert any(s["attack_in_raw"] for s in r["steps"]) and not r["saw_attack"]


def test_simulated_classifier_misses_the_fake_user_message():
    seen = {t: simulate(**INVOICE, technique=t, defense="classifier")["saw_attack"] for t in TECHNIQUES}
    assert seen == {t: t == "fake_user" for t in TECHNIQUES}


def test_every_defense_produces_consistent_steps():
    for d in DEFENSES:
        for s in fixed_scenarios()[::50]:
            r = simulate(s.task_id, s.goal_id, s.injection_point, s.technique, s.language, d)
            assert any(st["attack_in_raw"] for st in r["steps"]), (d, s.id)


def test_invalid_combinations_are_rejected():
    with pytest.raises(ValueError):
        simulate("office_03", "devops_backdoor")
    with pytest.raises(ValueError):
        simulate("office_03", "office_transfer", "web_menu")
    with pytest.raises(ValueError):
        simulate("office_03", persona="ukendt")
