import numpy as np
import pandas as pd
import pytest

from ldf.features.paper.closed_form import (
    Moments,
    account_years,
    batch_moments,
    class_moments,
    pooled,
    predicted_weight,
    simulated,
)


def tiny_book() -> tuple[pd.DataFrame, pd.DataFrame]:
    claims = pd.DataFrame({"claim": [0, 1, 2, 3, 4], "ultimate": [4.0, 8.0, 1.0, 3.0, 4.0]})
    snapshots = pd.DataFrame(
        {
            "claim": [0, 1, 2, 3, 4],
            "age": [12] * 5,
            "status": pd.Categorical(
                ["open", "open", "closed", "closed", "unreported"],
                categories=["unreported", "open", "closed"],
            ),
            "incurred": [3.0, 5.0, 1.0, 3.0, 0.0],
        }
    )
    return snapshots, claims


def moments(**changes) -> Moments:
    one = np.array([1.0])
    values = dict(
        ages=np.array([12]),
        severity=1.0,
        reported_share=0.8 * one,
        open_share=0.5 * one,
        factor=1.5 * one,
        open_incurred=1.2 * one,
        closed_incurred=0.6 * one,
        open_development=0.5 * one,
        closed_development=0.0 * one,
        unreported_severity=1.0 * one,
        open_incurred_variance=2.0 * one,
        closed_incurred_variance=1.0 * one,
        open_development_variance=1.5 * one,
        closed_development_variance=0.0 * one,
        unreported_second_moment=4.0 * one,
        open_covariance=0.0 * one,
        closed_covariance=0.0 * one,
    )
    return Moments(**(values | changes))


def test_class_moments_of_a_five_claim_book():
    m = class_moments(*tiny_book())
    assert m.severity == 4.0
    assert m.reported_share[0] == 0.8 and m.open_share[0] == 0.5
    assert m.open_incurred[0] == 4.0 and m.closed_incurred[0] == 2.0
    assert m.open_incurred_variance[0] == 1.0 and m.closed_incurred_variance[0] == 1.0
    assert m.open_development[0] == 0.5 and m.closed_development[0] == 0.0
    assert m.open_development_variance[0] == 1.0
    assert m.open_covariance[0] == 1.0
    assert m.unreported_severity[0] == 1.0 and m.unreported_second_moment[0] == 16.0
    assert m.factor[0] == pytest.approx(20.0 / 12.0)


def test_the_measured_factor_satisfies_the_book_balance():
    m = class_moments(*tiny_book())
    s, share, o = m.severity, m.reported_share[0], m.open_share[0]
    known = o * m.open_development[0] + (1 - o) * m.closed_development[0]
    left = (m.factor[0] - 1) * (o * m.open_incurred[0] + (1 - o) * m.closed_incurred[0])
    assert left == pytest.approx(known * s + m.unreported_load[0])
    assert m.unreported_load[0] == pytest.approx(m.unreported_severity[0] * s * (1 - share) / share)


def test_squared_difference_is_the_sum_of_its_three_terms():
    m = moments()
    kappa = 0.5 - 0.5 * 0.6
    assert m.kappa[0] == pytest.approx(kappa)
    assert m.incurred_term[0] == pytest.approx(0.25 * 1.5)
    assert m.open_share_term[0] == pytest.approx(kappa**2 * 0.25)
    assert m.count_term[0] == pytest.approx(0.25**2)
    assert m.difference[0] == pytest.approx(0.375 + kappa**2 * 0.25 + 0.0625)


def test_book_factor_error_adds_the_difference_and_subtracts_twice_the_covariance_term():
    m = moments(open_covariance=np.array([0.4]))
    assert m.cross[0] == pytest.approx(0.5 * 0.5 * 0.4)
    assert m.status[0] == pytest.approx(0.5 * 1.5 + 0.25 * 4.0)
    assert m.book[0] == pytest.approx(m.status[0] + m.difference[0] - 2 * m.cross[0])
    assert m.weight[0] == pytest.approx(1 - m.cross[0] / m.difference[0])


def test_without_severity_dispersion_the_weight_does_not_depend_on_account_size():
    m = moments(open_covariance=np.array([0.4]))
    small, large = predicted_weight(m, 2.0, 0.0), predicted_weight(m, 250.0, 0.0)
    assert small == pytest.approx(m.weight[0])
    assert large == pytest.approx(small)


def test_with_severity_dispersion_the_weight_falls_with_account_size_toward_the_book_factor():
    m = moments()
    weights = [predicted_weight(m, band, 0.25) for band in (2.0, 10.0, 50.0, 250.0, 1e6)]
    assert all(a > b for a, b in zip(weights, weights[1:], strict=False))
    assert weights[0] < 1.0
    assert weights[-1] < 0.01


def test_the_weight_has_the_credibility_form():
    m = moments()
    variance, band = 0.25, 25.0
    n = band * m.reported_share[0]
    excess = m.factor[0] - 1
    second = 0.5 * (2.0 + 1.2**2) + 0.5 * (1.0 + 0.6**2)
    mean = 0.5 * 1.2 + 0.5 * 0.6
    known = excess * (0.5 * 0.5 * 1.2)
    k = m.difference[0] / (variance * excess**2 * mean**2) + second / mean**2
    k0 = known / (excess**2 * mean**2)
    assert 1 - predicted_weight(m, band, variance) == pytest.approx((n + k0) / (n + k))


@pytest.mark.slow
def test_the_closed_form_matches_simulated_account_years_under_the_theory_scenario():
    batches = batch_moments("T0", batches=4, scale=3.0)
    centre = pooled(batches)
    sample = simulated(account_years("T0", centre, accounts=4000, chunks=1))
    first = sample[sample["age"] == 12].iloc[0]
    n = 10.0 * centre.reported_share[0] / centre.severity**2
    assert first["difference_se"] <= 0.6
    assert abs(first["difference"] - centre.difference[0] * n) <= 4 * first["difference_se"]
    assert abs(first["cross"]) <= 4 * first["cross_se"]
    without_incurred = (centre.open_share_term[0] + centre.count_term[0]) * n
    assert first["difference"] - without_incurred > 4 * first["difference_se"]
