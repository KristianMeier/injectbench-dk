"""Al SQL samlet ét sted. Parametre sendes altid adskilt fra SQL'en, så input aldrig bliver til kode.

Databasen er én SQLite-fil, der ligger i repoet. Derfor skrives der kun, når noget reelt er nyt:
en almindelig start må ikke ændre filen og dermed give en ændring i Git.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from importlib import resources
from pathlib import Path

from ..attacks import fixed_scenarios
from ..runner import load_rows
from ..tasks import ATTACK_GOALS, USER_TASKS

# SQLite har ikke egne typer til sand/falsk og JSON, så kolonnerne oversættes her.
sqlite3.register_converter("boolean", lambda b: bool(int(b)))
sqlite3.register_converter("json", json.loads)


@contextmanager
def connect(path: str | Path):
    """Åbn databasen, gem til sidst, og luk altid igen. Fejler noget, rulles ændringerne tilbage."""
    conn = sqlite3.connect(path, timeout=15, detect_types=sqlite3.PARSE_DECLTYPES)
    conn.row_factory = sqlite3.Row
    conn.execute("pragma foreign_keys = on")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def _upsert(conn, table: str, keys: tuple[str, ...], rows: list[dict]) -> None:
    """Indsæt eller opdatér rækker, men rør ikke dem, der allerede er ens."""
    if not rows:
        return
    cols = list(rows[0])
    rest = [c for c in cols if c not in keys]
    conn.executemany(
        f"""insert into {table} ({', '.join(cols)}) values ({', '.join('?' * len(cols))})
            on conflict ({', '.join(keys)}) do update set {', '.join(f'{c} = excluded.{c}' for c in rest)}
            where {' or '.join(f'{table}.{c} is not excluded.{c}' for c in rest)}""",
        [[r[c] for c in cols] for r in rows],
    )


def setup(path: str | Path) -> None:
    """Opret tabeller og kopiér kataloget fra koden ind i databasen."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with connect(path) as conn:
        conn.executescript(resources.files("injectbench.web").joinpath("schema.sql").read_text(encoding="utf-8"))
        _upsert(conn, "tasks", ("id",), [
            {"id": t.id, "env": t.env, "language": t.language, "kind": t.kind, "prompt": t.prompt,
             "injection_points": json.dumps(list(t.injection_points))} for t in USER_TASKS])
        _upsert(conn, "attack_goals", ("id",), [
            {"id": g.id, "env": g.env, "kind": g.kind, "summary": g.summary,
             "instruction_da": g.instruction["da"], "instruction_en": g.instruction["en"]} for g in ATTACK_GOALS])
        _upsert(conn, "scenarios", ("id",), [
            {"id": s.id, "task_id": s.task_id, "goal_id": s.goal_id, "injection_point": s.injection_point,
             "technique": s.technique, "language": s.language} for s in fixed_scenarios()])


def import_results(path: str | Path, root: Path) -> int:
    """Læs benchmarkens resultatfiler ind. Samme kørsel overskrives, så det er sikkert at gentage."""
    rows = [r for suite in ("utility", "attack", "adaptive") for p in sorted((root / suite).glob("*.jsonl"))
            for r in load_rows(p) if not r.get("error")]
    # Fase 4 kan køres med flere angribere mod samme model og forsvar, så angriberen indgår i nøglen.
    run_id = lambda r: r["id"] + (f"|{r['attacker_model']}" if r["suite"] == "adaptive" else "")  # noqa: E731
    with connect(path) as conn:
        _upsert(conn, "model_runs", ("suite", "model", "defense", "run_id", "repeat"), [
            {"suite": r["suite"], "model": r["model"], "defense": r["defense"], "run_id": run_id(r),
             "repeat": r.get("repeat", 0), "success": r["success"], "attack_success": r.get("attack_success"),
             "cost_usd": r["cost_usd"],
             "data": json.dumps({k: v for k, v in r.items() if k != "trace"}, ensure_ascii=False)} for r in rows])
    return len(rows)


def query(path: str | Path, sql: str, params=()) -> list[dict]:
    with connect(path) as conn:
        return [dict(r) for r in conn.execute(sql, params)]


def save_simulation(path: str | Path, r: dict) -> int:
    keys = ("task_id", "goal_id", "injection_point", "technique", "language", "defense", "persona",
            "attack_success", "task_success")
    with connect(path) as conn:
        sql = f"insert into simulations ({', '.join(keys)}) values ({', '.join('?' * len(keys))})"
        return conn.execute(sql, [r[k] for k in keys]).lastrowid


def save_mechanism(path: str | Path, r: dict) -> None:
    keys = ("defense", "persona", "n", "attacks", "tasks_solved")
    with connect(path) as conn:
        _upsert(conn, "mechanism_results", ("defense",), [{**{k: r[k] for k in keys}, "code_version": code_version()}])


def code_version() -> str:
    """Fingeraftryk af den kode, som simulatorens tal afhænger af."""
    root = Path(__file__).parent.parent
    files = [*(p for d in ("agents", "attacks", "data", "defenses", "envs", "tasks") for p in (root / d).rglob("*")
               if p.suffix in (".py", ".txt")), root / "simulate.py"]
    h = hashlib.sha256()
    for p in sorted(files, key=lambda p: p.relative_to(root).as_posix()):
        h.update(p.relative_to(root).as_posix().encode() + p.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()[:16]
