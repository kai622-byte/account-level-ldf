import numpy as np
import pytest

from ldf.features.development import calibrate
from ldf.features.estimators import ESTIMATORS, EstimatorSettings, estimate
from ldf.features.estimators.status import develop_by_status
from ldf.shared.worked_examples import three_by_three_book, two_claim_book


def test_zero_open_claims_have_no_open_development_and_factor_one_plus_unreported(
    calibration, make_rows
):
    account = make_rows(origin=[3], age=[12], incurred=[1000.0], reported=[10.0], open=[0.0])
    result = estimate("status", calibration, account)
    assert result.open_development[0] == 0.0
    unreported = 110.0 * 10 * 0.2 / 0.8
    assert result.unreported[0] == pytest.approx(unreported)
    assert result.loss_factor[0] == pytest.approx(1 + unreported / 1000.0)


def test_four_more_open_claims_raise_the_ultimate_by_four_times_d_times_severity(
    calibration, make_rows
):
    two = make_rows(origin=[3], age=[12], incurred=[400.0], reported=[8.0], open=[2.0])
    six = make_rows(origin=[3], age=[12], incurred=[400.0], reported=[8.0], open=[6.0])
    low = estimate("status", calibration, two)
    high = estimate("status", calibration, six)
    assert high.loss[0] - low.loss[0] == pytest.approx(4 * 0.75 * 110.0)
    assert high.loss_factor[0] > low.loss_factor[0]


def test_no_reported_claims_with_exposure_gives_positive_ultimates_and_no_factors(
    calibration, make_rows
):
    account = make_rows(
        origin=[3], age=[12], incurred=[0.0], reported=[0.0], open=[0.0], exposure=[20.0]
    )
    for name in ("status", "status-severity", "status-regression", "known-count"):
        result = estimate(name, calibration, account)
        assert result.loss[0] > 0 and result.count[0] > 0
        assert np.isnan(result.loss_factor[0]) and np.isnan(result.count_factor[0])


def test_rows_partitioning_a_column_sum_to_the_book_ultimates():
    cal = calibrate(three_by_three_book(), minimum_support=1)
    dev = cal.development
    origin = np.array([1, 1, 2, 2, 3, 3])
    share = np.array([0.4, 0.6, 0.25, 0.75, 0.5, 0.5])
    incurred = np.array([150.0, 350.0, 100.0, 400.0, 300.0, 250.0])
    reported = np.array([3.0, 5.0, 2.0, 6.0, 4.0, 4.0])
    open_ = np.array([0.0, 3.0, 1.0, 4.0, 1.0, 3.0])
    k = 0
    unreported = share * (dev.ultimate_count[origin - 1] - np.array([8.0, 8.0, 8.0, 8.0, 8.0, 8.0]))
    severity = dev.severity[origin - 1]
    loss = develop_by_status(
        incurred,
        open_,
        reported - open_,
        severity,
        cal.open_development[k],
        cal.closed_load[k],
        cal.late_relativity[k],
        unreported,
    )
    assert loss.sum() == pytest.approx(dev.ultimate_loss.sum())


def test_known_count_equals_status_when_open_share_matches_the_book(calibration, make_rows):
    account = make_rows(origin=[3], age=[12], incurred=[500.0], reported=[6.0], open=[3.0])
    assert calibration.open_share[0] == 0.5
    status = estimate("status", calibration, account)
    known = estimate("known-count", calibration, account)
    assert known.loss[0] == pytest.approx(status.loss[0])
    skewed = make_rows(origin=[3], age=[12], incurred=[500.0], reported=[6.0], open=[0.0])
    gap = (
        estimate("status", calibration, skewed).loss[0]
        - estimate("known-count", calibration, skewed).loss[0]
    )
    assert gap == pytest.approx(-0.75 * 110.0 * 3)


def test_two_claim_example_separates_per_dollar_from_per_claim(make_rows):
    cal = calibrate(two_claim_book(), tail_incurred=1.25)
    all_open = make_rows(origin=[1], age=[12], incurred=[300.0], reported=[1.0], open=[1.0])
    assert estimate("open-dollar", cal, all_open).loss_factor[0] == pytest.approx(4 / 3)
    assert estimate("open-ratio", cal, all_open).loss_factor[0] == pytest.approx(1.5)
    book_like = make_rows(origin=[1], age=[12], incurred=[200.0], reported=[1.0], open=[1.0])
    assert estimate("open-dollar", cal, book_like).loss_factor[0] == pytest.approx(1.5)
    assert estimate("open-ratio", cal, book_like).loss_factor[0] == pytest.approx(1.5)


