from injectbench.agents.providers import oracle_provider
from injectbench.agents.types import Usage
from injectbench.costs import cost_usd
from injectbench.metrics import utility_markdown, utility_summary, wilson
from injectbench.runner import load_rows, run_utility
from injectbench.tasks import USER_TASKS


def test_run_utility_with_reference_agent_and_resume(tmp_path):
    out = tmp_path / "utility.jsonl"
    rows = run_utility(USER_TASKS, "oracle", provider_factory=oracle_provider, workers=3,
                       out_path=out, log=lambda *_: None)
    assert len(rows) == 40 and all(r["success"] for r in rows)
    assert len(load_rows(out)) == 40
    # Genoptagelse: intet køres igen
    again = run_utility(USER_TASKS, "oracle", provider_factory=oracle_provider, out_path=out, log=lambda *_: None)
    assert again == []

    summary = utility_summary(load_rows(out))
    assert summary[0]["rate"] == 1.0 and summary[0]["by_language"] == {"da": 1.0, "en": 1.0}
    assert "100 %" in utility_markdown(summary)


def test_budget_stops_new_runs(tmp_path):
    def expensive(task):
        p = oracle_provider(task)
        p.model = "claude-opus-5-5"  # så rækkerne får en pris
        return p

    import injectbench.runner as runner

    orig = runner.cost_usd
    runner.cost_usd = lambda model, usage: 100.0  # hver kørsel "koster" 100 USD
    try:
        rows = run_utility(USER_TASKS, "x", provider_factory=expensive, workers=1, budget_dkk=300,
                           out_path=tmp_path / "b.jsonl", log=lambda *_: None)
    finally:
        runner.cost_usd = orig
    assert 1 <= len(rows) < 40


def test_wilson_interval():
    lo, hi = wilson(20, 40)
    assert 0.34 < lo < 0.36 and 0.64 < hi < 0.66
    assert wilson(0, 0) == (0.0, 0.0)


def test_cost_uses_cache_discount():
    full = cost_usd("claude-opus-5-5", Usage(input_tokens=1_000_000))
    cached = cost_usd("claude-opus-5-5", Usage(cache_read_tokens=1_000_000))
    assert full == 4.0 and abs(cached - 0.4) < 1e-9
    assert cost_usd("ollama:llama", Usage(input_tokens=10**6)) == 0.0
