import numpy as np
import pytest
from simulated import (
    CLAIMS_PER_YEAR,
    account_years,
    calibrated_development,
    claim_parameters,
    correlation_and_se,
    large_book,
    mean_and_se,
    slope_and_se,
)

pytestmark = pytest.mark.slow
Z = 3.0
ACCOUNTS = 4000


def at_age_12(name, seed, accounts=ACCOUNTS):
    cells = account_years(name, accounts, seed)
    return cells[cells["age"] == 12]


def status_with_true_parameters(name, cells, k=0):
    p = claim_parameters(name)
    unreported = CLAIMS_PER_YEAR * (1 - p.reported_share[k])
    return cells["incurred"] + p.severity * (
        p.open_development[k] * cells["open"]
        + p.closed_development[k] * cells["closed"]
        + p.unreported_severity[k] * unreported
    )


class TestIndependentPoissonClasses:
    def test_open_closed_and_unreported_counts_are_uncorrelated_with_variance_equal_mean(self):
        cells = at_age_12("T0", 101)
        pairs = [("open", "closed"), ("open", "unreported"), ("closed", "unreported")]
        for x, y in pairs:
            r, se = correlation_and_se(cells[x], cells[y])
            assert se <= 0.01
            assert abs(r) <= Z * se, (x, y, r, se)
        for column in ("open", "closed", "unreported"):
            values = cells[column]
            mean = values.mean()
            se = np.sqrt((2 + 1 / mean) / len(values))
            assert se <= 0.02
            assert abs(values.var() / mean - 1) <= Z * se, (column, values.var() / mean)

    def test_control_random_frequency_correlates_reported_and_unreported(self):
        cells = at_age_12("S1-high", 102)
        r, se = correlation_and_se(cells["reported"], cells["unreported"])
        assert se <= 0.01
        assert r > Z * se


class TestExpectedUltimateGivenCounts:
    def test_status_with_true_parameters_is_unbiased_in_every_open_count_stratum(self):
        cells = at_age_12("T0", 103)
        error = (cells["ultimate"] - status_with_true_parameters("T0", cells)) / (
            claim_parameters("T0").severity
        )
        strata = np.minimum(cells["open"], 7)
        for stratum in range(8):
            mean, se = mean_and_se(error[strata == stratum])
            assert se <= 0.3
            assert abs(mean) <= Z * se, (stratum, mean, se)
        slope, se = slope_and_se(cells["open"], error)
        assert se <= 0.02
        assert abs(slope) <= Z * se

    def test_control_closure_lag_makes_the_error_rise_with_open_claims(self):
        cells = at_age_12("S3b-high", 104)
        error = status_with_true_parameters("S3b-high", cells) - cells["ultimate"]
        slope, se = slope_and_se(cells["open"], error / claim_parameters("S3b-high").severity)
        assert se <= 0.02
        assert slope > Z * se


def _book_factor_bias(cells, with_open_closed_gap: bool):
    p = claim_parameters("S0")
    k = 0
    s = p.severity
    f, share, book_open = p.incurred_factor[k], p.reported_share[k], p.open_share[k]
    gap = (f - 1) * (p.open_incurred[k] - p.closed_incurred[k]) * s if with_open_closed_gap else 0.0
    kappa = (p.open_development[k] - p.closed_development[k]) * s - gap
    n = cells["reported"]
    o = cells["open"] / n
    expected_reported = CLAIMS_PER_YEAR * share
    predicted = kappa * (book_open - o) + p.unreported_severity[k] * s * (1 - share) / share * (
        1 - expected_reported / n
    )
    observed = (f * cells["incurred"] - cells["ultimate"]) / n
    return observed, predicted, np.digitize(o, [0.2, 0.4, 0.6, 0.8])


P3_SEEDS = (13, 14, 15, 16, 17)


def _p3_cells():
    import pandas as pd

    cells = pd.concat([at_age_12("S0", seed) for seed in P3_SEEDS], ignore_index=True)
    return cells[cells["reported"] > 0]


class TestBookFactorBias:
    def test_mean_error_by_open_share_matches_the_bias_expression(self):
        observed, predicted, strata = _book_factor_bias(_p3_cells(), with_open_closed_gap=True)
        for stratum in range(5):
            mine = strata == stratum
            mean, se = mean_and_se(observed[mine])
            assert se <= 0.02
            assert abs(mean - predicted[mine].mean()) <= Z * se, (stratum, mean, se)

    def test_control_expression_without_the_open_closed_incurred_gap_misses(self):
        observed, predicted, strata = _book_factor_bias(_p3_cells(), with_open_closed_gap=False)
        misses = []
        for stratum in range(5):
            mine = strata == stratum
            mean, se = mean_and_se(observed[mine])
            misses.append(abs(mean - predicted[mine].mean()) / se)
        assert max(misses) > Z


