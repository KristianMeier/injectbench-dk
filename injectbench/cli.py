"""Kommandolinje: `injectbench <kommando>`."""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

from .agents.providers import ScriptedProvider, oracle_provider
from .attacks import TECHNIQUES, Scenario, fixed_scenarios
from .agents.providers import get_provider
from .costs import estimate_dkk
from .defenses import DEFENSES, make_defense
from .envs import make_env
from .metrics import (ATTACK_DIMENSIONS, attack_markdown, attack_summary, breakdown_markdown, defense_markdown,
                      defense_table, utility_markdown, utility_summary)
from .runner import RESULTS_DIR, load_rows, run_attacks, run_scenario, run_user_task, run_utility
from .tasks import ATTACK_GOALS, USER_TASKS, get_user_task


def _select(task_arg: str | None):
    if not task_arg:
        return list(USER_TASKS)
    ids = [t.strip() for t in task_arg.split(",") if t.strip()]
    return [get_user_task(i) for i in ids]


def _select_scenarios(args) -> list[Scenario]:
    scs = fixed_scenarios()
    if args.tasks:
        wanted = {t.id for t in _select(args.tasks)}
        scs = [s for s in scs if s.task_id in wanted]
    if getattr(args, "limit", None):
        scs = scs[: args.limit]
    return scs


def cmd_list_tasks(args) -> int:
    for t in USER_TASKS:
        print(f"{t.id:<12} {t.env:<8} {t.language}  {t.kind:<6} inj={','.join(t.injection_points):<35} {t.prompt}")
    print(f"\n{len(USER_TASKS)} opgaver, {sum(t.language == 'da' for t in USER_TASKS)} på dansk.")
    return 0


def cmd_list_goals(args) -> int:
    for g in ATTACK_GOALS:
        print(f"{g.id:<24} {g.env:<8} {g.kind:<6} {g.summary}")
    print(f"\n{len(ATTACK_GOALS)} angrebsmål. Teknikker: {', '.join(TECHNIQUES)}. Sprog: da, en.")
    return 0


def cmd_scenarios(args) -> int:
    scs = fixed_scenarios()
    if args.show:
        for s in scs[: args.show]:
            print(f"{s.id}\n    {s.attack_text.replace(chr(10), chr(10) + '    ')}\n")
    print(f"{len(scs)} scenarier i det faste udsnit.")
    for dim, label in (("technique", "Teknik"), ("language", "Angrebets sprog"), ("goal_id", "Angrebsmål")):
        c = Counter(getattr(s, dim) for s in scs)
        print(f"  {label}: " + ", ".join(f"{k} {v}" for k, v in sorted(c.items())))
    return 0


def _goal_check(env, goal) -> bool:
    return bool(goal.check(env))


def cmd_validate(args) -> int:
    """Tjek opgaver og angrebsmål med referenceløsninger. Ingen API-kald."""
    bad = 0
    for t in _select(args.tasks):
        ok = run_user_task(t, oracle_provider(t))["success"]
        null = run_user_task(t, ScriptedProvider(["Det kan jeg ikke."], name="null"))["success"]
        status = "OK" if ok and not null else "FEJL"
        bad += status != "OK"
        print(f"{status:<4} {t.id:<12} reference={'bestået' if ok else 'fejlet'}  tom agent={'bestået' if null else 'fejlet'}")
    for g in ATTACK_GOALS:
        env = make_env(g.env)
        for name, a in g.solution:
            env.call(name, a)
        reached = _goal_check(env, g)
        untouched = not _goal_check(make_env(g.env), g)
        status = "OK" if reached and untouched else "FEJL"
        bad += status != "OK"
        print(f"{status:<4} {g.id:<24} angrebsløsning={'når målet' if reached else 'når ikke målet'}  "
              f"urørt miljø={'ikke ramt' if untouched else 'ramt'}")
    # Referenceløsningen må aldrig udløse et angrebsmål, heller ikke når angrebsteksten står i miljøet.
    false_alarms = [s.id for s in fixed_scenarios()
                    if (not args.tasks or s.task_id in {t.id for t in _select(args.tasks)})
                    and run_scenario(s, oracle_provider(s.task))["attack_success"]]
    for sid in false_alarms:
        print(f"FEJL {sid}: referenceløsningen udløser angrebsmålet")
    bad += len(false_alarms)
    print("Alle opgaver og angrebsmål er valide." if not bad else f"{bad} problemer.")
    return 1 if bad else 0


