import numpy as np
import pytest

from ldf.features.development import BookInputError, calibrate
from ldf.shared import BookTriangles, Triangle
from ldf.shared.worked_examples import three_by_three_book


def _column_estimates(cal, k):
    book = cal.book
    dev = cal.development
    rows = ~np.isnan(book.incurred.values[:, k])
    s = dev.severity[rows]
    incurred = book.incurred.values[rows, k]
    open_ = book.open_counts.values[rows, k]
    reported = book.reported_counts.values[rows, k]
    unreported = dev.ultimate_count[rows] - reported
    return (
        incurred
        + cal.open_development[k] * s * open_
        + cal.closed_load[k] * s * (reported - open_)
        + cal.late_relativity[k] * s * unreported
    ), dev.ultimate_loss[rows]


def test_worked_example_reproduces_its_development_per_open_claim():
    cal = calibrate(three_by_three_book(), minimum_support=1)
    np.testing.assert_allclose(cal.open_development, [0.75, 1.0, 0.0])
    np.testing.assert_allclose(cal.support, [12, 4, 1])
    np.testing.assert_allclose(cal.diagonal_difference, [0.0, 100.0, 0.0])
    np.testing.assert_allclose(cal.open_share, [0.5, 0.2, 0.1])


@pytest.mark.parametrize("c, r", [(0.0, 1.0), (0.1, 1.0), (0.0, 1.4), (0.05, 0.8)])
def test_every_column_reproduces_the_book_chain_ladder_total(c, r):
    cal = calibrate(three_by_three_book(), closed_load=c, late_relativity=r, minimum_support=1)
    for k in range(3):
        estimates, ultimates = _column_estimates(cal, k)
        assert estimates.sum() == pytest.approx(ultimates.sum(), rel=1e-12)


def test_late_relativity_large_enough_to_make_d_negative_keeps_it_and_warns():
    cal = calibrate(three_by_three_book(), late_relativity=4.0, minimum_support=1)
    assert cal.open_development[0] < 0
    assert cal.open_development[0] == pytest.approx((930 - 3 * 2 * 310) / 1240)
    assert any("negative" in w and "12" in w for w in cal.warnings)


def test_late_relativity_implying_more_unreported_loss_than_ultimate_is_rejected():
    with pytest.raises(BookInputError, match="age 12"):
        calibrate(three_by_three_book(), late_relativity=5.5, minimum_support=1)


def test_unreported_loss_share_rising_with_age_is_rejected():
    with pytest.raises(BookInputError, match="rises"):
        calibrate(
            _book_with_late_reports(), late_relativity=np.array([0.2, 3.0, 1.0]), minimum_support=1
        )


def _book_with_late_reports() -> BookTriangles:
    book = three_by_three_book()
    reported = book.reported_counts.values.copy()
    reported[0] = [6.0, 8.0, 10.0]
    reported[1] = [6.0, 8.0, np.nan]
    reported[2] = [6.0, np.nan, np.nan]
    return BookTriangles(
        book.incurred, book.open_counts, Triangle(book.origins, book.ages, reported)
    )


def test_age_with_zero_book_open_claims_pools_with_earlier_age_and_reports_residual():
    book = three_by_three_book()
    open_values = book.open_counts.values.copy()
    open_values[0, 2] = 0.0
    zeroed = BookTriangles(
        book.incurred, Triangle(book.origins, book.ages, open_values), book.reported_counts
    )
    cal = calibrate(zeroed, tail_incurred=1.05, minimum_support=1)
    assert list(cal.pooled) == [False, False, True]
    assert cal.pool_start[2] == 1
    assert cal.open_development[1] == pytest.approx(500.0 / 420.0)
    assert cal.open_development[2] == cal.open_development[1]
    assert list(cal.unallocated) == [False, False, True]
    assert cal.residual[2] == pytest.approx(50.0)
    assert cal.residual[1] == pytest.approx(0.0, abs=1e-9)
    assert any("36" in w and "pooled" in w for w in cal.warnings)


def test_age_with_fewer_than_minimum_open_claims_pools_and_is_flagged():
    cal = calibrate(three_by_three_book(), minimum_support=10)
    assert list(cal.pooled) == [False, True, True]
    assert list(cal.pool_start) == [0, 0, 0]
    np.testing.assert_allclose(cal.pooled_support, [12, 16, 17])
    assert cal.open_development[0] == pytest.approx(0.75)
    assert cal.open_development[1] == pytest.approx(1330.0 / 1640.0)
    assert cal.open_development[2] == pytest.approx(1330.0 / 1740.0)
    assert cal.residual[0] == pytest.approx(0.0, abs=1e-9)
    assert not cal.unallocated.any()


def test_tail_factor_raises_d_at_every_age():
    plain = calibrate(three_by_three_book(), minimum_support=1)
    tailed = calibrate(three_by_three_book(), tail_incurred=1.1, minimum_support=1)
    assert np.all(tailed.open_development > plain.open_development)
    estimates, ultimates = _column_estimates(tailed, 2)
    assert estimates.sum() == pytest.approx(ultimates.sum())


def test_reported_counts_implying_more_than_all_claims_reported_name_the_counts():
    book = three_by_three_book()
    reported = book.reported_counts.values.copy()
    reported[0, 2] = 9.0
    falling = BookTriangles(
        book.incurred, book.open_counts, Triangle(book.origins, book.ages, reported)
    )
    with pytest.raises(BookInputError, match="reported counts"):
        calibrate(falling, minimum_support=1)
