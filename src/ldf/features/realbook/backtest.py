from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from ldf.features.development import BookInputError, observed_lengths
from ldf.features.filings import RealBook
from ldf.features.paper import Column, write_tables
from ldf.features.realbook.books import (
    BASIS,
    NAMES,
    PRIMARY,
    SAME_POOL,
    Fitted,
    fit,
    load,
    single_statement,
)

KNOWN_YEAR = 2022
HORIZON = 3
HORIZONS = (1, 2, 3)
STABILITY_YEARS = (2022, 2025)
CHAIN_LADDER = "chain_ladder"
OPEN_COUNT = "open_count"


@dataclass(frozen=True)
class Horizon:
    years: int
    open_development: np.ndarray
    support: np.ndarray
    chain_ladder: np.ndarray
    open_count: np.ndarray
    unreported: np.ndarray


def _ahead(values: np.ndarray, factors: np.ndarray, lengths: np.ndarray, k: int, h: int):
    target = np.full(values.shape[0], np.nan)
    for i in range(values.shape[0]):
        if lengths[i] < k + 1:
            continue
        if lengths[i] >= k + h + 1:
            target[i] = values[i, k + h]
        else:
            latest = lengths[i] - 1
            target[i] = values[i, latest] * np.prod(factors[latest : k + h])
    return target


def horizon_calibration(
    fitted: Fitted, years: int, closed_load: float = 0.0, late_relativity: float = 1.0
) -> Horizon:
    book = fitted.calibration.book
    development = fitted.calibration.development
    incurred = book.incurred.values
    opened = book.open_counts.values
    reported = book.reported_counts.values
    n_origins, n_ages = incurred.shape
    lengths = observed_lengths(n_origins, n_ages)
    severity = development.severity
    d = np.full(n_ages, np.nan)
    support = np.zeros(n_ages)
    chain = np.full(n_origins, np.nan)
    status = np.full(n_origins, np.nan)
    unreported = np.full(n_origins, np.nan)
    for k in range(n_ages - years):
        rows = lengths >= k + 1
        target = _ahead(incurred, development.age_to_age, lengths, k, years)
        counts = _ahead(reported, development.count_age_to_age, lengths, k, years)
        closed = reported[rows, k] - opened[rows, k]
        late = counts[rows] - reported[rows, k]
        numerator = np.sum(
            target[rows]
            - incurred[rows, k]
            - closed_load * severity[rows] * closed
            - late_relativity * severity[rows] * late
        )
        denominator = np.sum(severity[rows] * opened[rows, k])
        d[k] = numerator / denominator
        support[k] = opened[rows, k].sum()
    for i in range(n_origins):
        k = lengths[i] - 1
        if k + years > n_ages - 1:
            continue
        chain[i] = incurred[i, k] * np.prod(development.age_to_age[k : k + years])
        count = reported[i, k] * np.prod(development.count_age_to_age[k : k + years])
        unreported[i] = count - reported[i, k]
        status[i] = (
            incurred[i, k]
            + d[k] * severity[i] * opened[i, k]
            + closed_load * severity[i] * (reported[i, k] - opened[i, k])
            + late_relativity * severity[i] * unreported[i]
        )
    return Horizon(years, d, support, chain, status, unreported)


def backtest(known: Fitted, later: RealBook, years: int = HORIZON) -> pd.DataFrame:
    horizon = horizon_calibration(known, years)
    book = known.calibration.book
    n_origins, n_ages = book.incurred.values.shape
    lengths = observed_lengths(n_origins, n_ages)
    rows = []
    for i, origin in enumerate(book.origins):
        k = lengths[i] - 1
        if np.isnan(horizon.chain_ladder[i]):
            continue
        j = int(np.searchsorted(later.origins, origin))
        actual = later.measures["case_incurred"][j, k + years]
        rows.append(
            {
                "year": str(origin),
                "age_known": str(book.ages[k]),
                "age_later": str(book.ages[k + years]),
                "incurred": book.incurred.values[i, k],
                "open_share": book.open_counts.values[i, k] / book.reported_counts.values[i, k],
                "book_open_share": known.calibration.open_share[k],
                "actual": actual,
                CHAIN_LADDER: horizon.chain_ladder[i],
                OPEN_COUNT: horizon.open_count[i],
                f"{CHAIN_LADDER}_error": horizon.chain_ladder[i] / actual - 1,
                f"{OPEN_COUNT}_error": horizon.open_count[i] / actual - 1,
            }
        )
    return pd.DataFrame(rows)


