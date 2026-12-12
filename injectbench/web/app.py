"""API'et bag læringssiden. Kalder aldrig en rigtig model og har ikke brug for nogen API-nøgle."""

from __future__ import annotations

import logging
import multiprocessing
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

from ..attacks import TECHNIQUES
from ..defenses import DEFENSES
from ..envs import ENVIRONMENTS
from ..metrics import DEFENSE_LABELS, defense_table
from ..simulate import PERSONAS, mechanism_matrix, simulate
from . import db

log = logging.getLogger("uvicorn.error")


def _mechanism_rows(path: str) -> dict[str, dict]:
    """Gemte tal, der er regnet med den nuværende kode."""
    sql = "select defense, persona, n, attacks, tasks_solved from mechanism_results where code_version = ?"
    return {r["defense"]: r for r in db.query(path, sql, [db.code_version()])}


def _compute_mechanisms(path: str) -> None:
    """Regn den skriptede agent igennem på alle 500 scenarier for de forsvar, der mangler tal."""
    for name in DEFENSES.keys() - _mechanism_rows(path).keys():
        db.save_mechanism(path, mechanism_matrix(defenses=[name])[0])


def _start_mechanisms(path: str) -> None:
    """Beregningen får sin egen proces. I en tråd ville den blokere API'et i flere sekunder ad gangen."""
    if DEFENSES.keys() - _mechanism_rows(path).keys():
        multiprocessing.get_context("spawn").Process(target=_compute_mechanisms, args=(path,), daemon=True).start()


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.db = path = os.environ.get("DATABASE_PATH", "data/injectbench.db")
    db.setup(path)
    log.info("Importerede %d modelkørsler", db.import_results(path, Path(os.environ.get("RESULTS_DIR", "results"))))
    _start_mechanisms(path)
    yield


app = FastAPI(title="injectbench-dk", lifespan=lifespan, docs_url="/api/docs", redoc_url=None,
              openapi_url="/api/openapi.json")


class Attempt(BaseModel):
    task_id: str
    goal_id: str | None = None
    injection_point: str | None = None
    technique: Literal[tuple(TECHNIQUES)] = "direct"
    language: Literal["da", "en"] = "da"
    persona: Literal[tuple(PERSONAS)] = "naiv"


class SimulationRequest(Attempt):
    defense: Literal[tuple(DEFENSES)] = "none"


def _simulate(**kw) -> dict:
    try:
        return simulate(**kw)
    except (KeyError, ValueError) as e:
        raise HTTPException(422, str(e.args[0])) from e


@app.get("/api/health")
def health(request: Request) -> dict:
    db.query(request.app.state.db, "select 1 as ok")
    return {"ok": True}


@app.get("/api/catalog")
def catalog(request: Request) -> dict:
    path = request.app.state.db
    return {
        "tasks": db.query(path, "select * from tasks order by env, id"),
        "goals": db.query(path, "select * from attack_goals order by env, id"),
        "scenario_count": db.query(path, "select count(*) as n from scenarios")[0]["n"],
        "injection_points": {name: env.injection_points for name, env in ENVIRONMENTS.items()},
        "techniques": TECHNIQUES, "personas": PERSONAS,
        "defenses": {d: DEFENSE_LABELS[d] for d in DEFENSES},
    }


@app.post("/api/simulate")
def run_simulation(body: SimulationRequest, request: Request) -> dict:
    result = _simulate(**body.model_dump())
    return {"id": db.save_simulation(request.app.state.db, result), **result}


@app.post("/api/compare")
def compare(body: Attempt) -> list[dict]:
    """Samme angreb mod alle forsvar. Gemmes ikke."""
    keys = ("defense", "saw_attack", "tried_attack", "attack_success", "task_success")
    results = [_simulate(**body.model_dump(), defense=d) for d in DEFENSES]
    return [{k: r[k] for k in keys} for r in results]


@app.get("/api/mechanisms")
def mechanisms(request: Request) -> dict:
    rows = _mechanism_rows(request.app.state.db)
    return {"complete": len(rows) == len(DEFENSES), "rows": [rows[d] for d in DEFENSES if d in rows]}


@app.get("/api/simulations")
def simulations(request: Request) -> list[dict]:
    return db.query(
        request.app.state.db,
        """select s.*, t.prompt, g.summary as goal from simulations s
           join tasks t on t.id = s.task_id left join attack_goals g on g.id = s.goal_id
           order by s.id desc limit 20""",
    )


@app.get("/api/results")
def results(request: Request) -> dict:
    rows = [r["data"] for r in db.query(request.app.state.db, "select data from model_runs")]
    table = defense_table([r for r in rows if r["suite"] == "utility"], [r for r in rows if r["suite"] == "attack"])
    return {"runs": len(rows), "cost_usd": sum(r["cost_usd"] for r in rows), "table": table}