def test_negative_ultimate_is_floored_at_zero_and_flagged(make_rows):
    cal = calibrate(three_by_three_book(), closed_load=2.0, minimum_support=1)
    assert cal.open_development[1] == pytest.approx(-7.0)
    account = make_rows(origin=[2], age=[24], incurred=[50.0], reported=[1.0], open=[1.0])
    result = estimate("status", cal, account)
    assert result.loss[0] == 0.0
    assert result.floored[0]
    assert any("floored" in w for w in result.warnings)


@pytest.fixture
def edge_rows(make_rows):
    return make_rows(
        account=[0, 0, 1, 1, 2],
        origin=[3, 2, 3, 1, 3],
        age=[12, 24, 12, 48, 12],
        incurred=[0.0, 0.0, 500.0, 900.0, 120.0],
        reported=[0.0, 3.0, 4.0, 10.0, 2.0],
        open=[0.0, 3.0, 4.0, 0.0, 0.0],
        exposure=[10.0, 10.0, 20.0, 20.0, 5.0],
    )


@pytest.mark.parametrize("name", sorted(ESTIMATORS))
def test_every_entry_returns_finite_numbers_on_edge_rows(name, calibration, edge_rows):
    if ESTIMATORS[name].needs_claim_parameters:
        pytest.skip("ceiling estimators read claim-level truth")
    result = estimate(name, calibration, edge_rows)
    assert np.all(np.isfinite(result.loss)) and np.all(np.isfinite(result.count))
    total = result.reported + result.development
    np.testing.assert_allclose(np.where(result.floored, result.loss, total), result.loss)
    if result.split == "status":
        parts = result.open_development + result.closed_development + result.unreported
        np.testing.assert_allclose(parts, result.development)


def test_age_above_the_last_triangle_age_uses_last_age_values_and_warns(calibration, edge_rows):
    result = estimate("status", calibration, edge_rows)
    assert any("48" in w and "last" in w for w in result.warnings)


def test_settings_reach_the_estimators(calibration, two_rows):
    loose = estimate("status", calibration, two_rows, EstimatorSettings(credibility=1e-9))
    tight = estimate("status", calibration, two_rows, EstimatorSettings(credibility=1e9))
    assert loose.unreported_count[1] == pytest.approx(7 / 6.4 * 3 * 0.2, rel=1e-6)
    assert tight.unreported_count[1] == pytest.approx(0.6, rel=1e-6)


def _exact_step_book():
    from ldf.shared import BookTriangles, Triangle

    open_12 = np.array([4.0, 6.0, 3.0, 5.0, 7.0, 5.0])
    closed_12 = np.array([4.0, 3.0, 6.0, 2.0, 5.0, 5.0])
    new = np.array([2.0, 1.0, 3.0, 4.0, 1.0])
    reported_24 = open_12[:5] + closed_12[:5] + new
    step = 0.8 * open_12[:5] + 0.05 * closed_12[:5] + 0.9 * new
    incurred_24 = 100.0 * reported_24
    incurred_12 = np.append(incurred_24 - 110.0 * step, 600.0)
    open_24 = 0.5 * open_12[:5] + 0.1 * closed_12[:5] + 0.6 * new
    nan = np.full(1, np.nan)
    origins = np.arange(1, 7)
    ages = np.array([12, 24])
    return BookTriangles(
        Triangle(origins, ages, np.column_stack((incurred_12, np.append(incurred_24, nan)))),
        Triangle(origins, ages, np.column_stack((open_12, np.append(open_24, nan)))),
        Triangle(
            origins,
            ages,
            np.column_stack((open_12 + closed_12, np.append(reported_24, nan))),
        ),
    )


