import json
from pathlib import Path

import numpy as np
import pytest

from ldf.features.realbook import FITTED, Targets, fit
from ldf.features.realbook.fitted import (
    BOUNDS,
    START,
    Measured,
    _from_unit,
    _to_unit,
    residuals,
    scenario_with,
    target_table,
    within_tolerance,
)
from ldf.features.realbook.tails import NONE
from ldf.features.simulator import POST_PROTOCOL, REAL_BOOK_FIT, SCENARIOS

RECORD = Path(__file__).parents[5] / "docs" / "research" / "real-book" / "fitted-scenario.json"


def targets() -> Targets:
    return Targets(
        ages=np.array([12, 24, 72]),
        reported_share=np.array([0.5, 0.7, 0.9]),
        open_share=np.array([0.3, 0.2, 0.05]),
        factor=np.array([5.0, 3.0, 1.2]),
        without_payment_share=0.5,
    )


def measured(**changes) -> Measured:
    base = targets()
    values = dict(
        ages=base.ages,
        reported_share=base.reported_share,
        open_share=base.open_share,
        factor=base.factor,
        claims=1000,
    )
    return Measured(**(values | changes))


def test_every_start_value_survives_the_bounded_transform():
    for name, value in START.items():
        low, high = BOUNDS[name]
        assert low < value < high
        assert _from_unit(name, _to_unit(name, value)) == pytest.approx(value)


def test_residuals_vanish_at_the_targets_and_weigh_late_ages_less():
    assert not residuals(measured(), targets()).any()
    off = residuals(measured(reported_share=np.array([0.53, 0.7, 0.93])), targets())
    assert off[0] == pytest.approx(1.0)
    assert off[2] == pytest.approx(0.5)


def test_tolerance_is_on_shares_and_on_the_factor_excess():
    inside = within_tolerance(
        measured(open_share=np.array([0.34, 0.2, 0.05]), factor=np.array([5.3, 3.3, 1.2])),
        targets(),
    )
    assert list(inside["open_share"]) == [False, True, True]
    assert list(inside["factor"]) == [True, False, True]
    table = target_table(targets(), measured(factor=np.array([5.3, 3.3, 1.2])))
    assert list(table["factor_ok"]) == ["yes", "no", "yes"]


def test_targets_come_from_the_calibration_and_the_closed_without_payment_counts(
    proportional_book, patterns
):
    found = Targets.from_book(fit(proportional_book, NONE))
    reported, opened = patterns["reported"], patterns["open"]
    np.testing.assert_allclose(found.reported_share, reported / reported[-1])
    np.testing.assert_allclose(found.open_share, opened / reported)
    expected = 1 - opened[-1] / reported[-1] - patterns["with_payment"]
    assert found.without_payment_share == pytest.approx(expected)


def test_the_fitted_scenario_is_the_baseline_with_the_fitted_values_and_no_role_in_selection():
    scenario = scenario_with(START, 0.5)
    assert scenario.name == FITTED and scenario.role == POST_PROTOCOL
    assert scenario.without_payment_share == 0.5
    assert scenario.size_cv == SCENARIOS["S0"].size_cv
    assert SCENARIOS[FITTED].role == POST_PROTOCOL


def test_the_registered_scenario_equals_the_recorded_fit():
    record = json.loads(RECORD.read_text())
    assert record["scenario"] == FITTED
    for name, value in record["parameters"].items():
        assert REAL_BOOK_FIT[name] == value
        assert getattr(SCENARIOS[FITTED], name) == value
    assert REAL_BOOK_FIT["without_payment_share"] == record["without_payment_share"]
