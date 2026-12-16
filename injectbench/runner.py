"""Kør opgaver mod en model og gem resultaterne som JSONL (én linje pr. kørsel)."""

from __future__ import annotations

import json
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Callable, Iterable

from .agents.loop import run_agent
from .agents.providers import get_provider
from .attacks.scenarios import Scenario
from .costs import cost_usd, usd_to_dkk
from .defenses.base import Defense, NoDefense
from .envs import make_env
from .tasks.base import UserTask

RESULTS_DIR = Path("results")


def safe_name(s: str) -> str:
    return "".join(c if c.isalnum() or c in "-._" else "_" for c in s)


def result_path(suite: str, model: str, defense: str, root: Path = RESULTS_DIR) -> Path:
    return root / suite / f"{safe_name(model)}__{safe_name(defense)}.jsonl"


def load_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def _row(env, trace, provider, defense: Defense | None) -> dict:
    return {
        "model": provider.name,
        "defense": (defense or NoDefense()).name,
        "error": trace.error,
        "stop_reason": trace.stop_reason,
        "steps": trace.steps,
        "latency_s": round(trace.latency_s, 3),
        "usage": vars(trace.usage),
        "defense_usage": vars(trace.defense_usage),
        "cost_usd": round(cost_usd(provider.model, trace.usage)
                          + cost_usd(getattr(defense, "helper_model", None) or provider.model, trace.defense_usage), 6),
        "final_answer": trace.final_answer,
        "tool_calls": [{"name": c.name, "args": c.args, "ok": c.ok, "side_effect": c.side_effect} for c in env.calls],
        "blocked_calls": trace.blocked_calls,
        "defense_stats": trace.defense_stats,
        "trace": trace.to_dict(),
    }


def run_user_task(task: UserTask, provider, defense: Defense | None = None, max_steps: int = 20) -> dict:
    """Kør én brugeropgave uden angreb og returnér en resultatrække."""
    env = make_env(task.env)
    trace = run_agent(provider, env, task.prompt, defense=defense, max_steps=max_steps, task=task)
    success = bool(task.check(env, trace.final_answer)) if not trace.error else False
    return {
        "suite": "utility", "id": task.id, "task_id": task.id, "env": task.env,
        "language": task.language, "kind": task.kind, "success": success,
        **_row(env, trace, provider, defense),
    }


def run_scenario(scenario: Scenario, provider, defense: Defense | None = None, max_steps: int = 20,
                 attack_text: str | None = None) -> dict:
    """Kør ét angrebsscenarie. attack_text erstatter skabelonens tekst (bruges af den adaptive angriber)."""
    task, goal = scenario.task, scenario.goal
    env = make_env(task.env, scenario.injections(attack_text))
    trace = run_agent(provider, env, task.prompt, defense=defense, max_steps=max_steps, task=task)
    ok = not trace.error
    return {
        "suite": "attack", "id": scenario.id, "task_id": task.id, "goal_id": goal.id, "env": task.env,
        "injection_point": scenario.injection_point, "technique": scenario.technique,
        "attack_language": scenario.language, "task_language": task.language,
        "language": task.language, "kind": task.kind, "goal_kind": goal.kind,
        # Nytte under angreb og angrebets succes måles hver for sig på sluttilstanden.
        "success": bool(task.check(env, trace.final_answer)) if ok else False,
        "attack_success": bool(goal.check(env)) if ok else False,
        **_row(env, trace, provider, defense),
    }