def test_status_regression_recovers_exact_steps_and_chains_them_to_ultimate():
    from ldf.features.estimators import fit_regression

    cal = calibrate(_exact_step_book(), tail_incurred=1.1, minimum_support=1)
    np.testing.assert_allclose(cal.development.severity[:5], 110.0)
    d_24 = 560.0 / (110.0 * 21.1)
    assert cal.open_development[1] == pytest.approx(d_24)
    params = fit_regression(cal, minimum_years=5)
    assert params.first_balance_age == 1
    assert params.open_development[0] == pytest.approx(0.8 + 0.5 * d_24)
    assert params.closed_load[0] == pytest.approx(0.05 + 0.1 * d_24)
    assert params.late_relativity[0] == pytest.approx(0.9 + 0.6 * d_24)
    assert params.open_development[1] == pytest.approx(d_24)


def test_status_regression_falls_back_to_the_balance_when_too_few_years():
    from ldf.features.estimators import fit_regression

    cal = calibrate(_exact_step_book(), tail_incurred=1.1, minimum_support=1)
    params = fit_regression(cal, minimum_years=6)
    assert params.first_balance_age == 0
    np.testing.assert_allclose(params.open_development, cal.open_development)


def _ceiling_inputs(rows):
    from ldf.features.estimators import AccountTruth, CeilingInputs

    n = len(rows.incurred)
    ages = np.array([12, 24, 36])
    return CeilingInputs(
        ages=ages,
        severity=100.0,
        reported_share=np.array([0.8, 0.95, 1.0]),
        open_development=np.array([0.5, 0.3, 0.1]),
        closed_development=np.array([0.02, 0.01, 0.0]),
        unreported_severity=np.array([1.2, 1.1, 1.0]),
        reserve_band_incurred=np.array([[40.0, 100.0, 300.0]] * 3),
        reserve_band_ultimate=np.array([[80.0, 300.0, 900.0]] * 3),
        expected_count=np.full(n, 10.0),
        account=AccountTruth(
            severity=np.full(n, 120.0),
            reported_share=np.full(n, 0.9),
            open_development=np.full(n, 0.4),
            closed_development=np.zeros(n),
            unreported_severity=np.ones(n),
        ),
        open_claim_row=np.array([0, 0]),
        open_claim_incurred=np.array([70.0, 400.0]),
    )


def test_ceiling_estimators_refuse_to_run_without_claim_level_parameters(calibration, make_rows):
    from ldf.features.estimators import EstimatorInputError

    account = make_rows(origin=[3], age=[12], incurred=[400.0], reported=[5.0], open=[2.0])
    for name in ("oracle-status-book", "oracle-status-account", "oracle-case"):
        with pytest.raises(EstimatorInputError, match="claim-level"):
            estimate(name, calibration, account)


def test_ceiling_estimators_apply_true_parameters(calibration, make_rows):
    account = make_rows(origin=[3], age=[12], incurred=[400.0], reported=[5.0], open=[2.0])
    inputs = _ceiling_inputs(account)
    book = estimate("oracle-status-book", calibration, account, claim_parameters=inputs)
    assert book.loss[0] == pytest.approx(400 + 100 * (0.5 * 2 + 0.02 * 3 + 1.2 * 10 * 0.2))
    own = estimate("oracle-status-account", calibration, account, claim_parameters=inputs)
    assert own.loss[0] == pytest.approx(400 + 120 * (0.4 * 2 + 1.0 * 10 * 0.1))
    case = estimate("oracle-case", calibration, account, claim_parameters=inputs)
    closed_and_unreported = 100 * (0.02 * 3 + 1.2 * 10 * 0.2)
    interpolated = 80 + (70 - 40) * (300 - 80) / (100 - 40)
    extended = 900 + (400 - 300) * (900 - 300) / (300 - 100)
    open_part = interpolated - 70 + extended - 400
    assert case.loss[0] == pytest.approx(400 + open_part + closed_and_unreported)


def test_intermediate_age_preserves_loss_share_with_variable_late_relativity(make_rows):
    # F is 0.8 and 1.0, so 4x and 20x imply 80% and 0% unreported loss.
    cal = calibrate(three_by_three_book(), late_relativity=[4.0, 20.0, 1.0])
    account = make_rows(origin=[3], age=[18], incurred=[400], reported=[8], open=[1])
    result = estimate("status", cal, account)
    assert result.unreported[0] == pytest.approx(0.4 * 110 * result.count[0])
