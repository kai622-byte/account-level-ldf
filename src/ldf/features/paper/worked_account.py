from pathlib import Path

import numpy as np
import pandas as pd

from ldf.features.calculator import CalculatorResult, compute, read_book_csv
from ldf.features.paper.render import Column, write_tables
from ldf.shared import AccountRows, BookTriangles

YEARS = (2025, 2024, 2023, 2022, 2021)
AGES = (12, 24, 36, 48, 60)
REPORTED = (10.0, 6.0, 11.0, 13.0, 15.0)
OPEN = (2.0, 1.0, 0.0, 0.0, 0.0)
INCURRED_PER_CLAIM = {
    12: (1.072, 0.445),
    24: (1.467, 0.576),
    36: (1.714, 0.739),
    48: (1.895, 0.845),
    60: (2.064, 0.905),
}
LEVELS = (("half", 0.5), ("typical", 1.0), ("double", 2.0))
TYPICAL = "typical"


def account_rows(incurred) -> AccountRows:
    return AccountRows(
        account=np.zeros(len(YEARS), dtype=int),
        origin=np.asarray(YEARS),
        age=np.asarray(AGES),
        incurred=np.asarray(incurred, dtype=float),
        reported=np.asarray(REPORTED),
        open=np.asarray(OPEN),
    )


def typical_incurred(book: BookTriangles) -> np.ndarray:
    diagonal = compute(book, account_rows(np.zeros(len(YEARS)))).diagonal
    severity = diagonal.set_index("accident year")["severity S"].loc[list(YEARS)].to_numpy()
    per_open, per_closed = np.array([INCURRED_PER_CLAIM[age] for age in AGES]).T
    open_, reported = np.asarray(OPEN), np.asarray(REPORTED)
    return (open_ * per_open + (reported - open_) * per_closed) * severity


def worked_account(book: BookTriangles) -> dict[str, CalculatorResult]:
    typical = typical_incurred(book)
    return {name: compute(book, account_rows(multiple * typical)) for name, multiple in LEVELS}


def years_table(result: CalculatorResult) -> pd.DataFrame:
    rows = result.rows
    table = pd.DataFrame(
        {
            "year": rows["accident year"].astype(int).astype(str),
            "age": rows["age"].astype(int).astype(str),
            "reported": rows["reported count"],
            "open": rows["open count"],
            "incurred": rows["reported incurred"],
            "book_ldf": rows["portfolio loss factor"],
            "adjusted_ldf": rows["loss factor"],
            "book_unreported": rows["reported count"] * (rows["portfolio count factor"] - 1),
            "pooled_unreported": rows["not-yet-reported count"],
            "open_development": rows["development on open claims"],
            "unreported_cost": rows["not-yet-reported claims"],
            "book_ultimate": rows["portfolio-factor ultimate loss"],
            "adjusted_ultimate": rows["ultimate loss"],
        }
    )
    sums = table.drop(columns=["year", "age", "book_ldf", "adjusted_ldf"]).sum()
    total = {
        "year": "Total",
        "age": "",
        **sums.to_dict(),
        "book_ldf": sums["book_ultimate"] / sums["incurred"],
        "adjusted_ldf": sums["adjusted_ultimate"] / sums["incurred"],
    }
    return pd.concat([table, pd.DataFrame([total])[table.columns]], ignore_index=True)


def pooled_ultimate_count(result: CalculatorResult) -> float:
    rows = result.rows
    return float(rows["reported count"].sum() / (1 / rows["portfolio count factor"]).sum())


def levels_table(results: dict[str, CalculatorResult]) -> pd.DataFrame:
    rows = []
    for name, result in results.items():
        totals = result.totals
        reported = totals["reported incurred"]
        book = totals["portfolio-factor ultimate loss"]
        adjusted = totals["ultimate loss"]
        row = {"level": name, "incurred": reported}
        row |= {
            f"ldf_{age}": factor
            for age, factor in zip(result.rows["age"], result.rows["loss factor"], strict=True)
        }
        row |= {
            "adjusted_ldf": adjusted / reported,
            "book_ldf": book / reported,
            "adjusted_development": adjusted - reported,
            "book_development": book - reported,
            "difference": adjusted / book - 1,
        }
        rows.append(row)
    return pd.DataFrame(rows)


