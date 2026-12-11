import numpy as np
import pandas as pd
import pytest
from scipy import stats

from ldf.features.simulator import (
    SCENARIOS,
    AccountRelativities,
    default_expected_claims,
    simulate_book,
)
from ldf.features.snapshots import measure_claim_parameters, snapshot

S0_TARGET_AGES = np.array([12, 24, 36, 48, 60])
S0_REPORTED = np.array([0.85, 0.95, 0.98, 0.99, 0.995])
S0_OPEN = np.array([0.45, 0.30, 0.18, 0.10, 0.06])
S0_FACTOR = np.array([1.60, 1.25, 1.12, 1.06, 1.03])


def test_registry_holds_the_scored_runs_with_their_roles():
    scored = [s for s in SCENARIOS.values() if s.role != "theory"]
    qualifying = {s.family for s in scored if s.role == "qualifying"}
    two_strength = {"S1", "S2", "S7", "S8", "S3a", "S3b", "S11"}

    assert len(scored) == 27
    assert qualifying == {"S0", "S14", "S13", "S1", "S2", "S7", "S8"}
    for family in two_strength:
        assert {s.strength for s in scored if s.family == family} == {"low", "high"}
    assert sum(s.role == "sensitivity" for s in scored) == 3
    assert [s.name for s in SCENARIOS.values() if s.role == "theory"] == ["T0"]
    assert sum(default_expected_claims(SCENARIOS["S0"])) == 1675


def test_large_s0_book_meets_the_s0_targets():
    scenario = SCENARIOS["S0"]
    # About one million claims: over eight books of 1.7 million the factor excess varied with a
    # standard deviation of at most 1.2% by age, so sampling error here stays near 1.5%.
    book = simulate_book(scenario, 1, exposure_scale=60)

    p = measure_claim_parameters(snapshot(book.events, S0_TARGET_AGES), book.claims)

    np.testing.assert_array_less(np.abs(p.reported_share - S0_REPORTED), 0.03)
    np.testing.assert_array_less(np.abs(p.open_share - S0_OPEN), 0.03)
    excess_error = (p.incurred_factor - 1) / (S0_FACTOR - 1) - 1
    np.testing.assert_array_less(np.abs(excess_error), 0.10)


def test_s0_settlement_delay_rises_with_claim_size():
    book = simulate_book(SCENARIOS["S0"], 2, expected_claims=np.full(10, 500.0))
    paid = book.claims[~book.claims["without_payment"]]
    delay = paid["settlement"] - paid["report"]

    correlation = stats.spearmanr(paid["ultimate"], delay).statistic

    assert correlation > 5 / np.sqrt(len(paid))
    quartile = pd.qcut(paid["ultimate"], 4, labels=False)
    assert (np.diff(delay.groupby(quartile).mean().to_numpy()) > 0).all()


def test_reopening_probability_zero_gives_no_reopening():
    book = simulate_book(SCENARIOS["S0"], 3, expected_claims=np.full(10, 200.0))

    assert not (book.events["event"] == "reopen").any()
    assert not book.claims["reopened"].any()


@pytest.mark.parametrize("name", ["S8-low", "S8-high"])
def test_reopened_share_of_paid_claims_matches_the_reopening_probability(name):
    scenario = SCENARIOS[name]
    book = simulate_book(scenario, 4, expected_claims=np.full(10, 500.0))
    paid = book.claims[~book.claims["without_payment"]]
    p = scenario.reopen_probability

    share = paid["reopened"].mean()

    assert abs(share - p) < 4 * np.sqrt(p * (1 - p) / len(paid))
    reopen_events = book.events.loc[book.events["event"] == "reopen", "claim"]
    assert set(reopen_events) == set(paid.loc[paid["reopened"], "claim"])


def test_slow_closing_account_closes_later_with_the_same_incurred_path():
    scenario = SCENARIOS["S3b-high"]
    expected = np.array([300.0])
    fast = simulate_book(
        scenario, 5, expected_claims=expected, relativities=AccountRelativities.constant(1)
    )
    slow = simulate_book(
        scenario,
        5,
        expected_claims=expected,
        relativities=AccountRelativities.constant(1, closure_lag=1.0),
    )

    assert (slow.claims["closure"] > fast.claims["closure"]).all()
    np.testing.assert_array_equal(slow.claims["settlement"], fast.claims["settlement"])
    np.testing.assert_array_equal(fast.claims["closure"], fast.claims["settlement"])
    path = ["claim", "time", "incurred"]
    slow_until_final = slow.events.loc[slow.events["event"] != "close", path]
    pd.testing.assert_frame_equal(
        slow_until_final.reset_index(drop=True), fast.events[path].reset_index(drop=True)
    )


def _rank_correlation_by_class(name: str, seed: int):
    book = simulate_book(SCENARIOS[name], seed, exposure_scale=5)
    snap = snapshot(book.events, S0_TARGET_AGES)
    ultimate = book.claims.set_index("claim").loc[snap["claim"], "ultimate"].to_numpy()
    remaining = ultimate - snap["incurred"].to_numpy()
    results = {}
    for age in S0_TARGET_AGES:
        for status in ("open", "closed"):
            rows = ((snap["age"] == age) & (snap["status"] == status)).to_numpy()
            results[age, status] = (snap["incurred"].to_numpy()[rows], remaining[rows])
    return results


def test_t0_remaining_development_is_uncorrelated_with_current_incurred_by_status():
    by_class = _rank_correlation_by_class("T0", 6)

    for (age, status), (incurred, remaining) in by_class.items():
        if status == "closed":
            assert (remaining == 0).all(), age
            continue
        correlation = stats.spearmanr(incurred, remaining).statistic
        assert abs(correlation) < 4 / np.sqrt(len(incurred) - 1), age

    s0_open_incurred, s0_open_remaining = _rank_correlation_by_class("S0", 6)[12, "open"]
    s0_correlation = stats.spearmanr(s0_open_incurred, s0_open_remaining).statistic
    assert s0_correlation > 4 / np.sqrt(len(s0_open_incurred) - 1)