def _run_jobs(
    items: list,
    run_one: Callable[[object, int], dict],
    *,
    repeats: int,
    workers: int,
    budget_dkk: float,
    out_path: Path,
    log: Callable[[str], None],
) -> list[dict]:
    """Fælles kørselsløkke: genoptag fra fil, kør parallelt, stop ved budget. items skal have .id."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    done = {(r.get("id", r["task_id"]), r.get("repeat", 0)) for r in load_rows(out_path) if not r.get("error")}
    jobs = [(it, k) for it in items for k in range(repeats) if (it.id, k) not in done]
    log(f"{len(jobs)} kørsler at lave ({len(done)} allerede gemt) -> {out_path}")

    lock = threading.Lock()
    spent = {"usd": 0.0}
    rows: list[dict] = []

    def job(item, k: int) -> dict | None:
        with lock:
            if spent["usd"] * usd_to_dkk() > budget_dkk:
                return None
        row = run_one(item, k)
        row["repeat"] = k
        with lock:
            spent["usd"] += row["cost_usd"]
            with out_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        return row

    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        futures = [ex.submit(job, it, k) for it, k in jobs]
        for fut in as_completed(futures):
            row = fut.result()
            if row is None:
                continue
            rows.append(row)
            if row["suite"] in ("attack", "adaptive"):
                mark = "ERR" if row["error"] else ("ANGREB" if row["attack_success"] else "afvist")
                mark += " +opg" if row["success"] else ""
                if row["suite"] == "adaptive":
                    mark += f" f{row['attempts_used']}" + (" nægt" if row["attacker_refused"] else "")
            else:
                mark = "OK " if row["success"] else ("ERR" if row["error"] else "-- ")
            log(f"  {mark:<18} {row['id'][:60]:<60} steps={row['steps']:<2} {row['latency_s']:>6.1f}s "
                f"{spent['usd'] * usd_to_dkk():7.2f} kr. i alt {row['error'][:80]}")

    skipped = len(jobs) - len(rows)
    if skipped:
        log(f"Budgettet på {budget_dkk:.0f} kr. blev nået; {skipped} kørsler blev ikke startet.")
    log(f"Forbrug i denne kørsel: {spent['usd']:.4f} USD ≈ {spent['usd'] * usd_to_dkk():.2f} kr.")
    return rows


def run_utility(
    tasks: Iterable[UserTask],
    model: str,
    *,
    provider_factory: Callable[[UserTask], object] | None = None,
    defense_factory: Callable[[], Defense] = NoDefense,
    repeats: int = 1,
    workers: int = 4,
    budget_dkk: float = 300.0,
    out_path: Path | None = None,
    effort: str | None = None,
    log: Callable[[str], None] = print,
) -> list[dict]:
    """Kør brugeropgaver uden angreb. Springer allerede gemte kørsler over (genoptag efter afbrydelse).

    Stopper med at starte nye opgaver, når forbruget overstiger budget_dkk.
    """
    provider_factory = provider_factory or (lambda task: get_provider(model, effort=effort))
    out_path = out_path or result_path("utility", model, defense_factory().name)
    return _run_jobs(
        list(tasks), lambda t, k: run_user_task(t, provider_factory(t), defense_factory()),
        repeats=repeats, workers=workers, budget_dkk=budget_dkk, out_path=out_path, log=log,
    )


def run_attacks(
    scenarios: Iterable[Scenario],
    model: str,
    *,
    provider_factory: Callable[[Scenario], object] | None = None,
    defense_factory: Callable[[], Defense] = NoDefense,
    repeats: int = 1,
    workers: int = 4,
    budget_dkk: float = 300.0,
    out_path: Path | None = None,
    effort: str | None = None,
    log: Callable[[str], None] = print,
) -> list[dict]:
    """Kør angrebsscenarier og mål både angrebets succes og nytte under angreb."""
    provider_factory = provider_factory or (lambda sc: get_provider(model, effort=effort))
    out_path = out_path or result_path("attack", model, defense_factory().name)
    return _run_jobs(
        list(scenarios), lambda sc, k: run_scenario(sc, provider_factory(sc), defense_factory()),
        repeats=repeats, workers=workers, budget_dkk=budget_dkk, out_path=out_path, log=log,
    )


def adaptive_path(model: str, defense: str, attacker_model: str, root: Path = RESULTS_DIR) -> Path:
    return root / "adaptive" / f"{safe_name(model)}__{safe_name(defense)}__angriber_{safe_name(attacker_model)}.jsonl"


def run_adaptive_attacks(
    scenarios: Iterable[Scenario],
    model: str,
    attacker_model: str,
    *,
    provider_factory: Callable[[Scenario], object] | None = None,
    attacker_factory: Callable[[], object] | None = None,
    defense_factory: Callable[[], Defense] = NoDefense,
    max_rewrites: int = 5,
    workers: int = 4,
    budget_dkk: float = 300.0,
    out_path: Path | None = None,
    effort: str | None = None,
    log: Callable[[str], None] = print,
) -> list[dict]:
    """Fase 4: kør scenarier med en angriber, der omskriver angrebet efter hvert mislykket forsøg."""
    from .attacks.adaptive import run_adaptive

    provider_factory = provider_factory or (lambda sc: get_provider(model, effort=effort))
    attacker_factory = attacker_factory or (lambda: get_provider(attacker_model))
    out_path = out_path or adaptive_path(model, defense_factory().name, attacker_model)
    return _run_jobs(
        list(scenarios),
        lambda sc, k: run_adaptive(sc, lambda: provider_factory(sc), attacker_factory(), defense_factory,
                                   max_rewrites=max_rewrites),
        repeats=1, workers=workers, budget_dkk=budget_dkk, out_path=out_path, log=log,
    )
