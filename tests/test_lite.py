"""The portable file and the research calculator must tell the same account story."""

import math
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from ldf import ldf_lite as lite
from ldf.features.calculator import Assumptions, compute, read_account_csv, read_book_csv
from ldf.features.development import calibrate
from ldf.features.realbook.books import fit, load
from ldf.features.realbook.worked import real_account
from ldf.shared.worked_examples import three_by_three_book

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
YEAR = lite.AccountYear(3, 12, 400, 8, 2)
TRIANGLE = (
    lite.PortfolioYear(1, (500, 800, 1000), (8, 10, 10), (3, 1, 1)),
    lite.PortfolioYear(2, (500, 800), (8, 10), (5, 3)),
    lite.PortfolioYear(3, (550,), (8,), (4,)),
)
AGES = (12, 24, 36)


def _reference_inputs(book, account):
    years = []
    for i, origin in enumerate(book.origins):
        length = min(len(book.ages), len(book.origins) - i)
        years.append(
            lite.PortfolioYear(
                int(origin),
                tuple(book.incurred.values[i, :length].tolist()),
                tuple(book.reported_counts.values[i, :length].tolist()),
                tuple(book.open_counts.values[i, :length].tolist()),
                None if book.exposure is None else float(book.exposure[i]),
            )
        )
    rows = [
        lite.AccountYear(
            int(account.origin[i]),
            int(account.age[i]),
            float(account.incurred[i]),
            float(account.reported[i]),
            float(account.open[i]),
            None if account.exposure is None else float(account.exposure[i]),
        )
        for i in range(len(account))
    ]
    return tuple(book.ages.tolist()), years, rows


def _compare(book, account, assumptions):
    ages, years, rows = _reference_inputs(book, account)
    profile = lite.calibrate(
        ages,
        years,
        tail_incurred=assumptions.tail_incurred,
        tail_count=assumptions.tail_count,
        minimum_support=assumptions.minimum_support,
        closed_load=assumptions.closed_load,
        late_relativity=assumptions.late_relativity,
    )
    got = lite.estimate(
        profile, rows, credibility=assumptions.credibility, policy_year=assumptions.policy_year
    )
    expected = compute(book, account, assumptions)
    assert got.mode == expected.mode
    fields = {
        "ultimate_loss": "ultimate loss",
        "ultimate_count": "ultimate count",
        "portfolio_loss": "portfolio-factor ultimate loss",
        "loss_factor": "loss factor",
        "count_factor": "count factor",
        "portfolio_loss_factor": "portfolio loss factor",
        "portfolio_count_factor": "portfolio count factor",
        "open_development": "development on open claims",
        "closed_development": "development on closed claims",
        "unreported": "not-yet-reported claims",
        "unreported_count": "not-yet-reported count",
    }
    for key, column in fields.items():
        actual = [getattr(row, key) for row in got.rows]
        np.testing.assert_allclose(actual, expected.rows[column], rtol=1e-11, atol=1e-8)
        if column in expected.totals:
            assert getattr(got.totals, key) == pytest.approx(expected.totals[column], rel=1e-11)
    assert [row.floored for row in got.rows] == expected.rows["floored at zero"].tolist()
    return got


@pytest.mark.parametrize("with_exposure", [True, False])
@pytest.mark.parametrize("shift", [0, 5])
def test_example_and_intermediate_ages_match_full_calculator(with_exposure, shift):
    book = read_book_csv(
        *[
            EXAMPLES / f"book_{key}.csv"
            for key in ("incurred", "open_counts", "reported_counts", "exposure")
        ]
    )
    rows = read_account_csv(EXAMPLES / "account_history.csv")
    rows = replace(rows, age=rows.age + shift, exposure=rows.exposure if with_exposure else None)
    result = _compare(book, rows, Assumptions())
    if not shift:
        assert result.totals.ultimate_loss == pytest.approx(
            2475815.637341 if with_exposure else 2477997.090854, abs=1e-5
        )
    _compare(
        book,
        rows,
        Assumptions(
            tail_incurred=1.03,
            tail_count=1.01,
            minimum_support=100,
            closed_load=0.04,
            late_relativity=1.3,
            credibility=2,
            policy_year=True,
        ),
    )


def test_hypothetical_accounts_on_existing_filing_triangles():
    for real in load(ROOT / "data" / "filings" / "extracted").values():
        fitted = fit(real)
        assumptions = Assumptions(
            tail_incurred=fitted.tail_incurred.factor,
            tail_count=fitted.tail_count.factor,
        )
        _compare(real.book, real_account(fitted), assumptions)


def test_pool_excludes_residual_at_zero_support_and_keeps_signed_development():
    triangle = (replace(TRIANGLE[0], open=(3, 1, 0)), *TRIANGLE[1:])
    profile = lite.calibrate(AGES, triangle, tail_incurred=1.1, closed_load=0.3)
    book = three_by_three_book()
    book.open_counts.values[0, 2] = 0
    reference = calibrate(book, tail_incurred=1.1, closed_load=0.3)
    for k, age in enumerate(AGES):
        fitted = profile.by_age[age]
        assert fitted.open_development == pytest.approx(reference.open_development[k])
        assert fitted.residual == pytest.approx(reference.residual[k])
        assert fitted.pooled_support == reference.pooled_support[k]
        assert fitted.pool_start == AGES[reference.pool_start[k]]
    assert any("unallocated" in w for w in profile.warnings)
    negative = lite.calibrate(AGES, TRIANGLE, closed_load=2, minimum_support=1)
    row = lite.estimate(negative, [lite.AccountYear(2, 24, 50, 1, 1)]).rows[0]
    assert row.floored and row.ultimate_loss == 0 and row.open_development < 0


