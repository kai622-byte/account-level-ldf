from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from ldf.features.filings.parse import PRIOR
from ldf.shared import BookTriangles, Triangle

DEVELOPMENT_YEARS = 10
MEASURES = (
    "incurred_net",
    "bulk_ibnr_net",
    "paid_net",
    "closed_with_payment",
    "outstanding",
    "reported",
)
BOOK_FILES = {
    "case_incurred": "incurred",
    "outstanding": "open_counts",
    "reported": "reported_counts",
    "paid_net": "paid",
    "closed_with_payment": "closed_with_payment_counts",
    "incurred_net": "incurred_with_bulk_and_ibnr",
}


class StitchError(ValueError):
    pass


@dataclass(frozen=True)
class RealBook:
    carrier: str
    as_of: int
    statements: tuple[int, ...]
    origins: np.ndarray
    ages: np.ndarray
    measures: dict[str, np.ndarray]

    def triangle(self, measure: str) -> Triangle:
        return Triangle(self.origins, self.ages, self.measures[measure])

    @property
    def book(self) -> BookTriangles:
        return BookTriangles(
            incurred=self.triangle("case_incurred"),
            open_counts=self.triangle("outstanding"),
            reported_counts=self.triangle("reported"),
        )


def stitch(
    triangles: pd.DataFrame,
    carrier: str,
    as_of: int | None = None,
    statements: tuple[int, ...] | None = None,
    development_years: int = DEVELOPMENT_YEARS,
) -> RealBook:
    rows = triangles[(triangles["carrier"] == carrier) & (triangles["accident_year"] != PRIOR)]
    if statements is not None:
        rows = rows[rows["statement_year"].isin(statements)]
    if rows.empty:
        raise StitchError(f"no extracted triangles for {carrier}")
    used = tuple(sorted(int(y) for y in rows["statement_year"].unique()))
    as_of = used[-1] if as_of is None else int(as_of)
    rows = rows.assign(accident_year=rows["accident_year"].astype(int))
    rows = rows[rows["valuation_year"] <= as_of]
    cells = rows.groupby(["measure", "accident_year", "valuation_year"])["value"].agg(
        ["min", "max"]
    )
    if (cells["min"] != cells["max"]).any():
        measure, accident, valuation = cells.index[(cells["min"] != cells["max"]).to_numpy()][0]
        raise StitchError(
            f"{carrier} {measure} for accident year {accident} at year-end {valuation} differs "
            "between statements"
        )
    origins = np.arange(rows["accident_year"].min(), as_of + 1)
    ages = 12 * np.arange(1, development_years + 1)
    measures = {}
    for measure in MEASURES:
        values = np.full((len(origins), len(ages)), np.nan)
        part = cells.loc[measure]["min"]
        for (accident, valuation), value in part.items():
            k = valuation - accident
            if k < development_years:
                values[accident - origins[0], k] = value
        measures[measure] = values
    measures["case_incurred"] = measures["incurred_net"] - measures["bulk_ibnr_net"]
    expected = (
        np.arange(len(ages))[None, :]
        < np.minimum(len(ages), len(origins) - np.arange(len(origins)))[:, None]
    )
    for measure, values in measures.items():
        if not np.array_equal(~np.isnan(values), expected):
            i, k = np.argwhere(~np.isnan(values) != expected)[0]
            raise StitchError(
                f"{carrier} {measure}: accident year {origins[i]} at {ages[k]} months is "
                f"{'missing' if expected[i, k] else 'outside the observed region'}"
            )
    return RealBook(
        carrier=carrier,
        as_of=as_of,
        statements=used,
        origins=origins,
        ages=ages,
        measures=measures,
    )


def triangle_frame(book: RealBook, measure: str) -> pd.DataFrame:
    frame = pd.DataFrame(book.measures[measure], columns=[str(a) for a in book.ages])
    frame.insert(0, "accident_year", book.origins)
    return frame


def write_book(book: RealBook, out: Path) -> list[Path]:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for measure, name in BOOK_FILES.items():
        path = out / f"{book.carrier}_{book.as_of}_{name}.csv"
        triangle_frame(book, measure).to_csv(path, index=False, float_format="%.0f")
        paths.append(path)
    return paths
