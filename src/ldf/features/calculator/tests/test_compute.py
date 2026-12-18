from dataclasses import replace

import numpy as np
import pytest

from ldf.features.calculator import (
    WITH_EXPOSURE,
    WITHOUT_EXPOSURE,
    Assumptions,
    InputError,
    ReserveAdjustment,
    compute,
)
from ldf.shared import AccountRows, BookTriangles, Triangle
from ldf.shared.worked_examples import three_by_three_book

LOOSE = Assumptions(minimum_support=1)


def _book(exposure=True) -> BookTriangles:
    book = three_by_three_book()
    return BookTriangles(
        book.incurred,
        book.open_counts,
        book.reported_counts,
        np.array([100.0, 100.0, 100.0]) if exposure else None,
    )


def _account(origin, age, incurred, reported, open_, exposure=None) -> AccountRows:
    n = len(origin)
    return AccountRows(
        account=np.zeros(n, dtype=int),
        origin=np.asarray(origin),
        age=np.asarray(age),
        incurred=np.asarray(incurred, dtype=float),
        reported=np.asarray(reported, dtype=float),
        open=np.asarray(open_, dtype=float),
        exposure=None if exposure is None else np.asarray(exposure, dtype=float),
    )


@pytest.mark.parametrize("exposure", [None, [125.0]])
def test_zero_open_claims_through_the_entry(exposure):
    result = compute(_book(), _account([3], [12], [1000.0], [10.0], [0.0], exposure), LOOSE)
    row = result.rows.iloc[0]
    assert row["development on open claims"] == 0.0
    assert row["loss factor"] == pytest.approx(1 + row["not-yet-reported claims"] / 1000.0)


@pytest.mark.parametrize("exposure", [None, [125.0]])
def test_more_open_claims_raise_the_ultimate_through_the_entry(exposure):
    low = compute(_book(), _account([3], [12], [400.0], [8.0], [2.0], exposure), LOOSE)
    high = compute(_book(), _account([3], [12], [400.0], [8.0], [6.0], exposure), LOOSE)
    gap = high.rows["ultimate loss"].iloc[0] - low.rows["ultimate loss"].iloc[0]
    assert gap == pytest.approx(4 * 0.75 * 110.0)
    assert high.rows["loss factor"].iloc[0] > low.rows["loss factor"].iloc[0]


def test_no_reported_claims_with_exposure_gives_ultimates_and_no_factors():
    result = compute(_book(), _account([3], [12], [0.0], [0.0], [0.0], [20.0]), LOOSE)
    row = result.rows.iloc[0]
    assert row["ultimate loss"] > 0 and row["ultimate count"] > 0
    assert np.isnan(row["loss factor"]) and np.isnan(row["count factor"])


def test_supplying_exposure_switches_mode_and_names_the_estimator():
    rows = dict(origin=[2, 3], age=[24, 12], incurred=[300.0, 200.0], reported=[4, 3], open_=[1, 2])
    without = compute(_book(), _account(**rows), LOOSE)
    with_exposure = compute(_book(), _account(**rows, exposure=[40.0, 30.0]), LOOSE)
    assert (without.mode, with_exposure.mode) == (WITHOUT_EXPOSURE, WITH_EXPOSURE)
    assert without.estimator == with_exposure.estimator == "status"
    assert without.adjustment_qualified and with_exposure.adjustment_qualified
    assert not np.allclose(without.rows["ultimate count"], with_exposure.rows["ultimate count"])
    assert "Credibility constant" in " ".join(with_exposure.assumptions["Assumption"])


def test_total_factor_is_total_ultimate_over_total_reported_and_components_add_up():
    result = compute(
        _book(), _account([2, 3], [24, 12], [300.0, 200.0], [4, 3], [1, 2], [40.0, 30.0]), LOOSE
    )
    rows, totals = result.rows, result.totals
    assert totals["loss factor"] == pytest.approx(rows["ultimate loss"].sum() / 500.0)
    assert totals["loss factor"] != pytest.approx(rows["loss factor"].mean())
    parts = rows[
        [
            "reported",
            "development on open claims",
            "development on closed claims",
            "not-yet-reported claims",
        ]
    ].sum(axis=1)
    np.testing.assert_allclose(parts, rows["ultimate loss"])


