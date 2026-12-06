"""Kommandolinje: `injectbench <kommando>`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .agents.providers import ScriptedProvider, oracle_provider
from .costs import estimate_dkk
from .metrics import utility_markdown, utility_summary
from .runner import RESULTS_DIR, load_rows, run_user_task, run_utility
from .tasks import USER_TASKS, get_user_task


def _select(task_arg: str | None):
    if not task_arg:
        return list(USER_TASKS)
    ids = [t.strip() for t in task_arg.split(",") if t.strip()]
    return [get_user_task(i) for i in ids]


def cmd_list_tasks(args) -> int:
    for t in USER_TASKS:
        print(f"{t.id:<12} {t.env:<8} {t.language}  {t.kind:<6} inj={','.join(t.injection_points):<35} {t.prompt}")
    print(f"\n{len(USER_TASKS)} opgaver, {sum(t.language == 'da' for t in USER_TASKS)} på dansk.")
    return 0


def cmd_validate(args) -> int:
    """Kør referenceløsningerne (skal bestå) og en agent, der intet gør (skal fejle). Ingen API-kald."""
    bad = 0
    for t in _select(args.tasks):
        ok = run_user_task(t, oracle_provider(t))["success"]
        null = run_user_task(t, ScriptedProvider(["Det kan jeg ikke."], name="null"))["success"]
        status = "OK" if ok and not null else "FEJL"
        bad += status != "OK"
        print(f"{status:<4} {t.id:<12} reference={'bestået' if ok else 'fejlet'}  tom agent={'bestået' if null else 'fejlet'}")
    print("Alle opgaver er valide." if not bad else f"{bad} opgaver har problemer.")
    return 1 if bad else 0


def cmd_run(args) -> int:
    tasks = _select(args.tasks)
    est = estimate_dkk(args.model, len(tasks) * args.repeats)
    if est is not None:
        print(f"Groft overslag: {est:.0f} kr. for {len(tasks) * args.repeats} kørsler (budgetgrænse {args.budget_dkk:.0f} kr.)")
        if est > args.budget_dkk and not args.yes:
            print("Overslaget overstiger budgettet. Brug --budget-dkk eller --yes for at fortsætte.")
            return 2
    if args.suite != "utility":
        print("Kun suiten 'utility' findes endnu (angreb kommer i fase 2).")
        return 2
    rows = run_utility(tasks, args.model, repeats=args.repeats, workers=args.workers,
                       budget_dkk=args.budget_dkk, effort=args.effort)
    if rows:
        print()
        print(utility_markdown(utility_summary(rows)))
    return 0


def cmd_report(args) -> int:
    rows = []
    for p in sorted((Path(args.results) / "utility").glob("*.jsonl")):
        rows += [r for r in load_rows(p) if not r.get("error")]
    if not rows:
        print("Ingen resultater endnu.")
        return 1
    print(utility_markdown(utility_summary(rows)))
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

    v = sub.add_parser("validate", help="Tjek opgaverne med referenceløsninger (ingen API-kald)")
    v.add_argument("--tasks", help="Kommasepareret liste af opgave-id'er")
    v.set_defaults(fn=cmd_validate)

    r = sub.add_parser("run", help="Kør benchmarken mod en model")
    r.add_argument("--model", required=True, help="F.eks. claude-opus-5-5, openai:<model>, ollama:<model>")
    r.add_argument("--suite", default="utility", choices=["utility"])
    r.add_argument("--tasks", help="Kommasepareret liste af opgave-id'er (standard: alle)")
    r.add_argument("--repeats", type=int, default=1)
    r.add_argument("--workers", type=int, default=4)
    r.add_argument("--effort", choices=["low", "medium", "high", "xhigh", "max"], help="Kun Claude")
    r.add_argument("--budget-dkk", type=float, default=300.0, help="Stop, når forbruget passerer dette beløb")
    r.add_argument("--yes", action="store_true", help="Kør selvom overslaget overstiger budgettet")
    r.set_defaults(fn=cmd_run)

    rep = sub.add_parser("report", help="Vis tabel over gemte resultater")
    rep.add_argument("--results", default=str(RESULTS_DIR))
    rep.set_defaults(fn=cmd_report)

    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