def summary(table: pd.DataFrame) -> dict[str, float]:
    result = {"years": len(table)}
    for method in (CHAIN_LADDER, OPEN_COUNT):
        error = table[f"{method}_error"]
        result[f"{method}_mean_abs"] = float(error.abs().mean())
        result[f"{method}_rms"] = float(np.sqrt((error**2).mean()))
        result[f"{method}_total"] = float(table[method].sum() / table["actual"].sum() - 1)
    return result


def stability(data: Path, carrier: str) -> pd.DataFrame:
    fitted = {year: fit(single_statement(data, carrier, year)) for year in STABILITY_YEARS}
    first = fitted[STABILITY_YEARS[0]].calibration
    table = pd.DataFrame({"age": [str(a) for a in first.ages]})
    for year, f in fitted.items():
        cal = f.calibration
        table[f"share_{year}"] = cal.development.reported_share
        table[f"open_{year}"] = cal.open_share
        table[f"factor_{year}"] = cal.development.to_ultimate
        table[f"d_{year}"] = cal.open_development
    return table, fitted


def stability_columns() -> list[Column]:
    columns = [Column("age", "Age")]
    for key, group, digits in (
        ("share", "Reported, F", 3),
        ("open", "Open share", 3),
        ("factor", "Factor, f", 3),
        ("d", "Per open, d", 2),
    ):
        columns += [Column(f"{key}_{y}", str(y), digits, group=group) for y in STABILITY_YEARS]
    return columns


BACKTEST_COLUMNS = [
    Column("year", "Year"),
    Column("age_known", "From"),
    Column("age_later", "To"),
    Column("incurred", str(KNOWN_YEAR), 0, group="Case-incurred"),
    Column("actual", str(KNOWN_YEAR + HORIZON), 0, group="Case-incurred"),
    Column("open_share", "Year", 1, 100, group="Open share, %"),
    Column("book_open_share", "Column", 1, 100, group="Open share, %"),
    Column(CHAIN_LADDER, "Ladder", 0, group="Predicted"),
    Column(OPEN_COUNT, "Open count", 0, group="Predicted"),
    Column(f"{CHAIN_LADDER}_error", "Ladder", 1, 100, True, group="Error, %"),
    Column(f"{OPEN_COUNT}_error", "Open count", 1, 100, True, group="Error, %"),
]
SUMMARY_COLUMNS = [
    Column("book", "Portfolio"),
    Column("horizon", "Years ahead", 0),
    Column("years", "Accident years", 0),
    Column(f"{CHAIN_LADDER}_mean_abs", "Chain ladder", 1, 100, group="Mean absolute error, %"),
    Column(f"{OPEN_COUNT}_mean_abs", "Open count", 1, 100, group="Mean absolute error, %"),
    Column(f"{CHAIN_LADDER}_total", "Chain ladder", 1, 100, True, group="Error of the total, %"),
    Column(f"{OPEN_COUNT}_total", "Open count", 1, 100, True, group="Error of the total, %"),
]


