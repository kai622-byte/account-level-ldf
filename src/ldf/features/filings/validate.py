from dataclasses import dataclass

import numpy as np
import pandas as pd

from ldf.features.filings.extract import KEYS, Extracted
from ldf.features.filings.parse import PRIOR

PASS = "pass"
FAIL = "FAIL"
ROUNDING = 1.0


class ValidationError(ValueError):
    pass


@dataclass(frozen=True)
class Check:
    check: str
    carrier: str
    statements: str
    cells: int
    differing: int
    largest: float
    tolerance: float
    outcome: str
    note: str = ""


def _wide(triangles: pd.DataFrame) -> pd.DataFrame:
    return triangles.pivot_table(
        index=["accident_year", "valuation_year"], columns="measure", values="value"
    )


def _columns(columns: pd.DataFrame, part: str) -> pd.DataFrame:
    rows = columns[columns["part"] == part]
    return rows.pivot(index="accident_year", columns="column", values="value")


def _result(check, carrier, statements, difference, tolerance, note="", cells=None) -> Check:
    difference = np.asarray(difference, dtype=float)
    difference = difference[~np.isnan(difference)]
    largest = float(np.abs(difference).max()) if difference.size else 0.0
    return Check(
        check=check,
        carrier=carrier,
        statements=str(statements),
        cells=int(difference.size if cells is None else cells),
        differing=int(np.count_nonzero(difference)),
        largest=largest,
        tolerance=float(tolerance),
        outcome=PASS if largest <= tolerance else FAIL,
        note=note,
    )


def _violations(check, carrier, statements, shortfall, note="") -> Check:
    shortfall = np.asarray(shortfall, dtype=float)
    shortfall = shortfall[~np.isnan(shortfall)]
    worst = float(max(shortfall.max(), 0.0)) if shortfall.size else 0.0
    count = int(np.count_nonzero(shortfall > 0))
    return Check(
        check=check,
        carrier=carrier,
        statements=str(statements),
        cells=int(shortfall.size),
        differing=count,
        largest=worst,
        tolerance=0.0,
        outcome=PASS if count == 0 else FAIL,
        note=note,
    )


def across_statements(triangles: pd.DataFrame) -> list[Check]:
    checks = []
    years_only = triangles[triangles["accident_year"] != PRIOR]
    for (carrier, part, measure), rows in years_only.groupby(["carrier", "part", "measure"]):
        wide = rows.pivot_table(
            index=["accident_year", "valuation_year"], columns="statement_year", values="value"
        )
        shared = wide[wide.notna().sum(axis=1) >= 2]
        spread = shared.max(axis=1) - shared.min(axis=1)
        years = sorted(int(y) for y in rows["statement_year"].unique())
        checks.append(
            _result(
                f"part {part} {measure}: the same cell in two or more statements",
                carrier,
                f"{years[0]} to {years[-1]}",
                spread,
                0.0,
            )
        )
    return checks


def within_statement(
    carrier: str,
    year: int,
    triangles: pd.DataFrame,
    columns: pd.DataFrame,
    case_discount: float = 0.0,
    ibnr_discount: float = 0.0,
) -> list[Check]:
    wide = _wide(triangles)
    years = wide[wide.index.get_level_values("accident_year") != PRIOR]
    case_incurred = years["incurred_net"] - years["bulk_ibnr_net"]
    checks = [
        _violations(
            "part 5H: outstanding count at most the reported count",
            carrier,
            year,
            years["outstanding"] - years["reported"],
        ),
        _violations("part 5H: no negative outstanding count", carrier, year, -years["outstanding"]),
        _violations(
            "part 5H: closed with payment at most reported less outstanding",
            carrier,
            year,
            years["closed_with_payment"] - (years["reported"] - years["outstanding"]),
        ),
        _violations(
            "parts 2H to 4H: case-incurred (part 2 less part 4) at least paid (part 3)",
            carrier,
            year,
            years["paid_net"] - case_incurred,
        ),
    ]
    latest = wide.xs(year, level="valuation_year")
    one, two, three = _columns(columns, "1H"), _columns(columns, "2H"), _columns(columns, "3H")
    one = one.reindex(latest.index)
    accident = latest.index != PRIOR
    checks += [
        _result(
            "part 1H column 12 against part 5H section 3, latest year",
            carrier,
            year,
            (one[12] - latest["reported"])[accident],
            0.0,
        ),
        _result(
            "part 1H column 25 against part 5H section 2, latest year",
            carrier,
            year,
            one[25] - latest["outstanding"],
            0.0,
        ),
        _result(
            "part 3H column 11 against part 5H section 1, latest year",
            carrier,
            year,
            (three[11].reindex(latest.index) - latest["closed_with_payment"])[accident],
            0.0,
        ),
        _result(
            "closed with payment, closed without payment and outstanding add to reported",
            carrier,
            year,
            (
                three[11].reindex(latest.index)
                + three[12].reindex(latest.index)
                + latest["outstanding"]
                - latest["reported"]
            )[accident],
            ROUNDING,
            note="a difference of 1 is what separately rounded shares of a count produce",
        ),
        _result(
            "part 1H net paid loss and defense (4 - 5 + 6 - 7) against part 3H, latest year",
            carrier,
            year,
            (one[4] - one[5] + one[6] - one[7] - latest["paid_net"])[accident],
            2 * ROUNDING,
        ),
    ]
    case_gap = (
        latest["incurred_net"]
        - latest["bulk_ibnr_net"]
        - latest["paid_net"]
        - (one[13] - one[14] + one[17] - one[18])
    )
    bulk_gap = latest["bulk_ibnr_net"] - (one[15] - one[16] + one[19] - one[20])
    discount_note = (
        "parts 2 and 4 are gross of tabular discount and part 1 is net of it; the total gap "
        "is compared with the tabular discount in the statement's note 32"
        if case_discount or ibnr_discount
        else ""
    )
    checks += [
        _result(
            "net case reserves: parts 2H - 4H - 3H against part 1H (13 - 14 + 17 - 18), "
            "all rows less disclosed tabular discount",
            carrier,
            year,
            [case_gap.sum() - case_discount / 1000.0],
            6 * ROUNDING,
            note=discount_note,
            cells=len(case_gap),
        ),
        _result(
            "net bulk and IBNR: part 4H against part 1H (15 - 16 + 19 - 20), all rows less "
            "disclosed tabular discount",
            carrier,
            year,
            [bulk_gap.sum() - ibnr_discount / 1000.0],
            6 * ROUNDING,
            note=discount_note,
            cells=len(bulk_gap),
        ),
        _violations(
            "net bulk and IBNR by accident year: part 4H not below part 1H beyond rounding",
            carrier,
            year,
            -(bulk_gap[accident] + 2 * ROUNDING),
        ),
    ]
    previous = wide.xs(year - 1, level="valuation_year")["incurred_net"]
    earlier = wide.xs(year - 2, level="valuation_year")["incurred_net"]
    current = latest["incurred_net"]
    checks += [
        _result(
            "part 2H column 11, one-year development, against the triangle",
            carrier,
            year,
            (two[11] - (current - previous)).dropna(),
            ROUNDING,
        ),
        _result(
            "part 2H column 12, two-year development, against the triangle",
            carrier,
            year,
            (two[12] - (current - earlier)).dropna(),
            ROUNDING,
        ),
    ]
    return checks


