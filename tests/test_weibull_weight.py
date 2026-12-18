"""Contract for the optional interpolation blend in the standalone package."""

import subprocess
import sys
import zipfile
from dataclasses import replace
from math import exp, inf, nan
from pathlib import Path

import pytest

from ldf import account_level_ldf as model

AGES = (12, 24, 36)
YEARS = (
    model.PortfolioYear(2023, (400, 800, 1000), (4, 8, 10), (3, 2, 1), 100),
    model.PortfolioYear(2024, (400, 800), (4, 8), (3, 2), 100),
    model.PortfolioYear(2025, (400,), (4,), (3,), 100),
)
ROWS = (
    model.AccountYear(2023, 36, 220, 3, 0, 25),
    model.AccountYear(2024, 24, 300, 4, 1, 40, 60),
    model.AccountYear(2025, 17, 200, 3, 2, 30, 80),
)


@pytest.mark.parametrize("bad", [-0.001, 1.001, nan, inf, -inf, False, True, None, "0.5", 10**400])
def test_invalid_weight(bad):
    with pytest.raises(ValueError, match="weibull_weight"):
        model.calibrate(AGES, YEARS, weibull_weight=bad)


def test_default_and_zero_are_identical_and_annual_inputs_are_unchanged():
    old = model.calibrate(AGES, YEARS)
    zero = model.calibrate(AGES, YEARS, weibull_weight=0)
    assert old.weibull_weight == 0
    assert model.estimate(old, ROWS) == model.estimate(zero, ROWS)
    assert old.at_age(18).loss_factor == pytest.approx((2.5 * 1.25) ** 0.5)
    assert any("using compounded links" in w for w in model.estimate(old, ROWS).warnings)
    rows = (replace(ROWS[0], age=42), ROWS[1], replace(ROWS[2], age=12))
    for w in (0.25, 1):
        profile = model.calibrate(AGES, YEARS, weibull_weight=w)
        assert model.estimate(profile, rows) == model.estimate(old, rows)
        for age in (*AGES, 42):
            assert profile.at_age(age) == old.at_age(age)


def test_recovers_two_known_weibull_curves_on_an_uneven_grid():
    def loss(t):
        return 1 - exp(-((t / 19) ** 1.4))

    def count(t):
        return 1 - exp(-((t / 12) ** 0.85))

    ages = (7, 21, 39)
    years = [
        model.PortfolioYear(
            y.year,
            tuple(1000 * loss(t) for t in ages[: len(y.incurred)]),
            tuple(100 * count(t) for t in ages[: len(y.reported)]),
            y.open,
        )
        for y in YEARS
    ]
    p = model.calibrate(
        ages, years, tail_incurred=1 / loss(39), tail_count=1 / count(39), weibull_weight=1
    )
    for month in range(7, 40):
        f = p.at_age(month)
        assert f.loss_factor == pytest.approx(1 / loss(month), rel=1e-12)
        assert f.count_factor == pytest.approx(1 / count(month), rel=1e-12)
    assert p.link_ratios(16, 31) == pytest.approx((loss(31) / loss(16), count(31) / count(16)))


