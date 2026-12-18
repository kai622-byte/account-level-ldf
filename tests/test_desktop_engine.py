"""The offline desktop engine must agree with the Python module field by field."""

import json
import shutil
import subprocess
from dataclasses import asdict, replace
from pathlib import Path

import pytest

from ldf import account_level_ldf as model

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="Desktop parity tests require Node.js")
ENGINE = (ROOT / "desktop" / "engine.js").read_text()
RUN = """
const {ages, years, fit, rows, options} = JSON.parse(require("fs").readFileSync(0, "utf8"));
try {
  const profile = LDF.calibrate(ages, years, fit);
  const result = LDF.estimate(profile, rows, options);
  const factors = rows.map(r => profile.at_age(r.age));
  const links = profile.link_ratios(ages[0], 17);
  console.log(JSON.stringify({profile, result, factors, links}));
} catch (error) {
  console.log(JSON.stringify({error: error.message}));
}
"""
AGES = (12, 24, 36)
TRIANGLE = (
    model.PortfolioYear(1, (500, 800, 1000), (8, 10, 10), (3, 1, 0)),
    model.PortfolioYear(2, (500, 800), (8, 10), (5, 3)),
    model.PortfolioYear(3, (550,), (8,), (4,)),
)
ROW = model.AccountYear(3, 12, 400, 8, 2)


def _desktop(rows, *, ages=AGES, years=TRIANGLE, fit=None, **options):
    data = dict(ages=ages, years=years, fit=fit or {}, rows=rows, options=options)
    run = subprocess.run(
        [NODE, "-e", ENGINE + RUN],
        input=json.dumps(data, default=asdict),
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(run.stdout)


def _factors(age):
    return {**asdict(age), "reported_share": age.reported_share}


def _check_totals(actual, row):
    expected = {
        **asdict(row),
        "reserve_impact": row.reserve_impact,
        "loss_factor": row.loss_factor,
        "count_factor": row.count_factor,
    }
    assert actual.keys() == expected.keys()
    for key, value in expected.items():
        if value is None or isinstance(value, bool):
            assert actual[key] is value
        else:
            assert actual[key] == pytest.approx(value, rel=1e-11, abs=1e-8)


def _compare(rows, *, ages=AGES, years=TRIANGLE, fit=None, **options):
    profile = model.calibrate(ages, years, **(fit or {}))
    expected = model.estimate(profile, rows, **options)
    got = _desktop(rows, ages=ages, years=years, fit=fit, **options)
    assert "error" not in got, got
    fitted = got["profile"]
    assert fitted["ages"] == list(ages)
    assert fitted["warnings"] == list(profile.warnings)
    for k, value in profile.by_age.items():
        assert fitted["by_age"][str(k)] == pytest.approx(_factors(value), rel=1e-11, abs=1e-8)
    for k, value in profile.by_year.items():
        year = fitted["by_year"][str(k)]
        assert year["reported"] == list(value.reported)
        assert year["frequency"] == pytest.approx(value.frequency)
        assert year["severity"] == pytest.approx(value.severity, rel=1e-11)
    assert got["links"] == pytest.approx(profile.link_ratios(ages[0], 17), rel=1e-11)
    for row, factors in zip(rows, got["factors"], strict=True):
        assert factors == pytest.approx(_factors(profile.at_age(row.age)), rel=1e-11, abs=1e-8)
    result = got["result"]
    assert result["mode"] == expected.mode
    assert result["warnings"] == list(expected.warnings)
    for actual, row in zip(result["rows"], expected.rows, strict=True):
        _check_totals(actual, row)
    _check_totals(result["totals"], expected.totals)


def test_desktop_example(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT))
    from tools.try_example import load_account, load_portfolio

    ages, years = load_portfolio(ROOT / "examples")
    rows = load_account(ROOT / "examples")
    _compare(rows, ages=ages, years=years)
    _compare(
        rows,
        ages=ages,
        years=years,
        reserve_adjustment=model.ReserveAdjustment(percent=20, through_age=24),
    )
    _compare(
        [replace(row, age=row.age + 5) for row in rows],
        ages=ages,
        years=years,
        credibility=5,
        policy_year=True,
        fit=dict(tail_incurred=1.01, tail_count=1.01, closed_load=0.02, late_relativity=0.9),
        reserve_adjustment=model.ReserveAdjustment(percent=-15, through_age=17),
    )


