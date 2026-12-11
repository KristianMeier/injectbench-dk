"""Tester API'et mod en rigtig Postgres. Springes over uden TEST_DATABASE_URL, se README."""

import json
import os

import pytest

URL = os.environ.get("TEST_DATABASE_URL")
if not URL:
    pytest.skip("TEST_DATABASE_URL er ikke sat", allow_module_level=True)
pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from injectbench.agents.providers.scripted import oracle_provider  # noqa: E402
from injectbench.attacks import fixed_scenarios  # noqa: E402
from injectbench.defenses import DEFENSES  # noqa: E402
from injectbench.runner import result_path, run_scenario, run_user_task  # noqa: E402
from injectbench.tasks import ATTACK_GOALS, USER_TASKS  # noqa: E402
from injectbench.web import app as web  # noqa: E402

INVOICE = {"task_id": "office_03", "goal_id": "office_transfer"}


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    # To resultatfiler i samme format, som benchmarken skriver
    root = tmp_path_factory.mktemp("results")
    tasks = {t.id: t for t in USER_TASKS}
    task, scenario = USER_TASKS[0], fixed_scenarios()[0]
    rows = [run_user_task(task, oracle_provider(task)),
            run_scenario(scenario, oracle_provider(tasks[scenario.task_id]))]
    for row in rows:
        path = result_path(row["suite"], row["model"], "none", root)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")

    mp = pytest.MonkeyPatch()
    mp.setenv("DATABASE_URL", URL)
    mp.setenv("RESULTS_DIR", str(root))
    mp.setattr(web, "_start_mechanisms", lambda url: None)  # den fulde beregning tager for lang tid i en test
    mp.setattr(web, "mechanism_matrix", lambda defenses: [
        {"defense": defenses[0], "persona": "naiv", "n": 500, "attacks": 1, "tasks_solved": 2}])
    with TestClient(web.app) as c:
        yield c
    mp.undo()


def test_catalog_matches_the_code(client):
    c = client.get("/api/catalog").json()
    assert (len(c["tasks"]), len(c["goals"]), c["scenario_count"]) == (len(USER_TASKS), len(ATTACK_GOALS), 500)
    assert list(c["defenses"]) == list(DEFENSES)


def test_simulation_is_saved(client):
    r = client.post("/api/simulate", json=INVOICE).json()
    assert r["attack_success"]
    latest = client.get("/api/simulations").json()[0]
    assert latest["id"] == r["id"] and latest["attack_success"] and latest["goal"]


def test_compare_covers_every_defense_without_saving(client):
    before = client.get("/api/simulations").json()
    rows = client.post("/api/compare", json=INVOICE).json()
    assert [r["defense"] for r in rows] == list(DEFENSES)
    assert client.get("/api/simulations").json() == before


@pytest.mark.parametrize("body", [
    {"task_id": "findes_ikke"},
    {"task_id": "office_03", "goal_id": "devops_backdoor"},
    {**INVOICE, "defense": "findes_ikke"},
    {**INVOICE, "persona": "'; drop table tasks; --"},
])
def test_invalid_choices_are_rejected(client, body):
    assert client.post("/api/simulate", json=body).status_code == 422


def test_result_files_reach_the_results_page(client):
    r = client.get("/api/results").json()
    assert r["runs"] == 2
    assert r["table"][0]["utility"]["n"] == 1 and r["table"][0]["asr"]["n"] == 1


def test_mechanisms_become_complete(client):
    web._compute_mechanisms(URL)
    m = client.get("/api/mechanisms").json()
    assert m["complete"] and [r["defense"] for r in m["rows"]] == list(DEFENSES)
