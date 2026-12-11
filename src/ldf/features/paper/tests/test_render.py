import pandas as pd

from ldf.features.paper.render import (
    Column,
    estimator_gloss,
    estimator_label,
    latex_table,
    markdown_table,
    write_tables,
)

FRAME = pd.DataFrame(
    {
        "bin": ["under 0.5", "all"],
        "share": [0.1134, 1.0],
        "error": [-0.1199, -0.0004],
        "se": [0.0041, 0.0012],
        "money": [1102793.56, 551.4],
    }
)
COLUMNS = [
    Column("bin", "Bin"),
    Column("share", "Accounts, %", 1, 100),
    Column("error", "book-factor", 1, 100, True, "Error, % (se)", "se"),
    Column("money", "Incurred", 1, 1e-3),
]


def test_markdown_scales_signs_and_puts_the_standard_error_in_parentheses():
    lines = markdown_table(FRAME, COLUMNS).splitlines()
    assert lines[0] == "| Bin | Accounts, % | Error, % (se): book-factor | Incurred |"
    assert lines[2] == "| under 0.5 | 11.3 | -12.0 (0.4) | 1,102.8 |"


def test_a_value_that_rounds_to_zero_carries_no_minus_sign():
    assert markdown_table(FRAME, COLUMNS).splitlines()[3] == "| all | 100.0 | +0.0 (0.1) | 0.6 |"


def test_latex_groups_columns_sets_numbers_in_math_and_escapes_percent():
    text = latex_table(FRAME, COLUMNS)
    assert r"\begin{tabular}{lrrr}" in text
    assert r" &  & \multicolumn{1}{c}{Error, \% (se)} &  \\" in text
    assert r"\cmidrule(lr){3-3}" in text
    assert r"Bin & Accounts, \% & book-factor & Incurred \\" in text
    assert r"under 0.5 & $11.3$ & $-12.0$ ($0.4$) & $1{,}102.8$ \\" in text


def test_write_tables_saves_the_latex_and_returns_the_markdown(tmp_path):
    markdown = write_tables(tmp_path / "tables", "example", FRAME, COLUMNS)
    assert markdown == markdown_table(FRAME, COLUMNS)
    assert (tmp_path / "tables" / "example.tex").read_text() == latex_table(FRAME, COLUMNS)


def test_estimator_label_renames_only_the_code_name_that_says_book():
    assert estimator_label("book-factor") == "portfolio-factor"
    assert estimator_label("known-count") == "known-count"


def test_estimator_gloss_gives_the_code_name_beside_a_changed_label():
    assert estimator_gloss("book-factor") == "`portfolio-factor` (`book-factor` in the code)"
    assert estimator_gloss("status") == "`status`"
