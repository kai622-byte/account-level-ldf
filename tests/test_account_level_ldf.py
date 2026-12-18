"""The portable file and the research calculator must tell the same account story."""

import math
import subprocess
import sys
import zipfile
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from ldf import account_level_ldf as model
from ldf.features.calculator import Assumptions, compute, read_account_csv, read_book_csv
from ldf.features.development import calibrate
from ldf.features.realbook.books import fit, load
from ldf.features.realbook.worked import real_account
from ldf.shared.worked_examples import three_by_three_book

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
YEAR = model.AccountYear(3, 12, 400, 8, 2)
TRIANGLE = (
    model.PortfolioYear(1, (500, 800, 1000), (8, 10, 10), (3, 1, 1)),
    model.PortfolioYear(2, (500, 800), (8, 10), (5, 3)),
    model.PortfolioYear(3, (550,), (8,), (4,)),
)
AGES = (12, 24, 36)


def _reference_inputs(book, account):
    years = []
    for i, origin in enumerate(book.origins):
        length = min(len(book.ages), len(book.origins) - i)
        years.append(
            model.PortfolioYear(
                int(origin),
                tuple(book.incurred.values[i, :length].tolist()),
                tuple(book.reported_counts.values[i, :length].tolist()),
                tuple(book.open_counts.values[i, :length].tolist()),
                None if book.exposure is None else float(book.exposure[i]),
            )
        )
    rows = [
        model.AccountYear(
            int(account.origin[i]),
            int(account.age[i]),
            float(account.incurred[i]),
            float(account.reported[i]),
            float(account.open[i]),
            None if account.exposure is None else float(account.exposure[i]),
            None if account.case_reserve is None else account.case_reserve[i],
        )
        for i in range(len(account))
    ]
    return tuple(book.ages.tolist()), years, rows


