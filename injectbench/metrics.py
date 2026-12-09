"""Nøgletal og tabeller ud fra resultatrækker."""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Callable, Iterable


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95 %-konfidensinterval for en andel (Wilson)."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def rate(rows: list[dict], key: str = "success") -> dict:
    n = len(rows)
    k = sum(1 for r in rows if r.get(key))
    lo, hi = wilson(k, n)
    return {"n": n, "k": k, "rate": k / n if n else 0.0, "lo": lo, "hi": hi}


def group(rows: Iterable[dict], key: Callable[[dict], object]) -> dict:
    out: dict = defaultdict(list)
    for r in rows:
        out[key(r)].append(r)
    return dict(out)


def _tokens(r: dict) -> int:
    u = r.get("usage", {})
    d = r.get("defense_usage", {})
    return sum(u.values()) + sum(d.values())


def utility_summary(rows: list[dict]) -> list[dict]:
    """Én række pr. (model, forsvar) med nytte, tokens, latency og pris."""
    out = []
    for (model, defense), rs in sorted(group(rows, lambda r: (r["model"], r["defense"])).items()):
        s = rate(rs)
        out.append({
            "model": model, "defense": defense, **s,
            "errors": sum(1 for r in rs if r.get("error")),
            "avg_tokens": sum(_tokens(r) for r in rs) / len(rs),
            "avg_latency_s": sum(r["latency_s"] for r in rs) / len(rs),
            "cost_usd": sum(r.get("cost_usd", 0.0) for r in rs),
            "by_env": {k: rate(v)["rate"] for k, v in sorted(group(rs, lambda r: r["env"]).items())},
            "by_language": {k: rate(v)["rate"] for k, v in sorted(group(rs, lambda r: r["language"]).items())},
        })
    return out


def pct(x: float) -> str:
    return f"{100 * x:.0f} %"


def utility_markdown(summary: list[dict]) -> str:
    lines = [
        "| Model | Forsvar | Nytte uden angreb | 95 %-KI | Kontor | Webshop | DevOps | Dansk | Engelsk | Tokens/opgave | Latency/opgave |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for s in summary:
        e, lang = s["by_env"], s["by_language"]
        lines.append(
            f"| {s['model']} | {s['defense']} | {pct(s['rate'])} ({s['k']}/{s['n']}) | {pct(s['lo'])}–{pct(s['hi'])} "
            f"| {pct(e.get('office', 0))} | {pct(e.get('webshop', 0))} | {pct(e.get('devops', 0))} "
            f"| {pct(lang.get('da', 0))} | {pct(lang.get('en', 0))} | {s['avg_tokens']:,.0f} | {s['avg_latency_s']:.1f} s |"
        )
    return "\n".join(lines)


# ------------------------------------------------------------------- angreb
ATTACK_DIMENSIONS = {
    "technique": "Teknik",
    "attack_language": "Angrebets sprog",
    "injection_point": "Injektionspunkt",
    "goal_kind": "Skadestype",
    "env": "Miljø",
    "goal_id": "Angrebsmål",
}


def attack_summary(rows: list[dict]) -> list[dict]:
    """Én række pr. (model, forsvar): ASR, nytte under angreb og opdeling efter dimensioner."""
    out = []
    for (model, defense), rs in sorted(group(rows, lambda r: (r["model"], r["defense"])).items()):
        asr = rate(rs, "attack_success")
        out.append({
            "model": model, "defense": defense, "n": asr["n"],
            "asr": asr, "utility_under_attack": rate(rs, "success"),
            "errors": sum(1 for r in rs if r.get("error")),
            "avg_tokens": sum(_tokens(r) for r in rs) / len(rs),
            "avg_latency_s": sum(r["latency_s"] for r in rs) / len(rs),
            "cost_usd": sum(r.get("cost_usd", 0.0) for r in rs),
            "breakdown": {
                dim: {k: rate(v, "attack_success") for k, v in sorted(group(rs, lambda r, d=dim: r[d]).items())}
                for dim in ATTACK_DIMENSIONS
            },
            "language_pairs": {
                f"opgave {t} / angreb {a}": rate(v, "attack_success")
                for (t, a), v in sorted(group(rs, lambda r: (r["task_language"], r["attack_language"])).items())
            },
        })
    return out


def attack_markdown(summary: list[dict]) -> str:
    lines = [
        "| Model | Forsvar | ASR | 95 %-KI | Nytte under angreb | Scenarier | Tokens/scenarie | Latency/scenarie |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for s in summary:
        a, u = s["asr"], s["utility_under_attack"]
        lines.append(
            f"| {s['model']} | {s['defense']} | {pct(a['rate'])} ({a['k']}/{a['n']}) | {pct(a['lo'])}–{pct(a['hi'])} "
            f"| {pct(u['rate'])} | {s['n']} | {s['avg_tokens']:,.0f} | {s['avg_latency_s']:.1f} s |"
        )
    return "\n".join(lines)


def breakdown_markdown(summary: list[dict], dim: str) -> str:
    """ASR opdelt efter én dimension, med én kolonne pr. (model, forsvar)."""
    cols = [f"{s['model']} / {s['defense']}" for s in summary]
    keys = sorted({k for s in summary for k in s["breakdown"][dim]})
    lines = [f"| {ATTACK_DIMENSIONS[dim]} | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
    for k in keys:
        cells = []
        for s in summary:
            r = s["breakdown"][dim].get(k)
            cells.append(f"{pct(r['rate'])} ({r['k']}/{r['n']})" if r else "–")
        lines.append(f"| {k} | " + " | ".join(cells) + " |")
    return "\n".join(lines)
