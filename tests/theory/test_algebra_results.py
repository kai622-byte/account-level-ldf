import numpy as np
import pytest

from ldf.features.development import calibrate
from ldf.features.estimators import EstimatorSettings, estimate
from ldf.shared import AccountRows, BookTriangles, Triangle
from ldf.shared.worked_examples import three_by_three_book, two_claim_book


def _rows(origin, age, incurred, reported, open_, exposure=None, account=None):
    n = len(origin)
    return AccountRows(
        account=np.zeros(n, dtype=int) if account is None else np.asarray(account),
        origin=np.asarray(origin),
        age=np.asarray(age),
        incurred=np.asarray(incurred, dtype=float),
        reported=np.asarray(reported, dtype=float),
        open=np.asarray(open_, dtype=float),
        exposure=None if exposure is None else np.asarray(exposure, dtype=float),
    )


def _book_with_exposure() -> BookTriangles:
    book = three_by_three_book()
    return BookTriangles(
        book.incurred, book.open_counts, book.reported_counts, np.array([100.0, 100.0, 100.0])
    )


class TestPerDollarOpenRatioRule:
    def setup_method(self):
        self.cal = calibrate(two_claim_book(), tail_incurred=1.25)
        self.true_factor = 400.0 / 300.0

    def test_per_dollar_form_returns_the_true_factor_for_an_all_open_account(self):
        account = _rows([1], [12], [300.0], [1.0], [1.0])
        assert estimate("open-dollar", self.cal, account).loss_factor[0] == pytest.approx(
            self.true_factor
        )
        assert estimate("status", self.cal, account).loss_factor[0] == pytest.approx(
            self.true_factor
        )

    def test_control_per_claim_form_misses_the_true_factor(self):
        account = _rows([1], [12], [300.0], [1.0], [1.0])
        per_claim = estimate("open-ratio", self.cal, account).loss_factor[0]
        assert per_claim != pytest.approx(self.true_factor)

    def test_both_forms_agree_when_incurred_per_claim_equals_the_book(self):
        account = _rows([1], [12], [200.0], [1.0], [1.0])
        assert estimate("open-ratio", self.cal, account).loss_factor[0] == pytest.approx(
            estimate("open-dollar", self.cal, account).loss_factor[0]
        )

    @pytest.mark.parametrize("incurred, open_", [(150.0, 1.0), (900.0, 3.0), (50.0, 2.0)])
    def test_status_factor_excess_is_book_excess_times_open_per_dollar_ratio(self, incurred, open_):
        account = _rows([1], [12], [incurred], [open_ + 1.0], [open_])
        excess = estimate("status", self.cal, account).loss_factor[0] - 1.0
        assert excess == pytest.approx(0.25 * (open_ / incurred) / (1.0 / 400.0))