@pytest.mark.parametrize("exposure", [True, False])
@pytest.mark.parametrize("w", [0.25, 0.75])
def test_blends_each_projection_after_account_wide_pooling(exposure, w):
    rows = ROWS if exposure else tuple(replace(r, exposure=None) for r in ROWS)
    adjustment = model.ReserveAdjustment(percent=20)

    def project(weight):
        p = model.calibrate(AGES, YEARS, tail_incurred=1.08, tail_count=1.05, weibull_weight=weight)
        return model.estimate(p, rows, reserve_adjustment=adjustment, credibility=4)

    a, b, result = project(0), project(1), project(w)
    assert a.totals.ultimate_loss > b.totals.ultimate_loss
    # An off-grid year also changes the scale used in the 24-month year.
    assert a.rows[1].unreported_count != b.rows[1].unreported_count
    assert sum("Weibull weight" in msg for msg in result.warnings) == 1
    fields = ("ultimate_loss", "base_ultimate_loss", "ultimate_count", "portfolio_loss")
    for key in fields:
        expected = (1 - w) * getattr(a.totals, key) + w * getattr(b.totals, key)
        assert getattr(result.totals, key) == pytest.approx(expected, rel=1e-12)
        assert getattr(result.totals, key) == sum(getattr(row, key) for row in result.rows)
    profile = model.calibrate(AGES, YEARS, tail_incurred=1.08, tail_count=1.05, weibull_weight=w)
    for left, right, got in zip(a.rows, b.rows, result.rows, strict=True):
        for key in (*fields, "unreported_count", "unreported", "reserve_adjustment"):
            expected = (1 - w) * getattr(left, key) + w * getattr(right, key)
            assert getattr(got, key) == pytest.approx(expected, rel=1e-12)
        f = profile.at_age(got.age)
        assert got.portfolio_count_factor == f.count_factor
        assert got.portfolio_loss_factor == f.loss_factor
        assert got.portfolio_loss == pytest.approx(got.incurred * f.loss_factor)
        assert got.open_development == left.open_development == right.open_development
    assert result.totals.reserve_adjustment == 28


def test_each_method_floors_before_blending():
    p = model.calibrate(AGES, YEARS, minimum_support=1)
    row = model.AccountYear(2025, 18, 0, 4, 0)

    def project(weight, r):
        return model.estimate(replace(p, weibull_weight=weight), [r])

    high, low = (project(w, row).totals.ultimate_loss for w in (0, 1))
    assert high > low > 0
    # A negative incurred amount puts only the Weibull projection below zero.
    credit = replace(row, incurred=-(high + low) / 2)
    mixed = project(0.75, credit)
    assert mixed.rows[0].floored
    assert mixed.totals.ultimate_loss == pytest.approx(0.25 * (high - low) / 2)
    assert any("Weibull projection" in msg for msg in mixed.warnings)


@pytest.mark.parametrize("left,right", [(1.2, 1), (1.1, 1.2), (1.3, 1.3), (0.9, 0.8)])
def test_fallback_preserves_compounded_links(left, right):
    for start in (0, 12):
        interval = model.Interval(start, 18, 24)
        assert interval.factor(left, right, 1) == interval.factor(left, right)


def test_fallback_for_one_factor_does_not_disable_the_other():
    p = model.calibrate(AGES, YEARS, tail_count=1.05, weibull_weight=1)
    original = replace(p, weibull_weight=0)
    row = replace(ROWS[1], age=29)
    f = p.at_age(row.age)
    assert f.loss_factor == original.at_age(row.age).loss_factor
    assert f.count_factor < original.at_age(row.age).count_factor
    assert any("compounded link for the loss" in w for w in model.estimate(p, [row]).warnings)
    links = replace(p, weibull_weight=0.75).link_ratios
    assert tuple(a * b for a, b in zip(links(12, 17), links(17, 36), strict=True)) == pytest.approx(
        links(12, 36)
    )


def test_zero_lower_age_preserves_compounded_link_even_with_decreasing_factors():
    interval = model.Interval(0, 12, 24)
    assert interval.factor(2, 1.1, 1) == interval.factor(2, 1.1)


def test_download_runs_weighted_example_without_dependencies(tmp_path):
    root = Path(__file__).resolve().parents[1]
    with zipfile.ZipFile(root / "downloads/account-level-ldf.zip") as archive:
        archive.extractall(tmp_path)
    script = tmp_path / "account-level-ldf" / "try_example.py"
    output = subprocess.run(
        [sys.executable, "-E", "-S", str(script), "--age", "17", "--weibull-weight", "0.75"],
        capture_output=True,
        check=True,
        text=True,
    ).stdout
    assert "1.399435" in output
    assert "1.104916" in output