def pooling_percentage(columns: pd.DataFrame) -> pd.DataFrame:
    rows = columns[(columns["part"] == "1H") & (columns["column"] == 34)].dropna(subset=["value"])
    return (
        rows.groupby(KEYS)["value"]
        .agg(["min", "max"])
        .rename(columns={"min": "lowest", "max": "highest"})
        .reset_index()
    )


def pool_members(extracted: Extracted, manifest: pd.DataFrame) -> pd.DataFrame:
    frames = []
    triangles = extracted.triangles[extracted.triangles["accident_year"] != PRIOR]
    for pool, members in manifest.groupby("pool"):
        by_carrier = members.groupby("carrier")["statement_year"].apply(set)
        common = set.intersection(*by_carrier)
        if len(by_carrier) < 2 or not common:
            continue
        year = max(common)
        share = members.drop_duplicates("carrier").set_index("carrier")["pool_percentage"] / 100
        rows = triangles[
            triangles["carrier"].isin(by_carrier.index)
            & (triangles["statement_year"] == year)
            & (triangles["valuation_year"] == year)
            & triangles["measure"].isin(["reported", "outstanding", "incurred_net"])
        ]
        wide = rows.pivot_table(
            index=["carrier", "accident_year"], columns="measure", values="value"
        ).reset_index()
        wide.insert(0, "statement_year", year)
        wide.insert(0, "pool", pool)
        wide["pool_percentage"] = 100 * wide["carrier"].map(share)
        for measure in ("reported", "outstanding", "incurred_net"):
            wide[f"pool_{measure}"] = wide[measure] / wide["carrier"].map(share)
        frames.append(wide)
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def validate(extracted: Extracted, discounts: pd.DataFrame | None = None) -> pd.DataFrame:
    checks = across_statements(extracted.triangles)
    disclosed = {}
    if discounts is not None:
        disclosed = {
            (row["carrier"], int(row["statement_year"])): (
                float(row["case_discount"]),
                float(row["ibnr_discount"]),
            )
            for _, row in discounts.iterrows()
        }
    for (carrier, year), triangles in extracted.triangles.groupby(KEYS):
        columns = extracted.columns[
            (extracted.columns["carrier"] == carrier)
            & (extracted.columns["statement_year"] == year)
        ]
        case, ibnr = disclosed.get((carrier, int(year)), (0.0, 0.0))
        checks += within_statement(carrier, int(year), triangles, columns, case, ibnr)
    pooling = pooling_percentage(extracted.columns)
    for carrier, rows in pooling.groupby("carrier"):
        low, high = rows["lowest"].min(), rows["highest"].max()
        years = f"{int(rows['statement_year'].min())} to {int(rows['statement_year'].max())}"
        checks.append(
            Check(
                check="part 1H column 34: one pooling percentage in every row and statement",
                carrier=carrier,
                statements=years,
                cells=len(rows),
                differing=int(high != low),
                largest=float(high - low),
                tolerance=0.0,
                outcome=PASS if high == low else FAIL,
                note=f"{low:g}%",
            )
        )
    return pd.DataFrame([vars(c) for c in checks])


def require_pass(table: pd.DataFrame) -> None:
    failed = table[table["outcome"] != PASS]
    if len(failed):
        first = failed.iloc[0]
        raise ValidationError(
            f"{len(failed)} validation checks failed; the first is {first['check']!r} for "
            f"{first['carrier']} {first['statements']} (largest difference {first['largest']:g})"
        )
