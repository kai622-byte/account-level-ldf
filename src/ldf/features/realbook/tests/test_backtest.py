import numpy as np
import pytest

from ldf.features.realbook import backtest, fit, horizon_calibration
from ldf.features.realbook.backtest import CHAIN_LADDER, OPEN_COUNT, summary
from ldf.features.realbook.tails import NONE


def test_with_open_counts_in_proportion_the_two_methods_agree(proportional_book):
    horizon = horizon_calibration(fit(proportional_book, NONE), 2)
    scored = ~np.isnan(horizon.chain_ladder)
    assert scored.sum() == 8
    np.testing.assert_allclose(horizon.open_count[scored], horizon.chain_ladder[scored])


def test_chain_ladder_is_the_latest_value_times_the_next_factors(proportional_book, patterns):
    horizon = horizon_calibration(fit(proportional_book, NONE), 2)
    level, incurred = patterns["level"], patterns["incurred"]
    assert horizon.chain_ladder[-1] == pytest.approx(level[-1] * incurred[2])
    assert horizon.chain_ladder[-2] == pytest.approx(level[-2] * incurred[3])
    assert np.isnan(horizon.chain_ladder[:4]).all()


def test_a_year_with_more_open_claims_than_its_column_gets_more_development(uneven_book):
    horizon = horizon_calibration(fit(uneven_book, NONE), 1)
    more_open, fewer_open = 10, 11
    assert horizon.open_count[more_open] > horizon.chain_ladder[more_open]
    assert horizon.open_count[fewer_open] < horizon.chain_ladder[fewer_open]


def test_the_column_total_is_the_same_under_both_methods(uneven_book, patterns):
    fitted = fit(uneven_book, NONE)
    horizon = horizon_calibration(fitted, 1)
    book = fitted.calibration.book
    severity = fitted.calibration.development.severity
    reported = book.reported_counts.values[:, 0]
    count_factor = patterns["reported"][1] / patterns["reported"][0]
    next_reported = np.r_[book.reported_counts.values[:-1, 1], reported[-1] * count_factor]
    predicted = (
        book.incurred.values[:, 0]
        + horizon.open_development[0] * severity * book.open_counts.values[:, 0]
        + severity * (next_reported - reported)
    )
    chain = book.incurred.values[:, 0] * fitted.calibration.development.age_to_age[0]
    assert predicted.sum() == pytest.approx(chain.sum())


def test_backtest_scores_each_year_against_the_later_triangle(proportional_book):
    known = fit(proportional_book, NONE)
    table = backtest(known, proportional_book, 0)
    assert list(table["year"]) == [str(y) for y in proportional_book.origins]
    np.testing.assert_allclose(table[f"{CHAIN_LADDER}_error"], 0.0, atol=1e-12)
    np.testing.assert_allclose(table[f"{OPEN_COUNT}_error"], 0.0, atol=1e-12)
    totals = summary(table)
    assert totals["years"] == 12
    assert totals[f"{OPEN_COUNT}_mean_abs"] == pytest.approx(0.0, abs=1e-12)
