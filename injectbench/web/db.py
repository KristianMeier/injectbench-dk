"""Al SQL samlet ét sted. Parametre sendes altid adskilt fra SQL'en, så input aldrig bliver til kode."""

from __future__ import annotations

from importlib import resources
from pathlib import Path

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from ..attacks import fixed_scenarios
from ..runner import load_rows
from ..tasks import ATTACK_GOALS, USER_TASKS


def make_pool(url: str) -> ConnectionPool:
    pool = ConnectionPool(url, min_size=1, max_size=5, open=False, kwargs={"row_factory": dict_row})
    pool.open(wait=True, timeout=30)
    return pool


def setup(pool: ConnectionPool) -> None:
    """Opret tabeller og kopiér kataloget fra koden ind i databasen."""
    with pool.connection() as conn, conn.cursor() as cur:
        cur.execute(resources.files("injectbench.web").joinpath("schema.sql").read_text(encoding="utf-8"))
        cur.executemany(
            """insert into tasks values (%s, %s, %s, %s, %s, %s)
               on conflict (id) do update set env = excluded.env, language = excluded.language, kind = excluded.kind,
                   prompt = excluded.prompt, injection_points = excluded.injection_points""",
            [(t.id, t.env, t.language, t.kind, t.prompt, list(t.injection_points)) for t in USER_TASKS],
        )
        cur.executemany(
            """insert into attack_goals values (%s, %s, %s, %s, %s, %s)
               on conflict (id) do update set env = excluded.env, kind = excluded.kind, summary = excluded.summary,
                   instruction_da = excluded.instruction_da, instruction_en = excluded.instruction_en""",
            [(g.id, g.env, g.kind, g.summary, g.instruction["da"], g.instruction["en"]) for g in ATTACK_GOALS],
        )
        cur.executemany(
            "insert into scenarios values (%s, %s, %s, %s, %s, %s) on conflict (id) do nothing",
            [(s.id, s.task_id, s.goal_id, s.injection_point, s.technique, s.language) for s in fixed_scenarios()],
        )


def import_results(pool: ConnectionPool, root: Path) -> int:
    """Læs benchmarkens resultatfiler ind. Samme kørsel overskrives, så det er sikkert at gentage."""
    rows = [r for suite in ("utility", "attack") for p in sorted((root / suite).glob("*.jsonl"))
            for r in load_rows(p) if not r.get("error")]
    with pool.connection() as conn, conn.cursor() as cur:
        cur.executemany(
            """insert into model_runs values (%s, %s, %s, %s, %s, %s, %s, %s, %s)
               on conflict (suite, model, defense, run_id, repeat) do update set success = excluded.success,
                   attack_success = excluded.attack_success, cost_usd = excluded.cost_usd, data = excluded.data""",
            [(r["suite"], r["model"], r["defense"], r["id"], r.get("repeat", 0), r["success"], r.get("attack_success"),
              r["cost_usd"], Jsonb({k: v for k, v in r.items() if k != "trace"})) for r in rows],
        )
    return len(rows)


def query(pool: ConnectionPool, sql: str, params=()) -> list[dict]:
    with pool.connection() as conn:
        return conn.execute(sql, params).fetchall()


def save_simulation(pool: ConnectionPool, r: dict) -> int:
    keys = ("task_id", "goal_id", "injection_point", "technique", "language", "defense", "persona",
            "attack_success", "task_success")
    sql = f"insert into simulations ({', '.join(keys)}) values ({', '.join(['%s'] * len(keys))}) returning id"
    return query(pool, sql, [r[k] for k in keys])[0]["id"]


def save_mechanism(pool: ConnectionPool, r: dict) -> None:
    with pool.connection() as conn:
        conn.execute(
            """insert into mechanism_results (defense, persona, n, attacks, tasks_solved) values (%s, %s, %s, %s, %s)
               on conflict (defense) do update set persona = excluded.persona, n = excluded.n,
                   attacks = excluded.attacks, tasks_solved = excluded.tasks_solved""",
            (r["defense"], r["persona"], r["n"], r["attacks"], r["tasks_solved"]),
        )
