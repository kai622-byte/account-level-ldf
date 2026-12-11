import argparse
from pathlib import Path

from ldf.features.realbook.backtest import backtest, horizon_calibration, write_backtest
from ldf.features.realbook.books import BASIS, CARRIERS, NAMES, PRIMARY, Fitted, fit, load
from ldf.features.realbook.calibration import write_calibration
from ldf.features.realbook.fitted import (
    FITTED,
    Targets,
    fit_scenario,
    write_fit,
    write_fitted_report,
)
from ldf.features.realbook.tails import Tail, decay_tail, tail
from ldf.features.realbook.worked import write_worked

__all__ = [
    "BASIS",
    "CARRIERS",
    "FITTED",
    "NAMES",
    "PRIMARY",
    "Fitted",
    "Tail",
    "Targets",
    "backtest",
    "decay_tail",
    "fit",
    "fit_scenario",
    "horizon_calibration",
    "load",
    "main",
    "tail",
    "write_backtest",
    "write_calibration",
    "write_fit",
    "write_fitted_report",
    "write_worked",
]


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(prog="ldf-realbook")
    commands = parser.add_subparsers(dest="command", required=True)
    calibration = commands.add_parser("calibration")
    calibration.add_argument("--data", type=Path, required=True)
    calibration.add_argument("--results", type=Path, required=True)
    calibration.add_argument("--out", type=Path, required=True)
    for name in ("backtest", "worked-account"):
        command = commands.add_parser(name)
        command.add_argument("--data", type=Path, required=True)
        command.add_argument("--out", type=Path, required=True)
    fitting = commands.add_parser("fit-scenario")
    fitting.add_argument("--data", type=Path, required=True)
    fitting.add_argument("--out", type=Path, required=True)
    report = commands.add_parser("fitted-report")
    report.add_argument("--results", type=Path, required=True)
    report.add_argument("--study", type=Path, required=True)
    report.add_argument("--data", type=Path, required=True)
    report.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "fit-scenario":
        targets = Targets.from_book(fit(load(args.data)[PRIMARY]))
        scenario, diagnostics = fit_scenario(targets)
        write_fit(args.out, scenario, targets, diagnostics)
        print(f"wrote {args.out}; loss {diagnostics['loss']:.2f}")
    elif args.command == "fitted-report":
        summary = write_fitted_report(args.results, args.study, args.data, args.out)
        print(
            f"wrote {summary['path']}; {summary['misses_scored']} of 15 targets outside "
            "tolerance at 12 to 60 months"
        )
    elif args.command == "calibration":
        print("wrote", write_calibration(args.data, args.results, args.out)["path"])
    elif args.command == "backtest":
        print("wrote", write_backtest(args.data, args.out)["path"])
    else:
        print("wrote", write_worked(args.data, args.out)["path"])