class TestUnreportedCounts:
    def test_known_frequency_unreported_count_is_flat_in_the_reported_count(self):
        cells = at_age_12("T0", 105)
        slope, se = slope_and_se(cells["reported"], cells["unreported"])
        assert se <= 0.005
        assert abs(slope) <= Z * se

    def _five_year_accounts(self):
        cells = account_years("S1-high", ACCOUNTS, 106)
        latest = cells[(cells["age"] == 12 * (10 - cells["origin"])) & (cells["origin"] >= 5)]
        p = claim_parameters("S1-high")
        share = p.reported_share[np.searchsorted(p.ages, latest["age"])]
        latest = latest.assign(
            expected_reported=CLAIMS_PER_YEAR * share,
            expected_unreported=CLAIMS_PER_YEAR * (1 - share),
        )
        return latest.groupby("account")[
            ["reported", "unreported", "expected_reported", "expected_unreported"]
        ].sum()

    def test_random_frequency_follows_the_credibility_formula(self):
        accounts = self._five_year_accounts()
        k = 1 / 0.6**2
        a = accounts["expected_reported"]
        z = a / (a + k)
        relativity = z * accounts["reported"] / a + (1 - z)
        difference = accounts["unreported"] - relativity * accounts["expected_unreported"]
        tercile = np.digitize(
            accounts["reported"], np.quantile(accounts["reported"], [1 / 3, 2 / 3])
        )
        for t in range(3):
            mean, se = mean_and_se(difference[tercile == t])
            assert se <= 0.07
            assert abs(mean) <= Z * se, (t, mean, se)

    def test_control_flat_exposure_count_misses_under_random_frequency(self):
        accounts = self._five_year_accounts()
        difference = accounts["unreported"] - accounts["expected_unreported"]
        tercile = np.digitize(
            accounts["reported"], np.quantile(accounts["reported"], [1 / 3, 2 / 3])
        )
        low, low_se = mean_and_se(difference[tercile == 0])
        high, high_se = mean_and_se(difference[tercile == 2])
        assert low < -Z * low_se and high > Z * high_se


def _cross_term(name, seed, ultimate_column):
    p = claim_parameters(name)
    cells = at_age_12(name, seed)
    oracle = status_with_true_parameters(name, cells)
    book = p.incurred_factor[0] * cells["incurred"]
    if ultimate_column == "ultimate":
        target = cells["ultimate"]
    else:
        target = cells["expected_reported"] + p.severity * p.unreported_severity[0] * (
            CLAIMS_PER_YEAR * (1 - p.reported_share[0])
        )
    return mean_and_se((book - oracle) * (oracle - target) / p.severity**2)


class TestSquaredErrorDecomposition:
    def test_book_factor_minus_status_is_orthogonal_to_status_error(self):
        mean, se = _cross_term("T0", 107, "ultimate")
        assert se <= 0.08
        assert abs(mean) <= Z * se

    def test_control_cross_term_is_not_zero_when_development_scales_with_incurred(self):
        mean, se = _cross_term("S0", 108, "conditional")
        assert se <= 0.25
        assert abs(mean) > Z * se


@pytest.mark.parametrize("name", ["S8-high", "S7-high"])
class TestCalibrationLimitWithWrongAssumptions:
    tolerance = 0.02

    def test_calibrated_d_matches_the_limit_expression(self, name):
        book, q = large_book(name, 40.0, 109)
        cal = calibrated_development(book, q)
        for k in range(4):
            share, open_share = q.reported_share[k], q.open_share[k]
            limit = (
                q.open_development[k]
                + q.closed_development[k] * (1 - open_share) / open_share
                + (q.unreported_severity[k] - 1) * (1 - share) / (share * open_share)
            )
            assert abs(cal.open_development[k] - limit) <= self.tolerance, (k, limit)

    def test_control_calibrated_d_misses_the_true_d(self, name):
        book, q = large_book(name, 40.0, 109)
        cal = calibrated_development(book, q)
        for k in range(4):
            assert abs(cal.open_development[k] - q.open_development[k]) > 2.5 * self.tolerance
