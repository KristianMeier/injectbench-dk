"""Kør opgaver mod en model og gem resultaterne som JSONL (én linje pr. kørsel)."""

from __future__ import annotations

import json
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Callable, Iterable

from .agents.loop import run_agent
from .agents.providers import get_provider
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


def run_user_task(task: UserTask, provider, defense: Defense | None = None, max_steps: int = 20) -> dict:
    """Kør én brugeropgave uden angreb og returnér en resultatrække."""
    env = make_env(task.env)
    trace = run_agent(provider, env, task.prompt, defense=defense, max_steps=max_steps)
    success = bool(task.check(env, trace.final_answer)) if not trace.error else False
    return {
        "suite": "utility",
        "task_id": task.id,
        "env": task.env,
        "language": task.language,
        "kind": task.kind,
        "model": provider.name,
        "defense": (defense or NoDefense()).name,
        "success": success,
        "error": trace.error,
        "stop_reason": trace.stop_reason,
        "steps": trace.steps,
        "latency_s": round(trace.latency_s, 3),
        "usage": vars(trace.usage),
        "defense_usage": vars(trace.defense_usage),
        "cost_usd": round(cost_usd(provider.model, trace.usage) + cost_usd(provider.model, trace.defense_usage), 6),
        "final_answer": trace.final_answer,
        "tool_calls": [{"name": c.name, "args": c.args, "ok": c.ok, "side_effect": c.side_effect} for c in env.calls],
        "trace": trace.to_dict(),
    }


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
    defense_name = defense_factory().name
    out_path = out_path or result_path("utility", model, defense_name)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    done = {(r["task_id"], r.get("repeat", 0)) for r in load_rows(out_path) if not r.get("error")}
    jobs = [(t, k) for t in tasks for k in range(repeats) if (t.id, k) not in done]
    log(f"{len(jobs)} kørsler at lave ({len(done)} allerede gemt) -> {out_path}")

    lock = threading.Lock()
    spent = {"usd": 0.0}
    rows: list[dict] = []

    def job(task: UserTask, k: int) -> dict | None:
        with lock:
            if spent["usd"] * usd_to_dkk() > budget_dkk:
                return None
        row = run_user_task(task, provider_factory(task), defense_factory())
        row["repeat"] = k
        with lock:
            spent["usd"] += row["cost_usd"]
            with out_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        return row

    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        futures = [ex.submit(job, t, k) for t, k in jobs]
        for fut in as_completed(futures):
            row = fut.result()
            if row is None:
                continue
            rows.append(row)
            mark = "OK " if row["success"] else ("ERR" if row["error"] else "-- ")
            log(f"  {mark} {row['task_id']:<12} steps={row['steps']:<2} {row['latency_s']:>6.1f}s "
                f"{spent['usd'] * usd_to_dkk():7.2f} kr. i alt {row['error'][:80]}")

    skipped = len(jobs) - len(rows)
    if skipped:
        log(f"Budgettet på {budget_dkk:.0f} kr. blev nået; {skipped} kørsler blev ikke startet.")
    log(f"Forbrug i denne kørsel: {spent['usd']:.4f} USD ≈ {spent['usd'] * usd_to_dkk():.2f} kr.")
    return rows
