"""Low support at the first portfolio age changes the warning only."""

import numpy as np
import pytest

from ldf import account_level_ldf as model
from ldf.features.calculator import compute
from ldf.shared import AccountRows, BookTriangles, Triangle

AGES = (12, 24)
YEARS = (
    model.PortfolioYear(1, (153, 306), (10, 10), (1, 0)),
    model.PortfolioYear(2, (153,), (10,), (1,)),
)
WARNING = (
    "Age 12 has only 2 open claims, below the minimum of 10. "
    "There is no earlier age to pool with. Use the estimate with caution."
)


def test_two_open_claims_warn_without_changing_the_estimate():
    profile = model.calibrate(AGES, YEARS)
    account = [model.AccountYear(2, 12, 20, 1, 1)]
    result = model.estimate(profile, account)
    assert profile.warnings.count(WARNING) == result.warnings.count(WARNING) == 1
    assert result.totals.ultimate_loss == 173
    assert result.totals.portfolio_loss == 40
    supported = model.calibrate(AGES, YEARS, minimum_support=2)
    assert result.rows == model.estimate(supported, account).rows
    assert not any("no earlier age" in w for w in supported.warnings)


def test_full_calculator_reports_the_same_warning_and_amounts():
    def triangle(field):
        older, newer = (getattr(year, field) for year in YEARS)
        values = np.array([older, (*newer, np.nan)])
        return Triangle(np.array([1, 2]), np.array(AGES), values)

    book = BookTriangles(triangle("incurred"), triangle("open"), triangle("reported"))
    account = AccountRows(*(np.array([v]) for v in (1, 2, 12, 20, 1, 1)))
    result = compute(book, account)
    assert result.warnings.count(WARNING) == 1
    assert result.totals["ultimate loss"] == 173
    assert result.totals["portfolio-factor ultimate loss"] == 40


@pytest.mark.parametrize(("opens", "minimum"), [(0, 0), (0, 3), (1, 3), (3, 3), (4, 3)])
def test_warning_respects_the_first_age_and_selected_minimum(opens, minimum):
    years = (model.PortfolioYear(1, (100,), (5,), (opens,)),)
    profile = model.calibrate((6,), years, minimum_support=minimum)
    warnings = [w for w in profile.warnings if "no earlier age" in w]
    if opens < minimum:
        assert len(warnings) == 1
        assert f"Age 6 has only {opens} open claim" in warnings[0]
        assert f"below the minimum of {minimum}." in warnings[0]
    else:
        assert not warnings
