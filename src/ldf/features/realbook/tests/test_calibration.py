import numpy as np
import pytest

from ldf.features.paper import LEVELS, REPORTED, WORKED_AGES
from ldf.features.realbook import fit
from ldf.features.realbook.calibration import by_age, by_year, split_sensitivity, tail_sensitivity
from ldf.features.realbook.tails import NONE
from ldf.features.realbook.worked import real_account, worked


def test_by_age_lists_the_calibration_and_ends_with_the_tail(proportional_book, patterns):
    table = by_age(fit(proportional_book, NONE))
    incurred, reported = patterns["incurred"], patterns["reported"]
    assert list(table["age"]) == [str(12 * k) for k in range(1, 11)]
    np.testing.assert_allclose(table["age_to_age"], np.r_[incurred[1:] / incurred[:-1], 1.0])
    np.testing.assert_allclose(table["reported_share"], reported / reported[-1])
    np.testing.assert_allclose(table["open_share"], patterns["open"] / reported)
    assert table["support"].iloc[0] == pytest.approx(patterns["open"][0] * patterns["level"].sum())


def test_loss_per_count_is_the_ultimate_over_the_ultimate_count(proportional_book, patterns):
    table = by_year(fit(proportional_book, NONE))
    np.testing.assert_allclose(
        table["severity"], patterns["incurred"][-1] / patterns["reported"][-1]
    )
    assert list(table["age"])[-3:] == ["36", "24", "12"]


def test_the_first_split_row_is_the_base_calibration(uneven_book):
    table = split_sensitivity(uneven_book)
    base = fit(uneven_book).calibration.open_development
    assert table.loc[0, "d_12"] == pytest.approx(base[0])
    assert table.loc[0, "limit_12"] == pytest.approx(base[0])


def test_a_higher_late_relativity_or_closed_load_lowers_development_per_open_claim(uneven_book):
    d = split_sensitivity(uneven_book).set_index(["closed", "late"])
    assert d.loc[(0.0, 2.0), "d_12"] < d.loc[(0.0, 1.5), "d_12"] < d.loc[(0.0, 1.0), "d_12"]
    assert d.loc[(0.1, 1.0), "d_12"] < d.loc[(0.05, 1.0), "d_12"] < d.loc[(0.0, 1.0), "d_12"]
    assert d.loc[(0.0, 2.0), "d_12"] == pytest.approx(d.loc[(0.0, 2.0), "limit_12"], abs=0.05)


def test_tail_sensitivity_orders_the_three_rules(uneven_book):
    table = tail_sensitivity(uneven_book)
    assert table["tail_incurred"].iloc[0] == 1.0
    assert table["tail_incurred"].is_monotonic_increasing
    assert table["share_12"].is_monotonic_decreasing


def test_the_worked_account_takes_the_books_incurred_per_reported_claim(
    proportional_book, patterns
):
    rows = real_account(fit(proportional_book, NONE))
    per_claim = (patterns["incurred"] / patterns["reported"])[: len(WORKED_AGES)]
    assert list(rows.origin) == [2025, 2024, 2023, 2022, 2021]
    assert list(rows.age) == list(WORKED_AGES)
    np.testing.assert_allclose(rows.incurred, np.asarray(REPORTED) * per_claim)
    assert rows.exposure is None


def test_the_worked_account_levels_scale_incurred_and_leave_the_development_alone(uneven_book):
    results = worked(fit(uneven_book))
    development = {
        name: r.totals["ultimate loss"] - r.totals["reported incurred"]
        for name, r in results.items()
    }
    incurred = {name: r.totals["reported incurred"] for name, r in results.items()}
    for name, multiple in LEVELS:
        assert incurred[name] == pytest.approx(multiple * incurred["typical"])
        assert development[name] == pytest.approx(development["typical"])