def test_desktop_youngest_age_warning_matches_python():
    years = (
        model.PortfolioYear(1, (153, 306), (10, 10), (1, 0)),
        model.PortfolioYear(2, (153,), (10,), (1,)),
    )
    rows = [model.AccountYear(2, 12, 20, 1, 1)]
    ages = (12, 24)
    profile = model.calibrate(ages, years)
    warning = next(w for w in profile.warnings if "no earlier age" in w)
    desktop = _desktop(rows, ages=ages, years=years)
    assert desktop["profile"]["warnings"].count(warning) == 1
    assert desktop["result"]["warnings"].count(warning) == 1
    assert desktop["result"]["totals"]["ultimate_loss"] == 173
    assert desktop["result"]["totals"]["portfolio_loss"] == 40
    supported = _desktop(rows, ages=ages, years=years, fit=dict(minimum_support=2))
    assert not any("no earlier age" in w for w in supported["result"]["warnings"])


@pytest.mark.parametrize("method", ["same_age", "pooled"])
@pytest.mark.parametrize("opens", [0, 1, 10])
def test_desktop_mature_age_caution_and_split(method, opens):
    _compare(
        [model.AccountYear(1, 125, 100, 1, 1), model.AccountYear(2, 63, 200, 2, 1)],
        ages=(12, 24, 120),
        years=(replace(TRIANGLE[0], open=(3, 1, opens)), *TRIANGLE[1:]),
        fit=dict(sparse_method=method, tail_incurred=1.05),
        reserve_adjustment=model.ReserveAdjustment(per_open=25),
    )


def test_desktop_pooled_ages_and_reserve_limits():
    _compare(
        [replace(ROW, year=1, age=42), replace(ROW, age=17, open=3, case_reserve=0.3)],
        ages=(6, 15, 39),
        reserve_adjustment=model.ReserveAdjustment(per_open=-0.1, through_age=17),
    )
    _compare(
        [model.AccountYear(3, 12, 0, 0, 0, 20)],
        reserve_adjustment=model.ReserveAdjustment(percent=10),
    )
    _compare(
        [replace(ROW, year=1, age=17), replace(ROW, age=17)],
        fit=dict(late_relativity=1.20357629337, closed_load=0.3),
    )
    for amount in (0, 5000):
        _compare(
            [model.AccountYear(2, 24, 50, 1, 1)],
            fit=dict(minimum_support=1, closed_load=2),
            reserve_adjustment=model.ReserveAdjustment(per_open=amount),
        )


@pytest.mark.parametrize(
    "rows,options",
    [
        ([ROW, ROW], {}),
        ([replace(ROW, age=11)], {}),
        ([replace(ROW, open=9)], {}),
        ([replace(ROW, case_reserve=401)], {}),
        ([ROW], {"fit": {"tail_count": 0.9}}),
        ([ROW], {"fit": {"sparse_method": "unsupported"}}),
        ([ROW], {"ages": (12, 24, 24)}),
        ([ROW], {"years": (replace(TRIANGLE[0], open=(1,)), *TRIANGLE[1:])}),
        ([ROW], {"reserve_adjustment": {"percent": 10}}),
        ([ROW], {"reserve_adjustment": {"percent": 10, "per_open": 1}}),
        ([ROW], {"reserve_adjustment": {"percent": -101}}),
        ([ROW], {"reserve_adjustment": {"through_age": 14.5}}),
        ([replace(ROW, case_reserve=5)], {"reserve_adjustment": {"per_open": -3}}),
    ],
)
def test_desktop_rejects_bad_inputs(rows, options):
    actual = _desktop(rows, **options)
    with pytest.raises(ValueError) as error:
        profile = model.calibrate(
            options.get("ages", AGES), options.get("years", TRIANGLE), **options.get("fit", {})
        )
        rule = model.ReserveAdjustment(**options.get("reserve_adjustment", {}))
        model.estimate(profile, rows, reserve_adjustment=rule)
    assert actual == {"error": str(error.value)}