def write_backtest(data: Path, out: Path) -> dict:
    out = Path(out)
    tables = out / "paper" / "tables"
    books = load(data)
    stable, fitted = stability(data, PRIMARY)
    results, summaries, refused = {}, [], {}
    for carrier in (PRIMARY, SAME_POOL):
        try:
            known = fit(single_statement(data, carrier, KNOWN_YEAR))
        except BookInputError as error:
            refused[carrier] = str(error)
            continue
        for years in HORIZONS:
            table = backtest(known, books[carrier], years)
            if years == HORIZON:
                results[carrier] = table
            summaries.append({"book": NAMES[carrier], "horizon": years} | summary(table))
    overall = pd.DataFrame(summaries)
    sections = {
        "stability": write_tables(tables, "real-stability", stable, stability_columns()),
        "summary": write_tables(tables, "real-backtest-summary", overall, SUMMARY_COLUMNS),
    }
    for carrier, table in results.items():
        sections[carrier] = write_tables(
            tables, f"real-backtest-{carrier}", table, BACKTEST_COLUMNS
        )
    tails = "; ".join(
        f"{year}: incurred {f.tail_incurred.factor:.4f}, count {f.tail_count.factor:.4f}"
        for year, f in fitted.items()
    )
    n_years = len(results[PRIMARY])
    text = [
        "# Stability and a backtest on a real portfolio",
        "",
        "Generated by `uv run ldf-realbook backtest`.",
        "",
        "**Basis.** " + BASIS,
        "",
        f"**What this is.** {n_years} accident years of one portfolio, one valuation date three "
        "years after another. It is a portfolio-level test of two ways of spreading a column's "
        "development over accident years. It says nothing about accounts, it supports no "
        "claim of significance, and it is not a validation of the account-level method.",
        "",
        "## Stability of the calibration",
        "",
        f"{NAMES[PRIMARY]}: the triangle of the {STABILITY_YEARS[0]} statement (accident "
        f"years {STABILITY_YEARS[0] - 9} to {STABILITY_YEARS[0]}) against that of the "
        f"{STABILITY_YEARS[1]} statement ({STABILITY_YEARS[1] - 9} to {STABILITY_YEARS[1]}), "
        f"each with its own decay tail ({tails}). The late ages rest on one to four accident "
        "years, and the tail rule is fitted to them.",
        "",
        sections["stability"],
        "",
        "## Three years ahead",
        "",
        f"Known at year-end {KNOWN_YEAR}: the triangle of the {KNOWN_YEAR} statement. "
        f"Predicted: case-incurred at year-end {KNOWN_YEAR + HORIZON}, read from the "
        f"{KNOWN_YEAR + HORIZON} statement. Accident years older than "
        f"{KNOWN_YEAR + HORIZON - 9} have left the later statement's ten years and cannot be "
        "scored.",
        "",
        "- **Chain ladder.** Case-incurred times the product of the next three all-year "
        "volume-weighted age-to-age factors.",
        "- **Open count.** Case-incurred, plus development per open claim over three years "
        "times the year's unit and its open count, plus the unit times the count the "
        "reported-count factors add over three years (r = 1, c = 0). Development per open "
        "claim over three years is calibrated by age as in the methodology note's section 7, "
        "with the value three years ahead in place of the ultimate: observed where the "
        "triangle has it, chain ladder otherwise. For each age column the two methods "
        "predict the same total; they differ in how they spread it over accident years.",
        "",
        "The open share columns give the year's open share of reported claims at year-end "
        f"{KNOWN_YEAR} and the all-year share of its age column.",
        "",
    ]
    for carrier in (PRIMARY, SAME_POOL):
        text += [f"### {NAMES[carrier]}", ""]
        if carrier in refused:
            text += [
                f"Not run. The calibration refuses the {KNOWN_YEAR} triangle: "
                f"{refused[carrier]}. Reported counts of the oldest accident years fall "
                "between year-ends there.",
                "",
            ]
        else:
            text += [sections[carrier], ""]
    text += [
        "## Summary",
        "",
        f"One and two years ahead use year-end {KNOWN_YEAR + 1} and {KNOWN_YEAR + 2} of the "
        "same triangle; the three horizons share accident years and are not independent.",
        "",
        sections["summary"],
        "",
    ]
    path = out / "research" / "real-book" / "backtest.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(text))
    return {
        "path": str(path),
        "results": results,
        "summary": overall,
        "stability": stable,
        "refused": refused,
    }
