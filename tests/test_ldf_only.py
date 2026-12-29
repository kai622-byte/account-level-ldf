"""Regression checks for the standalone Python and offline HTML calculators."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

DOWNLOADS = Path(__file__).resolve().parents[1] / "downloads"


@pytest.fixture
def calculator(monkeypatch):
    monkeypatch.syspath_prepend(DOWNLOADS)
    import ldf_only

    return ldf_only


def test_blended_severity_and_trend(calculator):
    years = [
        calculator.Year(2026, 50_000, 8, 2, 1.25),
        calculator.Year(2025, 80_000, 10, 1.25, 1.25),
    ]
    result = calculator.estimate(years, 30_000, severity_trend=0.25, credibility=15)
    # 5 + 10 claims determine credibility. Trend reduces the severity denominator to 5 + 8.
    assert result.own_severity == pytest.approx(10_000)
    assert result.own_weight == pytest.approx(0.5)
    assert result.severity == pytest.approx(20_000)
    assert [r.severity for r in result.years] == pytest.approx([20_000, 16_000])
    assert [r.ultimate_loss for r in result.years] == pytest.approx([150_000, 120_000])
    assert result.ultimate_loss == pytest.approx(270_000)
    assert result.ldf_ultimate == pytest.approx(200_000)
    assert not result.warnings


def test_single_year_without_outside_severity_returns_plain_ldf(calculator):
    result = calculator.estimate([calculator.Year(2026, 120_000, 10, 1.6, 1.18)])
    assert result.own_weight == 1
    assert result.ultimate_loss == pytest.approx(192_000)
    assert "One year" in result.warnings[0]


def test_no_reports_warns_even_with_outside_severity(calculator):
    result = calculator.estimate([calculator.Year(2026, 0, 0, 1.6, 1.18)], 25_000)
    assert result.own_severity is None
    assert result.own_weight == result.ultimate_loss == 0
    assert "No reported claims in 2026" in result.warnings[0]


@pytest.mark.parametrize(
    "rows, options",
    [
        ([], {}),
        ([(2026, 10, 1, 1, 1)] * 2, {}),
        ([(2026, 10, 0, 1, 1)], {}),
        ([(2026, 10, 1, 0, 1)], {}),
        ([(2026, 10, 1, 1, float("nan"))], {}),
        ([(2026, 10, 1, 1, 1)], {"severity_trend": -1}),
        ([(2026, 10, 1, 1, 1)], {"outside_severity": -1}),
        ([(2026, 10, 1, 1, 1)], {"credibility": 0}),
    ],
)
def test_rejects_invalid_inputs(calculator, rows, options):
    with pytest.raises(ValueError):
        calculator.estimate([calculator.Year(*row) for row in rows], **options)


@pytest.mark.skipif(shutil.which("node") is None, reason="HTML parity requires Node.js")
@pytest.mark.parametrize("outside", [None, 25_000])
def test_html_matches_python(calculator, outside):
    rows = [(2024, 180_000, 11, 1.25, 1.05), (2025, 0, 0, 1.4, 1.1), (2026, 120_000, 10, 1.6, 1.18)]
    years = [calculator.Year(*row) for row in rows]
    result = calculator.estimate(years, outside, severity_trend=0.03, credibility=50)
    html = (DOWNLOADS / "ldf-only-calculator.html").read_text(encoding="utf-8")
    engine = html.split("/*calc-start*/")[1].split("/*calc-end*/")[0]
    inputs = [dict(year=y, I=i, n=n, f=f, g=g) for y, i, n, f, g in rows]
    script = engine + "console.log(JSON.stringify(calc(...JSON.parse(process.argv[1]))));"
    data = json.dumps([inputs, outside, 0.03, 50])
    actual = json.loads(subprocess.check_output(["node", "-e", script, data], text=True))
    assert not actual["errors"]
    assert actual["notes"] == list(result.warnings)
    assert actual["ultimate"] == pytest.approx(result.ultimate_loss)
    assert actual["ldf"] == pytest.approx(result.ldf_ultimate)
    assert actual["Z"] == pytest.approx(result.own_weight)
    for got, row in zip(actual["years"], result.years, strict=True):
        assert got == pytest.approx(
            dict(
                year=row.year,
                claims=row.ultimate_claims,
                severity=row.severity,
                ultimate=row.ultimate_loss,
                ldf=row.ldf_ultimate,
            )
        )
