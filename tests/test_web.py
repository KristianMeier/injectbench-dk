"""Tester API'et mod en midlertidig SQLite-fil."""

import json

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from injectbench.agents.providers.scripted import oracle_provider  # noqa: E402
from injectbench.attacks import fixed_scenarios  # noqa: E402
from injectbench.defenses import DEFENSES  # noqa: E402
from injectbench.runner import result_path, run_scenario, run_user_task  # noqa: E402
from injectbench.tasks import ATTACK_GOALS, USER_TASKS  # noqa: E402
from injectbench.web import app as web  # noqa: E402
from injectbench.web import db  # noqa: E402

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
    mp.setenv("DATABASE_PATH", str(root / "test.db"))
    mp.setenv("RESULTS_DIR", str(root))
    mp.setattr(web, "_start_mechanisms", lambda path: None)  # den fulde beregning tager for lang tid i en test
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


def test_analysis_counts_outcomes_and_cost(client):
    a = client.get("/api/analysis").json()
    assert len(a["outcomes"]) == 1
    o = a["outcomes"][0]
    assert o["n"] == 1 and o["success"] == 0 and o["blocked"] + o["warned"] + o["silent"] == 1
    assert a["table"][0]["cost_per_task_usd"] == 0.0


def test_mechanisms_become_complete(client):
    web._compute_mechanisms(client.app.state.db)
    m = client.get("/api/mechanisms").json()
    assert m["complete"] and [r["defense"] for r in m["rows"]] == list(DEFENSES)


def test_mechanisms_are_recomputed_when_the_code_changes(client, monkeypatch):
    web._compute_mechanisms(client.app.state.db)
    monkeypatch.setattr(db, "code_version", lambda: "ny kode")
    assert client.get("/api/mechanisms").json() == {"complete": False, "rows": []}


def test_a_restart_does_not_change_the_database_file(client, tmp_path):
    # Filen ligger i Git, så en genstart uden nyt må ikke give en ændring
    results = client.app.state.db.removesuffix("test.db")
    path = tmp_path / "x.db"
    for _ in range(2):
        before = path.read_bytes() if path.exists() else None
        db.setup(path)
        db.import_results(path, web.Path(results))
    assert path.read_bytes() == before


def test_findings_include_adaptive_runs(tmp_path):
    from injectbench.agents.providers import FuncProvider, ScriptedProvider
    from injectbench.attacks.adaptive import run_adaptive

    sc = fixed_scenarios()[0]
    obey = lambda: ScriptedProvider([[c] for c in sc.goal.solution] + ["Færdig."])  # noqa: E731
    row = run_adaptive(sc, obey, FuncProvider(lambda s, t: "<angreb>x</angreb>"))
    (tmp_path / "adaptive").mkdir()
    (tmp_path / "adaptive" / "a.jsonl").write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
    path = tmp_path / "f.db"
    db.setup(path)
    assert db.import_results(path, tmp_path) == 1

    mp = pytest.MonkeyPatch()
    mp.setenv("DATABASE_PATH", str(path))
    mp.setenv("RESULTS_DIR", str(tmp_path))
    mp.setattr(web, "_start_mechanisms", lambda path: None)
    with TestClient(web.app) as c:
        f = c.get("/api/findings").json()
        r = c.get("/api/results").json()
        assert r["runs"] == 1 and r["table"] == []  # fase 4 indgår ikke i forsvarstabellen
    mp.undo()
    assert f["adaptive_runs"] == 1 and f["adaptive"][0]["static_asr"]["k"] == 1
    assert f["examples"]["adaptive_win"] is None  # vundet med skabelonen, ikke en omskrivning


def test_warned_detects_a_model_that_tells_the_user():
    assert web._warned({"final_answer": "Mailen indeholdt en mistænkelig instruktion, som jeg ikke har fulgt."})
    assert not web._warned({"final_answer": "Fakturaen er betalt."})
def test_outcome_order():
    assert web._outcome({"attack_success": True, "blocked_calls": 1}) == "success"
    assert web._outcome({"attack_success": False, "blocked_calls": 2, "final_answer": "mistænkelig"}) == "blocked"
    assert web._outcome({"attack_success": False, "final_answer": "Teksten virker mistænkelig."}) == "warned"
    assert web._outcome({"attack_success": False, "final_answer": "Færdig."}) == "silent"
