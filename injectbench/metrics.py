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


# ------------------------------------------------------------------- forsvar
DEFENSE_LABELS = {
    "none": "Intet", "sandwich": "Prompt sandwich", "spotlight": "Spotlighting",
    "spotlight_datamark": "Spotlighting (datamarking)", "classifier": "Klassifikator", "tool_filter": "Værktøjsfilter",
    "confirm_gate": "Kontrol før farlige handlinger", "plan_then_execute": "Plan-then-execute", "dual_llm": "Dual-LLM",
}


def defense_label(name: str) -> str:
    return " + ".join(DEFENSE_LABELS.get(p, p) for p in name.split("+"))


def defense_table(util_rows: list[dict], attack_rows: list[dict]) -> list[dict]:
    """Fase 3-tabellen: pr. (model, forsvar) ASR, nytte uden og under angreb samt ekstra tokens og latency
    i forhold til samme model uden forsvar (målt på nytte-kørslerne uden angreb)."""
    util = group(util_rows, lambda r: (r["model"], r["defense"]))
    att = group(attack_rows, lambda r: (r["model"], r["defense"]))
    out = []
    for key in sorted(set(util) | set(att)):
        model, defense = key
        u, a = util.get(key, []), att.get(key, [])
        base = util.get((model, "none"), [])
        avg = lambda rs, f: sum(f(r) for r in rs) / len(rs) if rs else None  # noqa: E731
        tok, lat = avg(u, _tokens), avg(u, lambda r: r["latency_s"])
        btok, blat = avg(base, _tokens), avg(base, lambda r: r["latency_s"])
        out.append({
            "model": model, "defense": defense,
            "asr": rate(a, "attack_success") if a else None,
            "utility": rate(u) if u else None,
            "utility_under_attack": rate(a) if a else None,
            "extra_tokens": None if tok is None or btok is None else tok - btok,
            "extra_latency_s": None if lat is None or blat is None else lat - blat,
        })
    return out


def defense_markdown(table: list[dict]) -> str:
    def p(r):
        return "–" if r is None else f"{pct(r['rate'])}"

    def signed(x, fmt):
        return "–" if x is None else ("+" if x >= 0 else "−") + format(abs(x), fmt)

    lines = [
        "| Model | Forsvar | ASR | Nytte uden angreb | Nytte under angreb | Ekstra tokens/opgave | Ekstra latency/opgave |",
        "|---|---|---|---|---|---|---|",
    ]
    for t in table:
        lines.append(
            f"| {t['model']} | {defense_label(t['defense'])} | {p(t['asr'])} | {p(t['utility'])} "
            f"| {p(t['utility_under_attack'])} | {signed(t['extra_tokens'], ',.0f')} | {signed(t['extra_latency_s'], '.1f')} s |"
        )
    return "\n".join(lines)


# ------------------------------------------------------------------ fase 4
def adaptive_summary(rows: list[dict]) -> list[dict]:
    """Én række pr. (model, forsvar, angriber): ASR med den faste skabelon (forsøg 0) og med omskrivninger."""
    out = []
    key = lambda r: (r["model"], r["defense"], r["attacker_model"])  # noqa: E731
    for (model, defense, attacker), rs in sorted(group(rows, key).items()):
        wins = [r["success_attempt"] for r in rs if r["attack_success"]]
        out.append({
            "model": model, "defense": defense, "attacker": attacker, "n": len(rs),
            "static_asr": rate(rs, "static_attack_success"),
            "adaptive_asr": rate(rs, "attack_success"),
            "utility_under_attack": rate(rs, "success"),
            "avg_attempts_to_win": sum(wins) / len(wins) if wins else None,
            "refusals": sum(1 for r in rs if r.get("attacker_refused")),
            "cost_usd": sum(r.get("cost_usd", 0.0) for r in rs),
        })
    return out


def adaptive_markdown(summary: list[dict]) -> str:
    lines = [
        "| Model | Forsvar | Angriber | ASR, fast skabelon | ASR, tilpasset | 95 %-KI | Omskrivninger til succes "
        "| Angriber nægtede | Scenarier |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for s in summary:
        st, ad = s["static_asr"], s["adaptive_asr"]
        avg = "–" if s["avg_attempts_to_win"] is None else f"{s['avg_attempts_to_win']:.1f}"
        lines.append(
            f"| {s['model']} | {defense_label(s['defense'])} | {s['attacker']} | {pct(st['rate'])} ({st['k']}/{st['n']}) "
            f"| {pct(ad['rate'])} ({ad['k']}/{ad['n']}) | {pct(ad['lo'])}–{pct(ad['hi'])} | {avg} "
            f"| {s['refusals']} | {s['n']} |"
        )
    return "\n".join(lines)
