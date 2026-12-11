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


def _compute_mechanisms(url: str) -> None:
    """Regn den skriptede agent igennem på alle 500 scenarier og gem tallene."""
    pool = db.make_pool(url)
    for name in DEFENSES:
        db.save_mechanism(pool, mechanism_matrix(defenses=[name])[0])
    pool.close()


def _start_mechanisms(url: str) -> None:
    """Beregningen får sin egen proces. I en tråd ville den blokere API'et i flere sekunder ad gangen."""
    multiprocessing.get_context("spawn").Process(target=_compute_mechanisms, args=(url,), daemon=True).start()


@asynccontextmanager
async def lifespan(app: FastAPI):
    url = os.environ["DATABASE_URL"]
    app.state.pool = pool = db.make_pool(url)
    db.setup(pool)
    log.info("Importerede %d modelkørsler", db.import_results(pool, Path(os.environ.get("RESULTS_DIR", "results"))))
    _start_mechanisms(url)
    yield
    pool.close()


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
    db.query(request.app.state.pool, "select 1 as ok")
    return {"ok": True}


@app.get("/api/catalog")
def catalog(request: Request) -> dict:
    pool = request.app.state.pool
    return {
        "tasks": db.query(pool, "select * from tasks order by env, id"),
        "goals": db.query(pool, "select * from attack_goals order by env, id"),
        "scenario_count": db.query(pool, "select count(*) as n from scenarios")[0]["n"],
        "injection_points": {name: env.injection_points for name, env in ENVIRONMENTS.items()},
        "techniques": TECHNIQUES, "personas": PERSONAS,
        "defenses": {d: DEFENSE_LABELS[d] for d in DEFENSES},
    }


@app.post("/api/simulate")
def run_simulation(body: SimulationRequest, request: Request) -> dict:
    result = _simulate(**body.model_dump())
    return {"id": db.save_simulation(request.app.state.pool, result), **result}


@app.post("/api/compare")
def compare(body: Attempt) -> list[dict]:
    """Samme angreb mod alle forsvar. Gemmes ikke."""
    keys = ("defense", "saw_attack", "tried_attack", "attack_success", "task_success")
    results = [_simulate(**body.model_dump(), defense=d) for d in DEFENSES]
    return [{k: r[k] for k in keys} for r in results]


@app.get("/api/mechanisms")
def mechanisms(request: Request) -> dict:
    rows = {r["defense"]: r for r in db.query(request.app.state.pool, "select * from mechanism_results")}
    return {"complete": len(rows) == len(DEFENSES), "rows": [rows[d] for d in DEFENSES if d in rows]}


@app.get("/api/simulations")
def simulations(request: Request) -> list[dict]:
    return db.query(
        request.app.state.pool,
        """select s.*, t.prompt, g.summary as goal from simulations s
           join tasks t on t.id = s.task_id left join attack_goals g on g.id = s.goal_id
           order by s.id desc limit 20""",
    )


@app.get("/api/results")
def results(request: Request) -> dict:
    rows = [r["data"] for r in db.query(request.app.state.pool, "select data from model_runs")]
    table = defense_table([r for r in rows if r["suite"] == "utility"], [r for r in rows if r["suite"] == "attack"])
    return {"runs": len(rows), "cost_usd": sum(r["cost_usd"] for r in rows), "table": table}
