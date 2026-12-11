import numpy as np
import pytest

from ldf.features.filings import ParseError, parse_statement
from ldf.features.filings.parse import (
    blocks,
    number,
    parse_part1,
    parse_part5,
    parse_triangle_part,
    statement_header,
)

YEAR = 2025
N_YEARS = 3


def cell(frame, measure, accident, valuation):
    rows = frame[
        (frame["measure"] == measure)
        & (frame["accident_year"] == accident)
        & (frame["valuation_year"] == valuation)
    ]
    assert len(rows) == 1
    return rows["value"].iloc[0]


def test_number_reads_commas_parentheses_decimals_and_blank_cells():
    assert number("1,157,523") == 1157523
    assert number("(2,087)") == -2087
    assert number("71.5") == 71.5
    assert number("000") == 0
    assert np.isnan(number("XXX"))


def test_statement_header_gives_the_year_and_the_company(page):
    assert statement_header(page("5H")) == (2025, "EXAMPLE INSURANCE COMPANY")


def test_a_row_block_ends_where_the_row_numbers_start_again(page):
    found = blocks(page("1H").splitlines())
    assert [b.values.shape for b in found] == [(5, 12), (5, 13), (5, 11)]
    assert found[0].labels == ("Prior", "2023", "2024", "2025", "Totals")


def test_dotted_fillers_do_not_merge_with_the_numbers_beside_them(page):
    block = blocks(page("1H").splitlines())[0]
    assert block.values[0, 9] == -2
    assert block.values[0, 10] == 110
    assert block.values[1, 6] == 10
    assert block.values[1, 9] == 7


def test_part_1_labels_all_36_columns_for_every_row(page):
    frame = parse_part1(page("1H"), YEAR, N_YEARS)
    assert len(frame) == 4 * 36
    row = frame[frame["accident_year"] == "2023"].set_index("column")["value"]
    assert row[1] == 5000 and row[12] == 140 and row[25] == 12
    assert row[29] == 27.0 and row[34] == 25.2
    prior = frame[frame["accident_year"] == "Prior"].set_index("column")["value"]
    assert np.isnan(prior[1]) and prior[22] == -69 and prior[25] == 400


def test_triangle_part_takes_the_occurrence_section_among_other_lines_on_the_page(page):
    triangle, extra = parse_triangle_part(page("2H"), "2H", YEAR, N_YEARS)
    assert cell(triangle, "incurred_net", "2023", 2023) == 1000
    assert cell(triangle, "incurred_net", "2024", 2025) == 1180
    assert cell(triangle, "incurred_net", "Prior", 2024) == 5100
    assert len(triangle) == 3 + 3 + 2 + 1
    one_year = extra[extra["label"] == "one_year_development"].set_index("accident_year")
    assert one_year.loc["2024", "value"] == -20
    assert np.isnan(one_year.loc["2025", "value"])


def test_part_3_also_returns_the_closed_claim_counts(page):
    triangle, extra = parse_triangle_part(page("3H"), "3H", YEAR, N_YEARS)
    assert cell(triangle, "paid_net", "Prior", 2023) == 0
    assert cell(triangle, "paid_net", "2025", 2025) == 90
    counts = extra.pivot(index="accident_year", columns="label", values="value")
    assert counts.loc["2023", "closed_with_payment"] == 45
    assert counts.loc["2025", "closed_without_payment"] == 51


def test_part_5_returns_the_three_count_sections(page):
    frame = parse_part5(page("5H"), YEAR, N_YEARS)
    assert set(frame["measure"]) == {"closed_with_payment", "outstanding", "reported"}
    assert cell(frame, "closed_with_payment", "2024", 2025) == 33
    assert cell(frame, "outstanding", "2023", 2023) == 50
    assert cell(frame, "reported", "2024", 2025) == 150


def test_a_page_from_another_statement_year_is_refused(pages):
    with pytest.raises(ParseError, match="2025 statement"):
        parse_statement(pages, "example", 2024, N_YEARS)


def test_column_years_that_do_not_match_the_statement_are_refused(page):
    text = page("5H").replace("\n2024\n", "\n2022\n")
    with pytest.raises(ParseError, match="column years"):
        parse_part5(text, YEAR, N_YEARS)


def test_a_filled_cell_below_the_diagonal_is_refused(page):
    text = page("4H").replace("4. 2025 XXX XXX 800", "4. 2025 XXX 750 800")
    with pytest.raises(ParseError, match="filled"):
        parse_triangle_part(text, "4H", YEAR, N_YEARS)


def test_a_page_without_the_occurrence_section_is_refused(pages):
    pages["4H"] = pages["4H"].replace("SECTION 1 - OTHER LIABILITY - OCCURRENCE", "SECTION 1")
    with pytest.raises(ParseError, match="does not hold"):
        parse_statement(pages, "example", YEAR, N_YEARS)


def test_parse_statement_keys_every_row_by_carrier_and_statement_year(extracted):
    assert set(extracted.triangles["carrier"]) == {"example"}
    assert set(extracted.columns["statement_year"]) == {2025}
    years = extracted.triangles[extracted.triangles["accident_year"] != "Prior"]
    assert set(years["development_year"]) == {1, 2, 3}
