from dataclasses import fields

import numpy as np
import pandas as pd
import pytest

from ldf.features.simulator import EVENT_TYPES, SCENARIOS, simulate_book
from ldf.features.snapshots import (
    calibrate,
    measure_account_parameters,
    measure_claim_parameters,
    snapshot,
)

AGES = np.array([12, 24, 36])
SEVERITY = (20.0 + 0.0 + 9.5 + 4.0) / 4
NAN = np.nan


def hand_built_log() -> pd.DataFrame:
    rows = [
        (0, 0, 0, 0.5, "report", 10.0, 10.0, 0.0),
        (0, 0, 0, 1.5, "revision", 15.0, 10.0, 5.0),
        (0, 0, 0, 2.5, "close", 20.0, 0.0, 20.0),
        (1, 0, 0, 2.0, "report", 5.0, 5.0, 0.0),
        (1, 0, 0, 2.2, "close", 0.0, 0.0, 0.0),
        (2, 1, 1, 1.2, "report", 8.0, 8.0, 0.0),
        (2, 1, 1, 1.8, "close", 6.0, 0.0, 6.0),
        (2, 1, 1, 2.5, "reopen", 9.0, 3.0, 6.0),
        (2, 1, 1, 3.4, "close", 9.5, 0.0, 9.5),
        (3, 1, 1, 3.5, "report", 4.0, 4.0, 0.0),
        (3, 1, 1, 4.0, "close", 4.0, 0.0, 4.0),
    ]
    log = pd.DataFrame(
        rows,
        columns=["claim", "account", "origin", "time", "event", "incurred", "outstanding", "paid"],
    )
    log["event"] = pd.Categorical(log["event"], categories=EVENT_TYPES)
    return log


CLAIMS = pd.DataFrame(
    {
        "claim": [0, 1, 2, 3],
        "account": [0, 0, 1, 1],
        "origin": [0, 0, 1, 1],
        "ultimate": [20.0, 0.0, 9.5, 4.0],
    }
)


def test_parameters_on_the_hand_built_log_equal_hand_computed_values():
    snap = snapshot(hand_built_log(), ages=AGES)

    p = measure_claim_parameters(snap, CLAIMS, reserve_bands=2)

    s = SEVERITY
    np.testing.assert_array_equal(p.ages, AGES)
    assert p.claim_count == 4
    assert p.severity == pytest.approx(8.375)
    np.testing.assert_allclose(p.reported_share, [0.5, 0.75, 1.0])
    np.testing.assert_allclose(p.open_share, [0.5, 1.0, 0.0])
    np.testing.assert_allclose(p.open_incurred, [10 / s, 29 / 3 / s, NAN])
    np.testing.assert_allclose(p.closed_incurred, [6 / s, NAN, 33.5 / 4 / s])
    np.testing.assert_allclose(p.open_development, [10 / s, 0.5 / 3 / s, NAN])
    np.testing.assert_allclose(p.closed_development, [3.5 / s, NAN, 0.0])
    np.testing.assert_allclose(p.unreported_severity, [2 / s, 4 / s, NAN])
    np.testing.assert_allclose(p.incurred_factor, [33.5 / 16, 33.5 / 29, 1.0])
    assert p.incurred_tail == pytest.approx(1.0)
    assert p.count_tail == pytest.approx(1.0)
    np.testing.assert_allclose(p.reserve_band_edges, [[10 / s], [9 / s], [NAN]])
    np.testing.assert_allclose(
        p.reserve_band_ultimate, [[NAN, 20 / s], [0.0, 14.75 / s], [NAN, NAN]]
    )
    np.testing.assert_allclose(
        p.reserve_band_incurred, [[NAN, 10 / s], [5 / s, 12 / s], [NAN, NAN]]
    )


def test_account_parameters_use_each_accounts_own_claims_and_severity():
    snap = snapshot(hand_built_log(), ages=AGES)

    by_account = measure_account_parameters(snap, CLAIMS, reserve_bands=2)

    assert sorted(by_account) == [0, 1]
    second = by_account[1]
    s = (9.5 + 4.0) / 2
    assert second.severity == pytest.approx(s)
    np.testing.assert_allclose(second.reported_share, [0.5, 0.5, 1.0])
    np.testing.assert_allclose(second.open_share, [0.0, 1.0, 0.0])
    np.testing.assert_allclose(second.closed_incurred, [6 / s, NAN, 13.5 / 2 / s])
    np.testing.assert_allclose(second.closed_development, [3.5 / s, NAN, 0.0])
    np.testing.assert_allclose(second.unreported_severity, [4 / s, 4 / s, NAN])


def _assert_same(first, second):
    for field in fields(first):
        np.testing.assert_array_equal(getattr(first, field.name), getattr(second, field.name))


def test_calibration_does_not_change_when_the_scored_books_change():
    scenario = SCENARIOS["S2-high"]
    simulate_book(scenario, 101)
    first = calibrate(scenario, 7, book_scale=1.0, claims_per_setting=2_000)
    simulate_book(scenario, 202)
    second = calibrate(scenario, 7, book_scale=1.0, claims_per_setting=2_000)
    other_seed = calibrate(scenario, 8, book_scale=1.0, claims_per_setting=2_000)

    _assert_same(first.book, second.book)
    for a, b in zip(first.grid_parameters, second.grid_parameters, strict=True):
        _assert_same(a, b)
    assert first.book.severity != other_seed.book.severity


def test_grid_parameters_follow_each_settings_severity_relativity():
    scenario = SCENARIOS["S2-high"]

    calibration = calibrate(scenario, 3, book_scale=1.0, claims_per_setting=40_000)

    assert len(calibration.grid_parameters) == len(calibration.grid) == 5
    measured = np.array([p.severity for p in calibration.grid_parameters])
    expected = calibration.grid.severity * scenario.mean_severity
    paying = 1 - scenario.without_payment_share
    claim_cv = np.sqrt((1 + scenario.size_cv**2) / paying - 1)
    standard_error = expected * claim_cv / np.sqrt(40_000)
    assert np.all(np.abs(measured - expected) < 4 * standard_error)