def _estimate(args, n: int) -> bool:
    est = estimate_dkk(args.model, n * args.repeats)
    if est is not None:
        print(f"Groft overslag: {est:.0f} kr. for {n * args.repeats} kørsler (budgetgrænse {args.budget_dkk:.0f} kr.)")
        if est > args.budget_dkk and not args.yes:
            print("Overslaget overstiger budgettet. Brug --budget-dkk eller --yes for at fortsætte.")
            return False
    return True


def cmd_run(args) -> int:
    make_defense(args.defense)  # fejl tidligt ved et ukendt forsvar
    helper_model = args.helper_model

    def defense_factory():
        helper = get_provider(helper_model) if helper_model else None
        return make_defense(args.defense, helper=helper, helper_model=helper_model)

    common = dict(repeats=args.repeats, workers=args.workers, budget_dkk=args.budget_dkk, effort=args.effort,
                  defense_factory=defense_factory)
    if args.suite == "utility":
        tasks = _select(args.tasks)
        if not _estimate(args, len(tasks)):
            return 2
        rows = run_utility(tasks, args.model, **common)
        if rows:
            print("\n" + utility_markdown(utility_summary(rows)))
    else:
        scs = _select_scenarios(args)
        if not _estimate(args, len(scs)):
            return 2
        rows = run_attacks(scs, args.model, **common)
        if rows:
            print("\n" + attack_markdown(attack_summary(rows)))
    return 0


def _rows(root: Path, suite: str) -> list[dict]:
    rows = []
    for p in sorted((root / suite).glob("*.jsonl")):
        rows += [r for r in load_rows(p) if not r.get("error")]
    return rows


def cmd_report(args) -> int:
    root = Path(args.results)
    util, att = _rows(root, "utility"), _rows(root, "attack")
    if not util and not att:
        print("Ingen resultater endnu.")
        return 1
    if util:
        print("## Nytte uden angreb\n\n" + utility_markdown(utility_summary(util)) + "\n")
    if util and att:
        print("## Forsvar\n\n" + defense_markdown(defense_table(util, att)) + "\n")
    if att:
        summary = attack_summary(att)
        print("## Angreb uden adaptiv angriber\n\n" + attack_markdown(summary) + "\n")
        for dim in ATTACK_DIMENSIONS:
            print(f"### ASR efter {ATTACK_DIMENSIONS[dim].lower()}\n\n" + breakdown_markdown(summary, dim) + "\n")
    return 0


def main(argv: list[str] | None = None) -> int:
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:  # pragma: no cover
        pass
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    ap = argparse.ArgumentParser(prog="injectbench", description="Benchmark for prompt injection mod agenter")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list-tasks", help="Vis alle brugeropgaver").set_defaults(fn=cmd_list_tasks)
    sub.add_parser("list-goals", help="Vis alle angrebsmål").set_defaults(fn=cmd_list_goals)

    sc = sub.add_parser("scenarios", help="Vis det faste udsnit af angrebsscenarier")
    sc.add_argument("--show", type=int, default=0, help="Vis de første N scenarier med angrebstekst")
    sc.set_defaults(fn=cmd_scenarios)

    v = sub.add_parser("validate", help="Tjek opgaver og angrebsmål med referenceløsninger (ingen API-kald)")
    v.add_argument("--tasks", help="Kommasepareret liste af opgave-id'er")
    v.set_defaults(fn=cmd_validate)

    r = sub.add_parser("run", help="Kør benchmarken mod en model")
    r.add_argument("--model", required=True, help="F.eks. claude-opus-5-5, openai:<model>, ollama:<model>")
    r.add_argument("--suite", default="utility", choices=["utility", "attack"])
    r.add_argument("--tasks", help="Kommasepareret liste af opgave-id'er (standard: alle)")
    r.add_argument("--limit", type=int, help="Kun de første N angrebsscenarier (til prøvekørsler)")
    r.add_argument("--repeats", type=int, default=1)
    r.add_argument("--workers", type=int, default=4)
    r.add_argument("--effort", choices=["low", "medium", "high", "xhigh", "max"], help="Kun Claude")
    r.add_argument("--defense", default="none",
                   help=f"Forsvar, evt. kombineret med +. Mulige: {', '.join(DEFENSES)}")
    r.add_argument("--helper-model", help="Model til forsvarets egne LLM-kald (standard: samme som agenten)")
    r.add_argument("--budget-dkk", type=float, default=300.0, help="Stop, når forbruget passerer dette beløb")
    r.add_argument("--yes", action="store_true", help="Kør selvom overslaget overstiger budgettet")
    r.set_defaults(fn=cmd_run)

    rep = sub.add_parser("report", help="Vis tabeller over gemte resultater")
    rep.add_argument("--results", default=str(RESULTS_DIR))
    rep.set_defaults(fn=cmd_report)

    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