def year_columns(money_scale: float = 1e-3) -> list[Column]:
    return [
        Column("year", "Year"),
        Column("age", "Age"),
        Column("reported", "Reported", 0),
        Column("open", "Open", 0),
        Column("incurred", "Incurred", 1, money_scale),
        Column("book_ldf", "Portfolio", 3, group="LDF"),
        Column("adjusted_ldf", "Adjusted", 3, group="LDF"),
        Column("book_unreported", "Count factor", 2, group="Unreported count"),
        Column("pooled_unreported", "Pooled", 2, group="Unreported count"),
        Column("open_development", "Open claims", 1, money_scale, group="Adjusted development"),
        Column("unreported_cost", "Unreported", 1, money_scale, group="Adjusted development"),
        Column("book_ultimate", "Portfolio", 1, money_scale, group="Ultimate"),
        Column("adjusted_ultimate", "Adjusted", 1, money_scale, group="Ultimate"),
    ]


def level_columns(money_scale: float = 1e-3) -> list[Column]:
    return [
        Column("level", "Level"),
        Column("incurred", "Incurred", 1, money_scale),
        *[Column(f"ldf_{age}", str(age), 3, group="Adjusted LDF by age") for age in AGES],
        Column("book_ldf", "Portfolio", 3, group="Five-year LDF"),
        Column("adjusted_ldf", "Adjusted", 3, group="Five-year LDF"),
        Column("book_development", "Portfolio", 1, money_scale, group="Development"),
        Column("adjusted_development", "Adjusted", 1, money_scale, group="Development"),
        Column("difference", "Ultimate against portfolio, %", 1, 100, True),
    ]


YEAR_COLUMNS = year_columns()
LEVEL_COLUMNS = level_columns()


def write_worked_account(examples: Path, out: Path) -> dict:
    examples, out = Path(examples), Path(out)
    book = read_book_csv(
        examples / "book_incurred.csv",
        examples / "book_open_counts.csv",
        examples / "book_reported_counts.csv",
    )
    results = worked_account(book)
    typical = results[TYPICAL]
    years = years_table(typical)
    levels = levels_table(results)
    tables = out / "tables"
    sections = {
        "years": write_tables(tables, "worked-account-years", years, YEAR_COLUMNS),
        "levels": write_tables(tables, "worked-account-levels", levels, LEVEL_COLUMNS),
    }
    pairs = "; ".join(f"{age}: {o:g} and {c:g}" for age, (o, c) in INCURRED_PER_CLAIM.items())
    text = [
        "# A worked account on the example portfolio",
        "",
        "Generated by `uv run ldf-paper worked-account`; every number below regenerates from "
        "the files in `examples/`.",
        "",
        f"- The calculator ({typical.mode}, estimator `{typical.estimator}`, "
        "default assumptions) run on the example portfolio for an account with reported counts "
        f"{', '.join(f'{n:g}' for n in REPORTED)} and open counts "
        f"{', '.join(f'{n:g}' for n in OPEN)} at ages {', '.join(str(a) for a in AGES)} months, "
        f"accident years {YEARS[0]} back to {YEARS[-1]}, no exposure.",
        "- Typical incurred is (open x sO + closed x sC) x S, with S the portfolio's severity for "
        "the accident year from the calculator's diagonal table and sO, sC the baseline's mean "
        "incurred per open and per closed claim in units of severity (section 13 of the "
        f"simulation findings; by age in months, {pairs}).",
        "- Money is in thousands; the example portfolio's unit is a mean severity of 25,000.",
        "",
        "## By accident year at typical incurred",
        "",
        "The count factor's unreported count is n (1 - F) / F; the pooled count is the "
        "no-exposure rule, (1 - F) times the account's reported claims over its summed F. That "
        f"ratio, the account's pooled ultimate count, is "
        f"{pooled_ultimate_count(typical):.2f} claims a year.",
        "",
        sections["years"],
        "",
        "## At half, typical and double incurred",
        "",
        sections["levels"],
        "",
    ]
    (tables / "worked-account.md").write_text("\n".join(text))
    return {"tables": str(tables / "worked-account.md"), "levels": levels, "years": years}
