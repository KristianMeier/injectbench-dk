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
