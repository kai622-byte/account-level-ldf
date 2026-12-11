import argparse
from pathlib import Path

from ldf.features.paper.closed_form import write_closed_form
from ldf.features.paper.drivers import (
    StoredResultsError,
    band_table,
    bin_table,
    book_accounts,
    write_drivers,
)
from ldf.features.paper.figures import INK, MUTED, RULE, STYLE, pyplot, save_figure, write_figures
from ldf.features.paper.render import (
    Column,
    estimator_gloss,
    estimator_label,
    latex_table,
    markdown_table,
    write_tables,
)
from ldf.features.paper.worked_account import (
    AGES as WORKED_AGES,
)
from ldf.features.paper.worked_account import (
    LEVELS,
    OPEN,
    REPORTED,
    TYPICAL,
    YEARS,
    account_rows,
    level_columns,
    levels_table,
    pooled_ultimate_count,
    worked_account,
    write_worked_account,
    year_columns,
    years_table,
)

__all__ = [
    "INK",
    "LEVELS",
    "MUTED",
    "OPEN",
    "REPORTED",
    "RULE",
    "STYLE",
    "TYPICAL",
    "WORKED_AGES",
    "YEARS",
    "Column",
    "StoredResultsError",
    "account_rows",
    "band_table",
    "bin_table",
    "book_accounts",
    "estimator_gloss",
    "estimator_label",
    "latex_table",
    "level_columns",
    "levels_table",
    "main",
    "markdown_table",
    "pooled_ultimate_count",
    "pyplot",
    "save_figure",
    "worked_account",
    "write_closed_form",
    "write_drivers",
    "write_figures",
    "write_tables",
    "write_worked_account",
    "year_columns",
    "years_table",
]


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(prog="ldf-paper")
    commands = parser.add_subparsers(dest="command", required=True)
    drivers = commands.add_parser("drivers")
    drivers.add_argument("--results", type=Path, required=True)
    drivers.add_argument("--out", type=Path, required=True)
    drivers.add_argument("--workers", type=int)
    worked = commands.add_parser("worked-account")
    worked.add_argument("--examples", type=Path, required=True)
    worked.add_argument("--out", type=Path, required=True)
    figures = commands.add_parser("figures")
    figures.add_argument("--results", type=Path, required=True)
    figures.add_argument("--out", type=Path, required=True)
    closed = commands.add_parser("closed-form")
    closed.add_argument("--results", type=Path, required=True)
    closed.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "drivers":
        summary = write_drivers(args.results, args.out, workers=args.workers)
        print(
            f"{summary['accounts']} accounts; stored results reproduced to "
            f"{summary['difference_from_stored']:.1e}; wrote {summary['tables']} and "
            f"{summary['figure']}"
        )
    elif args.command == "closed-form":
        summary = write_closed_form(args.results, args.out)
        print(
            f"wrote {summary['tables']}; largest gap in standard errors "
            + ", ".join(f"{run} {z:.1f}" for run, z in summary["largest"].items())
        )
    elif args.command == "worked-account":
        print("wrote", write_worked_account(args.examples, args.out)["tables"])
    else:
        print("wrote", ", ".join(write_figures(args.results, args.out)["figures"]))