def _compare(book, account, assumptions):
    ages, years, rows = _reference_inputs(book, account)
    profile = model.calibrate(
        ages,
        years,
        tail_incurred=assumptions.tail_incurred,
        tail_count=assumptions.tail_count,
        minimum_support=assumptions.minimum_support,
        sparse_method=assumptions.sparse_method,
        closed_load=assumptions.closed_load,
        late_relativity=assumptions.late_relativity,
    )
    got = model.estimate(
        profile,
        rows,
        credibility=assumptions.credibility,
        policy_year=assumptions.policy_year,
        reserve_adjustment=assumptions.reserve_adjustment,
    )
    expected = compute(book, account, assumptions)
    assert got.mode == expected.mode
    fields = {
        "base_ultimate_loss": "base ultimate loss",
        "reserve_adjustment": "reserve adjustment",
        "reserve_impact": "reserve impact",
        "ultimate_loss": "ultimate loss",
        "ultimate_count": "ultimate count",
        "portfolio_loss": "portfolio-factor ultimate loss",
        "loss_factor": "loss factor",
        "count_factor": "count factor",
        "portfolio_loss_factor": "portfolio loss factor",
        "portfolio_count_factor": "portfolio count factor",
        "open_development": "development on open claims",
        "incurred_development": "development on positive incurred",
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
    for assumption in (
        model.ReserveAdjustment(percent=25, through_age=24),
        model.ReserveAdjustment(percent=-20),
        model.ReserveAdjustment(per_open=500, through_age=17),
    ):
        changed = _compare(book, rows, Assumptions(reserve_adjustment=assumption))
        assert changed.totals.base_ultimate_loss == result.totals.ultimate_loss
        assert changed.totals.portfolio_loss == result.totals.portfolio_loss
        assert changed.totals.ultimate_count == result.totals.ultimate_count
        assert changed.totals.reserve_impact != 0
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


def test_reserve_correction_is_separate_from_the_age_model_and_inclusive():
    profile = model.calibrate(AGES, TRIANGLE)
    history = [
        replace(YEAR, year=1, age=36, open=0),
        replace(YEAR, year=2, age=29),
        replace(YEAR, age=17, case_reserve=120.0),
    ]
    base = model.estimate(profile, history)
    adjusted = model.estimate(
        profile, history, reserve_adjustment=model.ReserveAdjustment(percent=25, through_age=17)
    )
    assert adjusted.rows[:2] == base.rows[:2]
    last = adjusted.rows[-1]
    assert last.reserve_adjustment == 30
    assert last.ultimate_loss == base.rows[-1].ultimate_loss + 30
    assert last == replace(base.rows[-1], ultimate_loss=last.ultimate_loss, reserve_adjustment=30)
    assert adjusted.totals.loss_factor == pytest.approx(
        (base.totals.ultimate_loss + 30) / base.totals.incurred
    )
    assert model.estimate(profile, history) == base


def test_per_open_addition_with_unknown_or_zero_balance_and_releases():
    profile = model.calibrate(AGES, TRIANGLE)
    for balance in (None, 0, 120):
        account = [replace(YEAR, case_reserve=balance)]
        r = model.estimate(profile, account, reserve_adjustment=model.ReserveAdjustment(per_open=7))
        assert r.totals.reserve_adjustment == 14
    release = model.ReserveAdjustment(per_open=-0.1)
    row = replace(YEAR, open=3, case_reserve=0.30)
    assert (
        model.estimate(profile, [row], reserve_adjustment=release).totals.reserve_adjustment == -0.3
    )
    without_open = model.estimate(
        profile, [replace(YEAR, open=0)], reserve_adjustment=model.ReserveAdjustment(percent=20)
    )
    assert without_open.totals.reserve_impact == 0
    assert any("No eligible" in w for w in without_open.warnings)


@pytest.mark.parametrize(
    "values",
    [
        {"percent": -101},
        {"percent": math.nan},
        {"per_open": math.inf},
        {"through_age": 0},
        {"through_age": True},
        {"through_age": 13.5},
        {"percent": 20, "per_open": 100},
    ],
)
def test_invalid_reserve_settings(values):
    with pytest.raises(ValueError):
        model.ReserveAdjustment(**values)


@pytest.mark.parametrize(
    "year,settings",
    [
        (YEAR, {"percent": 10}),
        (YEAR, {"per_open": -1}),
        (replace(YEAR, case_reserve=5), {"per_open": -3}),
        (replace(YEAR, open=0, case_reserve=5), {}),
        (replace(YEAR, case_reserve=-2), {}),
        (replace(YEAR, case_reserve=401), {}),
        (replace(YEAR, case_reserve=math.nan), {}),
    ],
)
def test_invalid_reserve_data_rejected(year, settings):
    with pytest.raises(ValueError):
        model.estimate(
            model.calibrate(AGES, TRIANGLE),
            [year],
            reserve_adjustment=model.ReserveAdjustment(**settings),
        )


@pytest.mark.parametrize(("tail", "ultimate"), [(1, 100), (1.05, 109.50), (0.98, 96.20)])
def test_mature_year_preserves_signed_tail_without_borrowing_younger_ages(tail, ultimate):
    account = [model.AccountYear(1, 36, 100, 1, 1, case_reserve=40)]
    profile = model.calibrate(AGES, TRIANGLE, tail_incurred=tail)
    row = model.estimate(profile, account).rows[0]
    assert row.ultimate_loss == pytest.approx(ultimate)
    assert row.portfolio_loss == pytest.approx(100 * tail)
    assert row.open_development == pytest.approx(0.1 * 1000 * (tail - 1))
    assert row.incurred_development == pytest.approx(0.9 * 100 * (tail - 1))
    assert profile.by_age[36].residual == pytest.approx(0, abs=1e-10)
    correction = model.ReserveAdjustment(percent=25)
    adjusted = model.estimate(profile, account, reserve_adjustment=correction).rows[0]
    assert adjusted.base_ultimate_loss == row.ultimate_loss
    assert adjusted.ultimate_loss == pytest.approx(ultimate + 10)
    if tail == 1:
        study = model.calibrate(AGES, TRIANGLE, sparse_method="pooled")
        assert model.estimate(study, account).totals.ultimate_loss == pytest.approx(176.436781609)


@pytest.mark.parametrize("opens", [0, 1, 4, 9, 10])
def test_sparse_rates_reconcile_after_late_and_closed_costs(opens):
    years = (replace(TRIANGLE[0], open=(3, 1, opens)), *TRIANGLE[1:])
    profile = model.calibrate(
        AGES, years, tail_incurred=1.08, tail_count=1.02, closed_load=0.01, late_relativity=1.2
    )
    age = profile.by_age[36]
    severity = 1080 / 10.2
    balance = 80 - severity * (0.01 * (10 - opens) + 1.2 * 0.2)
    assert age.incurred_rate * 1000 == pytest.approx((1 - opens / 10) * balance)
    assert age.open_development * severity * opens == pytest.approx(opens / 10 * balance)
    assert age.residual == pytest.approx(0, abs=1e-10)
    assert profile.at_age(30).incurred_rate == pytest.approx(
        (profile.at_age(24).incurred_rate + age.incurred_rate) / 2
    )
    if not opens:
        assert age.open_development == 0
        assert not any("unallocated" in w for w in profile.warnings)


def test_ten_year_caution_is_based_on_portfolio_support_and_valuation_age():
    account = [model.AccountYear(1, 125, 100, 1, 1)]
    for last in (108, 120, 132):
        profile = model.calibrate((12, 24, last), TRIANGLE)
        assert any("10 years" in w for w in profile.warnings) == (last >= 120)
        warnings = [w for w in model.estimate(profile, account).warnings if "10 years" in w]
        assert len(warnings) == 1 and "with caution" in warnings[0]
    years = (replace(TRIANGLE[0], open=(3, 1, 10)), *TRIANGLE[1:])
    supported = model.calibrate((12, 24, 120), years)
    assert not any("10 years" in w for w in model.estimate(supported, account).warnings)


def test_five_and_ten_year_histories_with_one_last_open_claim():
    book = read_book_csv(
        *[
            EXAMPLES / f"book_{key}.csv"
            for key in ("incurred", "open_counts", "reported_counts", "exposure")
        ]
    )
    opens = book.open_counts.values.copy()
    opens[0, -1] = 1
    book = replace(book, open_counts=replace(book.open_counts, values=opens))
    years = read_account_csv(EXAMPLES / "account_history.csv")
    for length in (5, 10):
        rows = replace(
            years,
            origin=book.origins[-length:],
            age=book.ages[:length][::-1],
            account=np.zeros(length, dtype=int),
            incurred=np.full(length, 100_000.0),
            reported=np.full(length, 5.0),
            open=np.ones(length),
            exposure=None,
            case_reserve=None,
        )
        current = _compare(book, rows, Assumptions())
        original = _compare(book, rows, Assumptions(sparse_method="pooled"))
        assert current.rows[-5:] == original.rows[-5:]
        if length == 10:
            assert current.rows[0].ultimate_loss == 100_000
            assert original.rows[0].ultimate_loss > 100_000
            assert current.rows[1:] == original.rows[1:]


def test_pool_excludes_residual_at_zero_support_and_keeps_signed_development():
    triangle = (replace(TRIANGLE[0], open=(3, 1, 0)), *TRIANGLE[1:])
    profile = model.calibrate(
        AGES, triangle, tail_incurred=1.1, closed_load=0.3, sparse_method="pooled"
    )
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
    negative = model.calibrate(AGES, TRIANGLE, closed_load=2, minimum_support=1)
    row = model.estimate(negative, [model.AccountYear(2, 24, 50, 1, 1)]).rows[0]
    assert row.floored and row.ultimate_loss == 0 and row.open_development < 0
    changed = model.estimate(
        negative,
        [model.AccountYear(2, 24, 50, 1, 1)],
        reserve_adjustment=model.ReserveAdjustment(per_open=5000),
    ).rows[0]
    assert changed.base_ultimate_loss == 0
    assert changed.reserve_impact == pytest.approx(
        50 + row.open_development + row.unreported + 5000
    )
    assert 0 < changed.reserve_impact < changed.reserve_adjustment
    assert not changed.floored


def test_zero_counts_exposure_fallback_and_age_boundaries():
    profile = model.calibrate(AGES, TRIANGLE)
    blank = model.AccountYear(3, 12, 0.0, 0, 0, 20.0)
    pooled = model.estimate(profile, [blank])
    assert pooled.totals.loss_factor is None and pooled.totals.count_factor is None
    assert pooled.totals.ultimate_loss == pooled.totals.ultimate_count == 0
    assert any("no exposure" in warning for warning in pooled.warnings)
    exposed = model.calibrate(AGES, [replace(y, exposure=100) for y in TRIANGLE])
    assert model.estimate(exposed, [blank]).totals.ultimate_loss > 0
    with pytest.raises(ValueError, match="expected reports"):
        model.estimate(exposed, [replace(blank, exposure=0)], credibility=0)
    beyond = model.estimate(profile, [replace(YEAR, age=37)], policy_year=True)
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
        model.estimate(model.calibrate(AGES, TRIANGLE), rows)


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
        model.calibrate(AGES, (replace(TRIANGLE[0], **bad), *TRIANGLE[1:]))


def test_csv_example_runs_without_site_packages():
    demo = subprocess.run(
        [sys.executable, "-S", str(ROOT / "tools" / "try_example.py")],
        capture_output=True,
        check=True,
        text=True,
    )
    assert "2,475,815.64" in demo.stdout and "2,671,977.26" in demo.stdout


def test_shipped_reserve_lever_and_legacy_csv(tmp_path):
    with zipfile.ZipFile(ROOT / "downloads/account-level-ldf.zip") as archive:
        archive.extractall(tmp_path)
    folder = tmp_path / "account-level-ldf"
    for shipped, source in (
        ("account_level_ldf.py", ROOT / "src/ldf/account_level_ldf.py"),
        ("try_example.py", ROOT / "tools/try_example.py"),
        ("examples/account_history.csv", EXAMPLES / "account_history.csv"),
    ):
        assert (folder / shipped).read_text() == source.read_text()

    command = [sys.executable, "-S", str(folder / "try_example.py")]
    percent = [*command, "--reserve-percent", "20", "--reserve-through-age", "24"]
    out = subprocess.run(percent, capture_output=True, check=True, text=True).stdout
    assert "+19,548.16" in out and "2,495,363.80" in out and "2,671,977.26" in out

    account = folder / "examples/account_history.csv"
    lines = account.read_text().splitlines()
    account.write_text("\n".join(line.rsplit(",", 1)[0] for line in lines))
    per_open = [*command, "--reserve-per-open", "500", "--reserve-through-age", "24"]
    out = subprocess.run(per_open, capture_output=True, check=True, text=True).stdout
    assert "+2,500.00" in out and "2,478,315.64" in out
    missing = subprocess.run(percent, capture_output=True, text=True)
    assert missing.returncode and "2024 needs a booked case reserve" in missing.stderr


def test_compounded_links_on_an_uneven_grid_and_signed_open_development():
    profile = model.calibrate((6, 15, 39), TRIANGLE, minimum_support=1, closed_load=0.1)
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
    portfolio = model.calibrate(
        (12, 24),
        (
            model.PortfolioYear(1, (100, 81), (10, 10), (2, 1)),
            model.PortfolioYear(2, (100,), (10,), (2,)),
        ),
    )
    assert portfolio.at_age(18).loss_factor == pytest.approx(0.9)
    with pytest.raises(ValueError, match="positive"):
        model.Interval(12, 17, 24).factor(0.0, 1.0)


def test_partial_links_chain_exactly_across_one_or_several_intervals():
    profile = model.calibrate(AGES, TRIANGLE, tail_incurred=1.1, tail_count=1.01)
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
    command = [sys.executable, "-S", str(ROOT / "tools" / "try_example.py"), str(tmp_path)]
    demo = subprocess.run([*command, "--age", "17"], capture_output=True, check=True, text=True)
    assert "1.431212" in demo.stdout and "1.143755" in demo.stdout
    opened = tmp_path / "book_open_counts.csv"
    opened.write_text(opened.read_text().replace("12,24,", "12,23,", 1))
    invalid = subprocess.run([*command, "--age", "17"], capture_output=True, text=True)
    assert invalid.returncode != 0 and "must match" in invalid.stderr