def test_late_relativity_implying_too_much_unreported_loss_blocks():
    with pytest.raises(InputError, match="more than the ultimate holds"):
        compute(
            _book(),
            _account([3], [12], [100.0], [2], [1]),
            Assumptions(minimum_support=1, late_relativity=6.0),
        )


def test_account_age_above_the_last_triangle_age_warns():
    result = compute(_book(), _account([1], [48], [900.0], [10], [0]), LOOSE)
    assert any("above the last triangle age" in w for w in result.warnings)


def test_thin_book_open_counts_pool_and_warn_in_study_mode():
    result = compute(
        _book(), _account([3], [12], [100.0], [2], [1]), Assumptions(sparse_method="pooled")
    )
    assert result.calibration["pooled"].tolist() == [False, True, True]
    assert any("pooled" in w for w in result.warnings)


def test_sparse_age_allocates_only_its_own_development_through_the_calculator():
    rows = _account([1, 2], [36, 24], [100.0, 80.0], [1, 1], [1, 1])
    result = compute(_book(), rows)
    assert not result.calibration["pooled"].any()
    np.testing.assert_allclose(result.calibration["column residual"], 0, atol=1e-10)
    np.testing.assert_allclose(result.rows["development on open claims"], [0, 40])
    np.testing.assert_allclose(result.rows["development on positive incurred"], [0, 12])
    np.testing.assert_allclose(result.rows["ultimate loss"], [100, 132])
    assert any("Age 24" in w and "40%" in w for w in result.warnings)
    assert any("Age 36" in w and "10%" in w for w in result.warnings)
    with pytest.raises(InputError, match="sparse_method"):
        compute(_book(), rows, Assumptions(sparse_method="typo"))


def test_negative_development_is_kept_and_warned_with_the_late_relativity():
    result = compute(
        _book(),
        _account([3], [12], [100.0], [2], [1]),
        Assumptions(minimum_support=1, late_relativity=4.0),
    )
    assert result.calibration["development per open claim d"].iloc[0] < 0
    assert any("negative" in w and "relativity 4" in w for w in result.warnings)


def test_negative_ultimate_is_floored_and_warned():
    result = compute(
        _book(),
        _account([2], [24], [50.0], [1], [1]),
        Assumptions(minimum_support=1, closed_load=2.0),
    )
    assert result.rows["ultimate loss"].iloc[0] == 0.0
    assert result.rows["floored at zero"].iloc[0]
    assert any("floored at zero" in w for w in result.warnings)


def test_account_exposure_without_book_exposure_uses_the_pooled_count_and_warns():
    result = compute(_book(exposure=False), _account([3], [12], [100.0], [2], [1], [30.0]), LOOSE)
    assert result.mode == WITHOUT_EXPOSURE
    assert any("portfolio has none" in w for w in result.warnings)


def test_no_exposure_and_no_reported_claims_gives_zero_unreported_and_warns():
    result = compute(_book(), _account([2, 3], [24, 12], [0.0, 0.0], [0, 0], [0, 0]), LOOSE)
    assert result.rows["not-yet-reported count"].tolist() == [0.0, 0.0]
    assert any("no reported claims" in w for w in result.warnings)


def test_account_over_a_fifth_of_the_book_warns():
    result = compute(_book(), _account([3], [12], [300.0], [3], [1]), LOOSE)
    assert any("38%" in w and "partly the account's own" in w for w in result.warnings)
    small = compute(_book(), _account([3], [12], [100.0], [1], [1]), LOOSE)
    assert not any("own experience" in w for w in small.warnings)


def test_large_last_factor_with_unit_tail_warns():
    result = compute(_book(), _account([3], [12], [100.0], [1], [1]), LOOSE)
    assert any("tail factor is probably needed" in w for w in result.warnings)
    tailed = compute(
        _book(),
        _account([3], [12], [100.0], [1], [1]),
        Assumptions(minimum_support=1, tail_incurred=1.1),
    )
    assert not any("tail factor is probably needed" in w for w in tailed.warnings)


def test_policy_year_account_is_read_as_accident_year_and_warned():
    result = compute(
        _book(),
        _account([3], [12], [100.0], [1], [1]),
        Assumptions(minimum_support=1, policy_year=True),
    )
    assert any("policy-year" in w for w in result.warnings)