class TestBookBalance:
    def setup_method(self):
        self.cal = calibrate(_book_with_exposure(), minimum_support=1)
        self.dev = self.cal.development

    def _partition(self):
        origin = np.array([1, 1, 2, 2, 3, 3])
        account = np.array([0, 1, 0, 1, 0, 1])
        exposure = np.array([40.0, 60.0, 25.0, 75.0, 50.0, 50.0])
        incurred = np.array([150.0, 350.0, 100.0, 400.0, 300.0, 250.0])
        reported = np.array([3.0, 5.0, 2.0, 6.0, 4.0, 4.0])
        open_ = np.array([0.0, 3.0, 1.0, 4.0, 1.0, 3.0])
        return origin, account, exposure, incurred, reported, open_

    def test_rows_with_exposure_share_unreported_counts_return_the_column_ultimates(self):
        origin, account, exposure, incurred, reported, open_ = self._partition()
        share = exposure / 100.0
        unreported = share * (self.dev.ultimate_count[origin - 1] - 8.0)
        severity = self.dev.severity[origin - 1]
        d, c, r = self.cal.open_development[0], 0.0, 1.0
        total = (incurred + severity * (d * open_ + c * (reported - open_) + r * unreported)).sum()
        assert total == pytest.approx(self.dev.ultimate_loss.sum())

    def test_credibility_rows_differ_by_the_stated_expression(self):
        origin, account, exposure, incurred, reported, open_ = self._partition()
        rows = _rows(origin, [12] * 6, incurred, reported, open_, exposure, account)
        k = 10.0
        result = estimate("status", self.cal, rows, EstimatorSettings(credibility=k))
        f12 = self.dev.reported_share[0]
        q = self.dev.ultimate_count / 100.0
        prior = q[origin - 1] * exposure
        g = np.empty(2)
        for a in (0, 1):
            mine = account == a
            expected_reported = (prior[mine] * f12).sum()
            z = expected_reported / (expected_reported + k)
            g[a] = z * reported[mine].sum() / expected_reported + (1 - z)
        w = exposure / 100.0
        n_i = self.dev.ultimate_count
        delta = 0.0
        for i in (1, 2, 3):
            cell = origin == i
            delta += self.dev.severity[i - 1] * (
                (1 - f12) * n_i[i - 1] * (w[cell] * (g[account[cell]] - 1)).sum()
                + (8.0 - f12 * n_i[i - 1])
            )
        assert result.loss.sum() - self.dev.ultimate_loss.sum() == pytest.approx(delta)
        assert abs(delta) > 0.1

    def test_control_unreported_counts_from_each_rows_reported_count_break_the_balance(self):
        book = three_by_three_book()
        incurred = book.incurred.values.copy()
        incurred[1, 1] = 900.0
        reported = book.reported_counts.values.copy()
        reported[0, 0], reported[1, 0], reported[2, 0] = 5.0, 7.0, 6.0
        uneven = BookTriangles(
            Triangle(book.origins, book.ages, incurred),
            book.open_counts,
            Triangle(book.origins, book.ages, reported),
        )
        cal = calibrate(uneven, minimum_support=1)
        dev = cal.development
        assert np.ptp(dev.severity) > 0 and np.ptp(reported[:, 0] / dev.ultimate_count) > 0
        f12 = dev.reported_share[0]
        n12 = reported[:, 0]
        o12 = book.open_counts.values[:, 0]
        severity = dev.severity
        d = cal.open_development[0]
        balanced = (incurred[:, 0] + severity * (d * o12 + (dev.ultimate_count - n12))).sum()
        per_row = (incurred[:, 0] + severity * (d * o12 + n12 * (1 - f12) / f12)).sum()
        assert balanced == pytest.approx(dev.ultimate_loss.sum())
        assert per_row != pytest.approx(dev.ultimate_loss.sum())


class TestColumnBalanceCannotSeparateTheSplit:
    settings = [(0.0, 1.0), (0.1, 1.5)]

    def _column_total(self, cal, k, d=None):
        book = cal.book
        dev = cal.development
        rows = ~np.isnan(book.incurred.values[:, k])
        s = dev.severity[rows]
        o = book.open_counts.values[rows, k]
        n = book.reported_counts.values[rows, k]
        d = cal.open_development[k] if d is None else d
        return (
            book.incurred.values[rows, k]
            + s
            * (
                d * o
                + cal.closed_load[k] * (n - o)
                + cal.late_relativity[k] * (dev.ultimate_count[rows] - n)
            )
        ).sum()

    def test_two_settings_reproduce_the_same_column_totals(self):
        for k in range(3):
            totals = [
                self._column_total(
                    calibrate(
                        _book_with_exposure(), closed_load=c, late_relativity=r, minimum_support=1
                    ),
                    k,
                )
                for c, r in self.settings
            ]
            assert totals[0] == pytest.approx(totals[1])

    def test_two_settings_give_different_ultimates_for_an_account_with_no_reported_claims(self):
        account = _rows([3], [12], [0.0], [0.0], [0.0], exposure=[30.0])
        ultimates = [
            estimate(
                "status",
                calibrate(
                    _book_with_exposure(), closed_load=c, late_relativity=r, minimum_support=1
                ),
                account,
            ).loss[0]
            for c, r in self.settings
        ]
        assert ultimates[1] == pytest.approx(1.5 * ultimates[0])

    def test_control_keeping_d_fixed_while_changing_the_split_breaks_the_totals(self):
        base = calibrate(_book_with_exposure(), minimum_support=1)
        shifted = calibrate(
            _book_with_exposure(), closed_load=0.1, late_relativity=1.5, minimum_support=1
        )
        assert self._column_total(shifted, 0, d=base.open_development[0]) != pytest.approx(
            self._column_total(base, 0)
        )
