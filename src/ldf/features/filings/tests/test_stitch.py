import numpy as np
import pandas as pd
import pytest

from ldf.features.development import validate_book
from ldf.features.filings import StitchError, stitch, triangle_frame, write_book
from ldf.features.filings.stitch import MEASURES

BASE = {
    "incurred_net": 1000.0,
    "bulk_ibnr_net": 400.0,
    "paid_net": 100.0,
    "closed_with_payment": 5.0,
    "outstanding": 20.0,
    "reported": 50.0,
}


def statement(year: int, n_years: int = 3) -> pd.DataFrame:
    records = []
    for measure in MEASURES:
        for accident in ["Prior"] + list(range(year - n_years + 1, year + 1)):
            for valuation in range(year - n_years + 1, year + 1):
                if accident != "Prior" and valuation < accident:
                    continue
                age = 0 if accident == "Prior" else valuation - accident
                origin = 0 if accident == "Prior" else accident - 2020
                records.append(
                    {
                        "carrier": "example",
                        "statement_year": year,
                        "measure": measure,
                        "accident_year": str(accident),
                        "valuation_year": valuation,
                        "value": BASE[measure] + 10 * age + origin,
                    }
                )
    return pd.DataFrame(records)


def test_statements_stitch_into_one_trapezoid_without_the_prior_row():
    book = stitch(pd.concat([statement(2024), statement(2025)]), "example", development_years=3)
    assert list(book.origins) == [2022, 2023, 2024, 2025]
    assert list(book.ages) == [12, 24, 36]
    assert book.statements == (2024, 2025)
    reported = book.measures["reported"]
    assert np.isnan(reported[2, 2]) and np.isnan(reported[3, 1])
    assert reported[0, 2] == 50 + 20 + 2
    assert reported[1, 2] == 50 + 20 + 3
    validate_book(book.book)


def test_case_incurred_is_incurred_less_bulk_and_ibnr():
    book = stitch(statement(2025), "example", development_years=3)
    assert np.nanmax(np.abs(book.book.incurred.values - 600.0)) == 0


def test_as_of_drops_later_valuations():
    book = stitch(
        pd.concat([statement(2024), statement(2025)]), "example", as_of=2024, development_years=3
    )
    assert list(book.origins) == [2022, 2023, 2024]
    assert book.as_of == 2024


def test_a_cell_that_differs_between_statements_stops_the_stitch():
    later = statement(2025)
    rows = (
        (later["measure"] == "outstanding")
        & (later["accident_year"] == "2023")
        & (later["valuation_year"] == 2024)
    )
    later.loc[rows, "value"] += 1
    with pytest.raises(StitchError, match="differs between statements"):
        stitch(pd.concat([statement(2024), later]), "example", development_years=3)


def test_a_gap_between_statements_stops_the_stitch():
    with pytest.raises(StitchError, match="missing"):
        stitch(pd.concat([statement(2023), statement(2025)]), "example", development_years=3)


def test_an_unknown_carrier_stops_the_stitch():
    with pytest.raises(StitchError, match="no extracted triangles"):
        stitch(statement(2025), "other")


def test_written_triangles_use_the_calculator_layout(tmp_path):
    book = stitch(statement(2025), "example", development_years=3)
    paths = write_book(book, tmp_path)
    assert (tmp_path / "example_2025_incurred.csv") in paths
    frame = pd.read_csv(tmp_path / "example_2025_open_counts.csv")
    assert list(frame.columns) == ["accident_year", "12", "24", "36"]
    expected = triangle_frame(book, "outstanding")
    assert np.allclose(frame.to_numpy(dtype=float), expected.to_numpy(dtype=float), equal_nan=True)