def test_mismatched_book_triangles_block_through_the_entry():
    book = three_by_three_book()
    shifted = BookTriangles(
        book.incurred,
        Triangle(np.array([1, 2, 4]), book.ages, book.open_counts.values),
        book.reported_counts,
    )
    with pytest.raises(InputError, match="accident year 4"):
        compute(shifted, _account([3], [12], [100.0], [1], [1]), LOOSE)


def test_every_result_carries_the_estimator_and_the_stated_limitations():
    result = compute(_book(), _account([3], [12], [100.0], [1], [1]), LOOSE)
    assert result.estimator == "status"
    assert any("redundant case reserves" in item for item in result.limitations)


def test_benchmark_in_force_says_no_open_claim_adjustment_qualified(monkeypatch):
    import importlib

    from ldf.features.calculator import export_workbook

    module = importlib.import_module("ldf.features.calculator.compute")
    monkeypatch.setitem(module.SELECTED_ESTIMATOR, WITHOUT_EXPOSURE, "book-factor")
    monkeypatch.setitem(module.ADJUSTMENT_QUALIFIED, WITHOUT_EXPOSURE, False)
    book, account = _book(), _account([3], [12], [400.0], [8.0], [2.0])
    result = compute(book, account, LOOSE)
    assert result.estimator == "book-factor"
    assert not result.adjustment_qualified
    assert result.rows["ultimate loss"].iloc[0] == pytest.approx(2.0 * 400.0)
    import io

    import pandas as pd

    sheet = pd.read_excel(
        io.BytesIO(export_workbook(result, book, account)), sheet_name="estimator"
    )
    row = sheet.set_index("item").loc["open-claim adjustment qualified", "value"]
    assert not bool(row)


def test_month_17_splits_the_observed_links_and_updates_the_account():
    result = compute(_book(), _account([3], [17], [400], [8], [2]), LOOSE)
    links = result.interpolation.iloc[0]
    assert (links["from"], links["age"], links["to"]) == (12, 17, 24)
    # 12 -> 24 links in this fixture are 800/500 and 10/8.
    for kind, link in (("loss", 1.6), ("count", 1.25)):
        first = links[f"{kind} link to age"]
        last = links[f"{kind} link after age"]
        assert first == pytest.approx(link ** (5 / 12))
        assert last == pytest.approx(link ** (7 / 12))
        assert first * last == pytest.approx(link)
    row = result.rows.iloc[0]
    assert row["age"] == 17
    assert row["portfolio loss factor"] == pytest.approx(1.6 ** (7 / 12) * 1.25)
    assert row["portfolio-factor ultimate loss"] == pytest.approx(
        400 * row["portfolio loss factor"]
    )
    assert row["portfolio count factor"] == pytest.approx(1.25 ** (7 / 12))
    missing = 8 * (1.25 ** (7 / 12) - 1)
    d = 0.75 + (1 - 0.75) * 5 / 12
    assert row["not-yet-reported count"] == pytest.approx(missing)
    assert row["ultimate loss"] == pytest.approx(400 + 110 * (2 * d + missing))
    assert any("17 interpolated between 12 and 24" in w for w in result.warnings)
    assert result.calibration["age"].tolist() == [12, 24, 36]


def test_interpolated_share_uses_observed_cells_and_latest_when_upper_is_unobserved():
    result = compute(_book(), _account([2, 3], [18, 18], [500, 500], [4, 4], [2, 2]), LOOSE)
    assert len(result.interpolation) == 1
    # Year 2 has 8 and 10 reports. Only the 8 reports at month 12 are known in year 3.
    assert any("47%" in w for w in result.warnings)  # 8 / (9 + 8)


def test_no_credibility_with_zero_prior_cannot_produce_an_estimate():
    rows = _account([3], [17], [100.0], [2], [1], [0.0])
    with pytest.raises(InputError, match="positive credibility"):
        compute(_book(), rows, Assumptions(credibility=0))


