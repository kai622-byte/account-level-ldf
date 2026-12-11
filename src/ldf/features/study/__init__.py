import argparse
import json
from pathlib import Path

from ldf.features.study.examples import MONEY_UNIT, example_observation, write_examples
from ldf.features.study.pilot import pilot_precision, planned_books, run_pilot
from ldf.features.study.report import read_accounts
from ldf.features.study.runner import (
    MASTER_SEED,
    MODES,
    POST_PROTOCOL_RUNS,
    RUN_ORDER,
    WITH_EXPOSURE,
    WITHOUT_EXPOSURE,
    book_seed,
    load,
    observe,
    run,
)
from ldf.features.study.scoring import (
    Statistic,
    cell_scores,
    mean_signed_error,
    primary_difference,
    slope,
    strata_table,
    with_errors,
)
from ldf.features.study.selection import SelectionOutcome, select

__all__ = [
    "MASTER_SEED",
    "MONEY_UNIT",
    "example_observation",
    "write_examples",
    "MODES",
    "POST_PROTOCOL_RUNS",
    "RUN_ORDER",
    "WITH_EXPOSURE",
    "WITHOUT_EXPOSURE",
    "SelectionOutcome",
    "Statistic",
    "book_seed",
    "cell_scores",
    "load",
    "main",
    "mean_signed_error",
    "observe",
    "pilot_precision",
    "planned_books",
    "primary_difference",
    "read_accounts",
    "run",
    "run_pilot",
    "select",
    "slope",
    "strata_table",
    "with_errors",
]


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(prog="ldf-study")
    commands = parser.add_subparsers(dest="command", required=True)
    pilot = commands.add_parser("pilot")
    pilot.add_argument("--books", type=int, default=100)
    pilot.add_argument("--out", type=Path, required=True)
    pilot.add_argument("--workers", type=int)
    runs = commands.add_parser("run")
    runs.add_argument("--runs", default="all")
    runs.add_argument("--books", type=int, required=True)
    runs.add_argument("--out", type=Path, required=True)
    runs.add_argument("--workers", type=int)
    runs.add_argument("--seed", type=int, default=MASTER_SEED)
    examples = commands.add_parser("examples")
    examples.add_argument("--out", type=Path, required=True)
    report = commands.add_parser("report")
    report.add_argument("--results", type=Path, required=True)
    report.add_argument("--pilot", type=Path, required=True)
    report.add_argument("--out", type=Path, required=True)
    report.add_argument("--figures", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "pilot":
        print(json.dumps(run_pilot(args.out, args.books, workers=args.workers), indent=2))
    elif args.command == "examples":
        print("example account", write_examples(args.out))
    elif args.command == "run":
        names = RUN_ORDER if args.runs == "all" else tuple(args.runs.split(","))
        for name in names:
            manifest = run(name, args.books, args.out, master_seed=args.seed, workers=args.workers)
            print(name, f"{manifest['scoring_seconds']:.0f} s", flush=True)
    else:
        from ldf.features.study.report import write_findings

        write_findings(args.results, args.pilot, args.out, args.figures)
