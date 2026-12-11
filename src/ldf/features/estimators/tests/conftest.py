import numpy as np
import pytest

from ldf.features.development import calibrate
from ldf.shared import AccountRows, BookTriangles
from ldf.shared.worked_examples import three_by_three_book


def _rows(**columns) -> AccountRows:
    n = len(columns["origin"])
    return AccountRows(
        account=np.asarray(columns.get("account", np.zeros(n, dtype=int))),
        origin=np.asarray(columns["origin"]),
        age=np.asarray(columns["age"]),
        incurred=np.asarray(columns["incurred"], dtype=float),
        reported=np.asarray(columns["reported"], dtype=float),
        open=np.asarray(columns["open"], dtype=float),
        exposure=None if "exposure" not in columns else np.asarray(columns["exposure"], float),
    )


@pytest.fixture
def make_rows():
    return _rows


@pytest.fixture
def book_with_exposure() -> BookTriangles:
    book = three_by_three_book()
    return BookTriangles(
        book.incurred, book.open_counts, book.reported_counts, np.array([100.0, 100.0, 100.0])
    )


@pytest.fixture
def calibration(book_with_exposure):
    return calibrate(book_with_exposure, minimum_support=1)


@pytest.fixture
def two_rows():
    return _rows(
        origin=[2, 3],
        age=[24, 12],
        incurred=[300.0, 200.0],
        reported=[4.0, 3.0],
        open=[1.0, 2.0],
        exposure=[40.0, 30.0],
    )
