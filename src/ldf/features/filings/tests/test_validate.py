import pandas as pd
import pytest

from ldf.features.filings import (
    Extracted,
    ValidationError,
    combine,
    parse_statement,
    pooling_percentage,
    reconciliation_text,
    require_pass,
    validate,
)

YEAR = 2025
N_YEARS = 3


def changed(extracted, measure, accident, valuation, value) -> Extracted:
    triangles = extracted.triangles.copy()
    rows = (
        (triangles["measure"] == measure)
        & (triangles["accident_year"] == accident)
        & (triangles["valuation_year"] == valuation)
    )
    assert rows.sum() == 1
    triangles.loc[rows, "value"] = value
    return Extracted(columns=extracted.columns, triangles=triangles)


def failed(table) -> list[str]:
    return list(table.loc[table["outcome"] != "pass", "check"])


def test_a_consistent_statement_passes_every_check(extracted):
    table = validate(extracted)
    assert failed(table) == []
    require_pass(table)


def test_an_outstanding_count_above_the_reported_count_fails(extracted):
    table = validate(changed(extracted, "outstanding", "2023", 2024, 131))
    assert "part 5H: outstanding count at most the reported count" in failed(table)
    with pytest.raises(ValidationError, match="outstanding count"):
        require_pass(table)


def test_paid_above_case_incurred_fails(extracted):
    table = validate(changed(extracted, "paid_net", "2024", 2024, 501))
    assert any("case-incurred" in name for name in failed(table))


def test_a_latest_count_that_disagrees_with_part_1_fails(extracted):
    table = validate(changed(extracted, "reported", "2025", 2025, 121))
    assert "part 1H column 12 against part 5H section 3, latest year" in failed(table)


def test_a_reserve_gap_passes_only_with_the_disclosed_tabular_discount(extracted):
    columns = extracted.columns.copy()
    rows = (
        (columns["part"] == "1H")
        & (columns["accident_year"] == "Prior")
        & (columns["column"] == 15)
    )
    assert rows.sum() == 1
    columns.loc[rows, "value"] -= 10
    net = Extracted(columns=columns, triangles=extracted.triangles)
    assert any("bulk and IBNR" in name for name in failed(validate(net)))
    discounts = pd.DataFrame(
        [
            {
                "carrier": "example",
                "statement_year": YEAR,
                "case_discount": 0.0,
                "ibnr_discount": 10_000.0,
            }
        ]
    )
    assert failed(validate(net, discounts)) == []


def test_the_same_cell_must_agree_between_statements(extracted, pages):
    later = {part: text.replace("YEAR 2025", "YEAR 2026") for part, text in pages.items()}
    for old, new in (("2025", "2026"), ("2024", "2025"), ("2023", "2024")):
        later = {part: text.replace(f"\n{old}\n", f"\n{new}\n") for part, text in later.items()}
        later = {part: text.replace(f". {old}", f". {new}") for part, text in later.items()}
    shifted = parse_statement(later, "example", 2026, N_YEARS)
    both = combine([parse_statement(pages, "example", YEAR, N_YEARS), shifted])
    table = validate(both)
    across = table[table["check"].str.contains("two or more statements")]
    assert (across["cells"] == 3).all()
    assert (across["outcome"] != "pass").any()


def test_pooling_percentage_is_reported_by_statement(extracted):
    pooling = pooling_percentage(extracted.columns)
    assert pooling.loc[0, "lowest"] == 25.2 and pooling.loc[0, "highest"] == 25.2


def test_the_reconciliation_text_counts_checks_and_failures(extracted):
    table = validate(changed(extracted, "outstanding", "2023", 2024, 131))
    text = reconciliation_text(table, extracted)
    assert f"{len(table)} checks, {len(failed(table))} failed." in text
    assert failed(table)
    assert "FAIL" in text