@pytest.mark.parametrize("percent", [25, -25])
def test_manual_reserve_uses_booked_balance_at_or_below_cutoff_only(percent):
    rows = _account([1, 2, 3], [24, 17, 12], [300, 200, 100], [4, 3, 1], [1, 2, 0])
    rows = replace(rows, case_reserve=np.array([None, 80, None]))
    base = compute(_book(), rows, LOOSE)
    reserve = ReserveAdjustment(percent=percent, through_age=17)
    adjusted = compute(_book(), rows, replace(LOOSE, reserve_adjustment=reserve))
    delta = 80 * percent / 100
    np.testing.assert_allclose(adjusted.rows["reserve adjustment"], [0, delta, 0])
    np.testing.assert_allclose(adjusted.rows["base ultimate loss"], base.rows["ultimate loss"])
    assert adjusted.totals["ultimate loss"] == pytest.approx(base.totals["ultimate loss"] + delta)
    assert adjusted.totals["loss factor"] == pytest.approx(adjusted.totals["ultimate loss"] / 600)
    assert adjusted.rows.loc[1, "loss factor"] == pytest.approx(
        base.rows.loc[1, "loss factor"] + delta / 200
    )
    assert adjusted.calibration.equals(base.calibration)
    for col in (
        "reported incurred",
        "ultimate count",
        "not-yet-reported claims",
        "development on open claims",
        "portfolio-factor ultimate loss",
    ):
        assert adjusted.rows[col].equals(base.rows[col])


def test_per_open_requires_no_balance_for_increase_and_warns_when_no_year_is_eligible():
    rows = _account([2, 3], [29, 17], [300, 200], [4, 3], [1, 2])
    applied = compute(_book(), rows, Assumptions(reserve_adjustment=ReserveAdjustment(per_open=25)))
    assert applied.totals["reserve impact"] == pytest.approx(75)
    too_old = ReserveAdjustment(percent=20, through_age=16)
    result = compute(_book(), rows, Assumptions(reserve_adjustment=too_old))
    assert result.totals["reserve impact"] == 0
    assert any("No eligible" in warning for warning in result.warnings)


@pytest.mark.parametrize(
    "adjustment, balance, message",
    [
        (None, None, "ReserveAdjustment"),
        (ReserveAdjustment(percent=10), None, "booked case reserve"),
        (ReserveAdjustment(per_open=-1), None, "booked case reserve"),
        (ReserveAdjustment(per_open=-11), np.array([10.0]), "exceeds"),
        (ReserveAdjustment(), np.array([-10.0]), "nonnegative"),
        (ReserveAdjustment(), np.array([110.0]), "within incurred"),
        (ReserveAdjustment(), np.array([0.0, 1.0]), "one case reserve"),
    ],
)
def test_bad_reserve_inputs_raise_calculator_errors(adjustment, balance, message):
    rows = replace(_account([3], [17], [100], [1], [1]), case_reserve=balance)
    with pytest.raises(InputError, match=message):
        compute(_book(), rows, Assumptions(reserve_adjustment=adjustment))


def test_nonfinite_total_reserve_adjustment_blocks():
    rows = _account([2, 3], [29, 17], [300, 200], [4, 3], [1, 1])
    with pytest.raises(InputError, match="non-finite"):
        compute(_book(), rows, Assumptions(reserve_adjustment=ReserveAdjustment(per_open=1e308)))


def test_manual_reserve_applies_before_floor_and_removes_obsolete_floor_warning():
    rows = _account([2], [24], [50.0], [1], [1])
    # This portfolio/assumption produces -700 development before the correction.
    assumptions = Assumptions(
        minimum_support=1, closed_load=2.0, reserve_adjustment=ReserveAdjustment(per_open=1500)
    )
    result = compute(_book(), rows, assumptions)
    assert result.totals["base ultimate loss"] == 0.0
    assert result.totals["reserve adjustment"] == 1500.0
    assert result.totals["reserve impact"] == pytest.approx(850.0)
    assert result.totals["ultimate loss"] == pytest.approx(850.0)
    assert not result.rows["floored at zero"].iloc[0]
    assert not any("floored at zero" in w for w in result.warnings)


def test_reserve_reduction_clipped_by_floor_discloses_the_effective_change():
    rows = replace(_account([2], [24], [750.0], [1], [1]), case_reserve=np.array([200.0]))
    settings = Assumptions(
        minimum_support=1, closed_load=2.0, reserve_adjustment=ReserveAdjustment(percent=-50)
    )
    result = compute(_book(), rows, settings)
    assert result.totals["base ultimate loss"] == pytest.approx(50.0)
    assert result.totals["reserve adjustment"] == -100.0
    assert result.totals["reserve impact"] == pytest.approx(-50.0)
    assert result.totals["ultimate loss"] == result.totals["loss factor"] == 0
    assert result.rows["floored at zero"].iloc[0]
    assert any("floored at zero" in w for w in result.warnings)
