import numpy as np
import pytest

from ldf.features.simulator import Scenario, simulate_book
from ldf.features.snapshots import account_histories, account_truth, book_triangles, snapshot

SCENARIO = Scenario(name="S0", family="S0", role="qualifying", exposure_error_sd=0.2)


@pytest.fixture(scope="module")
def book():
    return simulate_book(SCENARIO, 21, expected_claims=np.array([0.0, 2.0, 5.0, 25.0, 250.0]))


@pytest.fixture(scope="module")
def snap(book):
    return snapshot(book.events)


def test_book_triangle_cells_equal_the_sum_of_account_histories(book, snap):
    triangles = book_triangles(snap, book.accounts)
    histories = account_histories(snap, book.accounts)

    for book_triangle, account_values in [
        (triangles.incurred, histories.incurred),
        (triangles.open_counts, histories.open),
        (triangles.reported_counts, histories.reported),
    ]:
        observed = book_triangle.observed()
        np.testing.assert_allclose(
            book_triangle.values[observed], account_values.sum(axis=0)[observed]
        )
        assert np.isnan(account_values[:, ~observed]).all()


def test_triangles_are_observed_up_to_the_study_valuation_date(book, snap):
    triangles = book_triangles(snap, book.accounts)

    observed = triangles.incurred.observed()
    expected = np.arange(10)[:, None] + triangles.ages[None, :] / 12 <= 10
    np.testing.assert_array_equal(observed, expected)
    np.testing.assert_array_equal(triangles.origins, np.arange(2016, 2026))
    np.testing.assert_array_equal(triangles.ages, np.arange(12, 121, 12))


def test_book_triangles_reconcile_to_snapshot_totals(book, snap):
    triangles = book_triangles(snap, book.accounts)

    cell = snap[(snap["origin"] == 3) & (snap["age"] == 48)]
    assert triangles.incurred.values[3, 3] == pytest.approx(cell["incurred"].sum())
    assert triangles.reported_counts.values[3, 3] == (cell["status"] != "unreported").sum()
    assert triangles.open_counts.values[3, 3] == (cell["status"] == "open").sum()


def test_reported_counts_never_fall_along_a_row_and_open_never_exceeds_reported(book, snap):
    histories = account_histories(snap, book.accounts, valuation_time=20.0)

    assert (np.diff(histories.reported, axis=2) >= 0).all()
    assert (histories.open <= histories.reported).all()


def test_at_ultimate_open_is_zero_and_incurred_equals_true_ultimates(book):
    last_closure = (book.claims["closure"] - book.claims["origin"]).max()
    ultimate_age = 12 * int(np.ceil(last_closure))
    snap = snapshot(book.events, ages=np.array([12, ultimate_age]))

    triangles = book_triangles(snap, book.accounts, valuation_time=np.inf)

    assert (triangles.open_counts.values[:, -1] == 0).all()
    ultimate_by_origin = book.claims.groupby("origin")["ultimate"].sum().to_numpy()
    np.testing.assert_allclose(triangles.incurred.values[:, -1], ultimate_by_origin)


def test_book_exposure_is_the_sum_of_measured_account_exposures(book, snap):
    triangles = book_triangles(snap, book.accounts)
    histories = account_histories(snap, book.accounts)

    measured = book.accounts.groupby("origin")["measured_exposure"].sum().to_numpy()
    np.testing.assert_allclose(triangles.exposure, measured)
    np.testing.assert_allclose(histories.exposure.sum(axis=0), measured)
    true_exposure = book.accounts["exposure"].to_numpy()
    assert not np.allclose(book.accounts["measured_exposure"].to_numpy(), true_exposure)


def test_latest_rows_are_the_valuation_diagonal_of_each_account_history(book, snap):
    histories = account_histories(snap, book.accounts)

    rows = histories.latest()

    assert len(rows) == 5 * 10
    np.testing.assert_array_equal(rows.age[:10], np.arange(120, 0, -12))
    account, origin_index = 3, 7
    row = account * 10 + origin_index
    age_index = 2
    assert rows.account[row] == account
    assert rows.origin[row] == 2016 + origin_index
    assert rows.incurred[row] == histories.incurred[account, origin_index, age_index]
    assert rows.reported[row] == histories.reported[account, origin_index, age_index]
    assert rows.open[row] == histories.open[account, origin_index, age_index]


def test_account_years_without_claims_appear_with_zero_counts(book, snap):
    rows = account_histories(snap, book.accounts).latest()

    empty = rows.account == 0
    assert empty.sum() == 10
    assert (rows.reported[empty] == 0).all()
    assert (rows.incurred[empty] == 0).all()


def test_truth_aligns_with_latest_rows_and_sums_to_the_claims(book, snap):
    rows = account_histories(snap, book.accounts).latest()

    truth = account_truth(book.claims, book.accounts, SCENARIO.mean_severity)

    np.testing.assert_array_equal(truth.account, rows.account)
    np.testing.assert_array_equal(truth.origin, rows.origin)
    assert truth.ultimate_loss.sum() == pytest.approx(book.claims["ultimate"].sum())
    assert truth.ultimate_count.sum() == len(book.claims)
    cell = 4 * 10 + 6
    in_cell = (book.claims["account"] == 4) & (book.claims["origin"] == 6)
    assert truth.ultimate_count[cell] == in_cell.sum()
    assert truth.expected_ultimate[cell] == pytest.approx(250.0 * SCENARIO.mean_severity)
