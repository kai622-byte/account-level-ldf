"""Run the CSV example with Python 3.13+ and no installed packages."""

import argparse
import csv
import sys
from collections.abc import Callable
from pathlib import Path
from statistics import median
from timeit import Timer

ROOT = Path(__file__).resolve().parent
if not (ROOT / "ldf_lite.py").is_file():  # Running from the source tree.
    ROOT = ROOT.parent
    sys.path.insert(0, str(ROOT / "src" / "ldf"))

from ldf_lite import AccountYear, PortfolioYear, calibrate, estimate  # noqa: E402


def _table(path: Path) -> tuple[list[str], list[list[str]]]:
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        header = next(reader, [])
        if not header or len(set(header)) != len(header):
            raise ValueError(f"{path.name} has a missing or duplicate header")
        rows = []
        for row in reader:
            if not row:
                continue
            if len(row) != len(header):
                raise ValueError(f"{path.name}, line {reader.line_num} has the wrong column count")
            rows.append([cell.strip() for cell in row])
    return header, rows


def load_portfolio(directory: Path) -> tuple[tuple[int, ...], list[PortfolioYear]]:
    """Read the example CSV layout. Each triangle must have the same years and ages."""
    triangles = []
    for name in ("book_incurred.csv", "book_reported_counts.csv", "book_open_counts.csv"):
        header, rows = _table(directory / name)
        if header[0] != "accident_year":
            raise ValueError(f"{name} must start with accident_year")
        ages = tuple(int(age) for age in header[1:])
        years = [int(row[0]) for row in rows]
        if not triangles:
            labels = ages, years
        elif (ages, years) != labels:
            raise ValueError(f"{name} must match the ages and years in book_incurred.csv")
        triangle = []
        for i, row in enumerate(rows):
            size = min(len(ages), len(years) - i)
            observed = row[1 : size + 1]
            if not all(observed) or any(row[size + 1 :]):
                raise ValueError(f"{name}, year {years[i]} must have {size} leading values")
            triangle.append(tuple(map(float, observed)))
        triangles.append(triangle)

    exposures: list[float | None] = [None] * len(years)
    exposure_file = directory / "book_exposure.csv"
    if exposure_file.is_file():
        header, rows = _table(exposure_file)
        if header != ["accident_year", "exposure"] or [int(row[0]) for row in rows] != years:
            raise ValueError("book_exposure.csv needs accident_year,exposure in triangle order")
        exposures = [float(row[1]) for row in rows]
    incurred, reported, opened = triangles
    portfolio = [
        PortfolioYear(year, incurred[i], reported[i], opened[i], exposures[i])
        for i, year in enumerate(years)
    ]

    return ages, portfolio


def load_account(directory: Path) -> list[AccountYear]:
    header, rows = _table(directory / "account_history.csv")
    required = ["accident_year", "age", "reported_incurred", "reported_count", "open_count"]
    if header not in (required, [*required, "exposure"]):
        raise ValueError(f"account_history.csv needs {','.join(required)} and optional exposure")
    return [
        AccountYear(
            int(row[0]),
            int(row[1]),
            float(row[2]),
            float(row[3]),
            float(row[4]),
            float(row[5]) if len(row) == 6 and row[5] else None,
        )
        for row in rows
    ]


def _microseconds(operation: Callable[[], object]) -> float:
    timer = Timer(operation)
    count, _ = timer.autorange()
    return median(timer.repeat(repeat=5, number=count)) * 1_000_000 / count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?", default=ROOT / "examples")
    option = parser.add_mutually_exclusive_group()
    option.add_argument("--age", type=int, help="look up portfolio factors at this month")
    option.add_argument(
        "--benchmark", action="store_true", help="time calculations without CSV I/O"
    )
    args = parser.parse_args()
    try:
        ages, years = load_portfolio(args.directory)
        portfolio = calibrate(ages, years)
        if args.age is not None:
            age = args.age
            point = portfolio.at_age(age)
            print(f"Portfolio at {age} months")
            if age > ages[-1]:
                print(f"Using the last age {ages[-1]} and the tail.")
            elif age not in ages:
                lo = max(a for a in ages if a < age)
                hi = min(a for a in ages if a > age)
                for start, end in ((lo, age), (age, hi)):
                    loss, count = portfolio.link_ratios(start, end)
                    print(f"{start} to {end} months    loss {loss:.6f}    count {count:.6f}")
            print(f"Loss factor to ultimate     {point.loss_factor:.6f}")
            print(f"Count factor to ultimate    {point.count_factor:.6f}")
            print(f"Development per open claim  {point.open_development:.6f}")
            return
        account = load_account(args.directory)
        result = estimate(portfolio, account)
    except (OSError, csv.Error, ValueError) as exc:
        parser.error(str(exc))

    print(f"Untrended losses ({result.mode})")
    print(f"Reported incurred           {result.totals.incurred:16,.2f}")
    print(f"Account-adjusted ultimate   {result.totals.ultimate_loss:16,.2f}")
    print(f"Portfolio-factor ultimate   {result.totals.portfolio_loss:16,.2f}")
    for warning in result.warnings:
        print(f"Warning: {warning}")
    if args.benchmark:
        calibration = _microseconds(lambda: calibrate(ages, years))
        scoring = _microseconds(lambda: estimate(portfolio, account))
        print("Median of 5 runs, excluding file reads")
        print(f"Calibrate one portfolio     {calibration:12,.2f} microseconds")
        print(f"Score one {len(account)}-year account    {scoring:12,.2f} microseconds")


if __name__ == "__main__":
    main()