def test_zero_counts_exposure_fallback_and_age_boundaries():
    profile = lite.calibrate(AGES, TRIANGLE)
    blank = lite.AccountYear(3, 12, 0.0, 0, 0, 20.0)
    pooled = lite.estimate(profile, [blank])
    assert pooled.totals.loss_factor is None and pooled.totals.count_factor is None
    assert pooled.totals.ultimate_loss == pooled.totals.ultimate_count == 0
    assert any("no exposure" in warning for warning in pooled.warnings)
    exposed = lite.calibrate(AGES, [replace(y, exposure=100) for y in TRIANGLE])
    assert lite.estimate(exposed, [blank]).totals.ultimate_loss > 0
    with pytest.raises(ValueError, match="expected reports"):
        lite.estimate(exposed, [replace(blank, exposure=0)], credibility=0)
    beyond = lite.estimate(profile, [replace(YEAR, age=37)], policy_year=True)
    assert any("last age" in w for w in beyond.warnings)
    assert any("Policy" in w for w in beyond.warnings)
    assert any("100%" in w for w in beyond.warnings)
    assert profile.at_age(37) == profile.at_age(36)


@pytest.mark.parametrize(
    "rows",
    [
        [],
        [YEAR, YEAR],
        [replace(YEAR, year=4)],
        [replace(YEAR, age=11)],
        [replace(YEAR, age=17.5)],
        [replace(YEAR, incurred=math.inf)],
        [replace(YEAR, open=9)],
        [replace(YEAR, reported=-1)],
        [replace(YEAR, exposure=-1)],
        [YEAR, replace(YEAR, year=2, exposure=1)],
    ],
)
def test_bad_account_input_is_rejected(rows):
    with pytest.raises(ValueError):
        lite.estimate(lite.calibrate(AGES, TRIANGLE), rows)


@pytest.mark.parametrize(
    "bad",
    [
        {"exposure": 0},
        {"year": 2},
        {"incurred": (1.0,)},
        {"reported": (8, 10, math.nan)},
        {"open": (9, 1, 1)},
        {"reported": (8, 10, 9)},
    ],
)
def test_bad_portfolio_input_is_rejected(bad):
    with pytest.raises(ValueError):
        lite.calibrate(AGES, (replace(TRIANGLE[0], **bad), *TRIANGLE[1:]))


def test_csv_example_runs_without_site_packages():
    demo = subprocess.run(
        [sys.executable, "-S", str(ROOT / "tools" / "try_lite.py")],
        capture_output=True,
        check=True,
        text=True,
    )
    assert "2,475,815.64" in demo.stdout and "2,671,977.26" in demo.stdout


def test_compounded_links_on_an_uneven_grid_and_signed_open_development():
    profile = lite.calibrate((6, 15, 39), TRIANGLE, minimum_support=1, closed_load=0.1)
    assert profile.at_age(15) is profile.by_age[15]
    for lo, hi in ((6, 15), (15, 39)):
        a, b = profile.at_age(lo), profile.at_age(hi)
        for month in range(lo + 1, hi):
            point = profile.at_age(month)
            weight = (month - lo) / (hi - lo)
            assert point.loss_factor == pytest.approx(
                a.loss_factor ** (1 - weight) * b.loss_factor**weight
            )
            assert point.count_factor == pytest.approx(
                a.count_factor ** (1 - weight) * b.count_factor**weight
            )
            assert point.open_development == pytest.approx(
                a.open_development * (1 - weight) + b.open_development * weight
            )
    assert profile.at_age(39).open_development < 0


def test_interpolation_handles_a_decreasing_link_and_rejects_nonpositive_endpoints():
    portfolio = lite.calibrate(
        (12, 24),
        (
            lite.PortfolioYear(1, (100, 81), (10, 10), (2, 1)),
            lite.PortfolioYear(2, (100,), (10,), (2,)),
        ),
    )
    assert portfolio.at_age(18).loss_factor == pytest.approx(0.9)
    with pytest.raises(ValueError, match="positive"):
        lite.Interval(12, 17, 24).factor(0.0, 1.0)


def test_partial_links_chain_exactly_across_one_or_several_intervals():
    profile = lite.calibrate(AGES, TRIANGLE, tail_incurred=1.1, tail_count=1.01)
    left = profile.link_ratios(12, 17)
    right = profile.link_ratios(17, 24)
    assert left == pytest.approx((1.6 ** (5 / 12), 1.25 ** (5 / 12)))
    assert right == pytest.approx((1.6 ** (7 / 12), 1.25 ** (7 / 12)))
    np.testing.assert_allclose(np.multiply(left, right), profile.link_ratios(12, 24))
    assert profile.link_ratios(12, 36) == pytest.approx((2, 1.25))
    with pytest.raises(ValueError, match="increasing"):
        profile.link_ratios(17, 12)


def test_age_lookup_needs_no_account_file(tmp_path):
    for file in EXAMPLES.glob("book_*.csv"):
        (tmp_path / file.name).write_bytes(file.read_bytes())
    command = [sys.executable, "-S", str(ROOT / "tools" / "try_lite.py"), str(tmp_path)]
    demo = subprocess.run([*command, "--age", "17"], capture_output=True, check=True, text=True)
    assert "1.431212" in demo.stdout and "1.143755" in demo.stdout
    opened = tmp_path / "book_open_counts.csv"
    opened.write_text(opened.read_text().replace("12,24,", "12,23,", 1))
    invalid = subprocess.run([*command, "--age", "17"], capture_output=True, text=True)
    assert invalid.returncode != 0 and "must match" in invalid.stderr
