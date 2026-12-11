import re
from pathlib import Path

import numpy as np
import pytest

from ldf.features.calculator import compute, read_book_csv
from ldf.features.paper.worked_account import (
    AGES,
    INCURRED_PER_CLAIM,
    OPEN,
    REPORTED,
    YEARS,
    account_rows,
    levels_table,
    pooled_ultimate_count,
    typical_incurred,
    worked_account,
    write_worked_account,
    years_table,
)

ROOT = Path(__file__).resolve().parents[5]
EXAMPLES = ROOT / "examples"
FINDINGS = ROOT / "docs" / "research" / "simulation-findings.md"


@pytest.fixture(scope="module")
def book():
    return read_book_csv(
        EXAMPLES / "book_incurred.csv",
        EXAMPLES / "book_open_counts.csv",
        EXAMPLES / "book_reported_counts.csv",
    )


@pytest.fixture(scope="module")
def results(book):
    return worked_account(book)


def test_incurred_per_claim_is_the_baseline_row_of_the_findings():
    rows = re.findall(r"^\| S0 \| (\d+) \| ([\d.]+) \| ([\d.]+) \|", FINDINGS.read_text(), re.M)
    in_findings = {int(age): (float(o), float(c)) for age, o, c in rows}
    assert in_findings == INCURRED_PER_CLAIM


def test_typical_incurred_prices_each_claim_by_status_at_the_books_severity(book):
    severity = compute(book, account_rows(np.ones(5))).diagonal.set_index("accident year")
    expected = [
        (o * INCURRED_PER_CLAIM[age][0] + (n - o) * INCURRED_PER_CLAIM[age][1])
        * severity.loc[year, "severity S"]
        for year, age, n, o in zip(YEARS, AGES, REPORTED, OPEN, strict=True)
    ]
    np.testing.assert_allclose(typical_incurred(book), expected)


def test_adjusted_development_follows_counts_and_book_development_follows_incurred(results):
    levels = levels_table(results).set_index("level")
    np.testing.assert_allclose(
        levels["adjusted_development"], levels.loc["typical", "adjusted_development"]
    )
    np.testing.assert_allclose(
        levels["book_development"] / levels.loc["typical", "book_development"], [0.5, 1.0, 2.0]
    )
    np.testing.assert_allclose(levels["book_ldf"], levels.loc["typical", "book_ldf"])


def test_the_reported_factors_at_typical_incurred(results):
    years = years_table(results["typical"])
    assert years["year"].tolist() == ["2025", "2024", "2023", "2022", "2021", "Total"]
    np.testing.assert_allclose(
        years["book_ldf"], [1.575, 1.251, 1.113, 1.048, 1.022, 1.148], atol=5e-4
    )
    np.testing.assert_allclose(
        years["adjusted_ldf"], [1.499, 1.255, 1.027, 1.010, 1.004, 1.107], atol=5e-4
    )
    np.testing.assert_allclose(
        years["pooled_unreported"].iloc[:5], [1.71, 0.56, 0.22, 0.10, 0.06], atol=5e-3
    )
    np.testing.assert_allclose(
        years["book_unreported"].iloc[:5], [1.75, 0.31, 0.22, 0.12, 0.07], atol=5e-3
    )


def test_the_reported_five_year_results_at_each_level(results):
    levels = levels_table(results).set_index("level")
    np.testing.assert_allclose(levels["adjusted_ldf"], [1.215, 1.107, 1.054], atol=5e-4)
    np.testing.assert_allclose(levels["difference"], [0.058, -0.036, -0.082], atol=5e-4)
    assert levels.loc["typical", "book_development"] == pytest.approx(163_547, abs=1)
    assert levels.loc["typical", "adjusted_development"] == pytest.approx(118_550, abs=1)


def test_the_pooled_ultimate_count_is_reported_claims_over_summed_reported_shares(results):
    rows = results["typical"].rows
    pooled = pooled_ultimate_count(results["typical"])
    assert pooled == pytest.approx(11.53, abs=5e-3)
    np.testing.assert_allclose(
        rows["not-yet-reported count"], (1 - 1 / rows["portfolio count factor"]) * pooled
    )


def test_the_total_row_is_total_ultimate_over_total_incurred(results):
    years = years_table(results["typical"])
    total, rows = years.iloc[-1], years.iloc[:-1]
    assert total["adjusted_ldf"] == pytest.approx(
        rows["adjusted_ultimate"].sum() / rows["incurred"].sum()
    )
    assert total["adjusted_ultimate"] - total["incurred"] == pytest.approx(
        total["open_development"] + total["unreported_cost"]
    )


def test_the_command_writes_its_tables(tmp_path):
    summary = write_worked_account(EXAMPLES, tmp_path)
    text = (tmp_path / "tables" / "worked-account.md").read_text()
    assert summary["tables"] == str(tmp_path / "tables" / "worked-account.md")
    assert "| typical | 1,102.8 | 1.499 | 1.255 | 1.027 | 1.010 | 1.004 |" in text
    for name in ("worked-account-years.tex", "worked-account-levels.tex"):
        assert (tmp_path / "tables" / name).read_text().startswith(r"\begin{tabular}")
