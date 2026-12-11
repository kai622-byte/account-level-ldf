import numpy as np
import pytest

from ldf.features.filings import RealBook

ORIGINS = np.arange(2014, 2026)
AGES = 12 * np.arange(1, 11)
INCURRED = np.array([100.0, 220.0, 300.0, 330.0, 345.0, 352.0, 356.0, 358.0, 359.0, 359.5])
REPORTED = np.array([50.0, 70.0, 77.0, 80.0, 81.5, 82.3, 82.7, 82.9, 83.0, 83.05])
OPEN = np.array([15.0, 12.0, 8.0, 4.0, 2.5, 1.6, 1.0, 0.6, 0.4, 0.25])
LEVEL = np.array([1.0, 1.1, 0.9, 1.2, 1.0, 1.05, 0.95, 1.1, 1.0, 0.9, 1.0, 1.05])
WITH_PAYMENT = 0.3


def triangle(pattern: np.ndarray, level: np.ndarray = LEVEL) -> np.ndarray:
    values = level[:, None] * pattern[None, :]
    lengths = np.minimum(len(AGES), len(ORIGINS) - np.arange(len(ORIGINS)))
    return np.where(np.arange(len(AGES))[None, :] < lengths[:, None], values, np.nan)


def book(open_level: np.ndarray = LEVEL) -> RealBook:
    measures = {
        "case_incurred": triangle(INCURRED),
        "reported": triangle(REPORTED),
        "outstanding": triangle(OPEN, open_level),
        "closed_with_payment": triangle(WITH_PAYMENT * REPORTED),
    }
    measures["incurred_net"] = 1.5 * measures["case_incurred"]
    measures["bulk_ibnr_net"] = 0.5 * measures["case_incurred"]
    measures["paid_net"] = 0.5 * measures["case_incurred"]
    return RealBook("example", 2025, (2025,), ORIGINS, AGES, measures)


@pytest.fixture
def patterns() -> dict:
    return {
        "incurred": INCURRED,
        "reported": REPORTED,
        "open": OPEN,
        "level": LEVEL,
        "with_payment": WITH_PAYMENT,
    }


@pytest.fixture
def proportional_book() -> RealBook:
    return book()


@pytest.fixture
def uneven_book() -> RealBook:
    level = LEVEL.copy()
    level[-2] *= 1.4
    level[-1] *= 0.6
    return book(level)
