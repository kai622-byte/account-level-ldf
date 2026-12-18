import io
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from ldf.features.calculator import (
    Assumptions,
    ReserveAdjustment,
    compute,
    export_workbook,
    read_account_csv,
    read_book_csv,
)

APP = Path(__file__).resolve().parents[1] / "app.py"
EXAMPLES = Path(__file__).resolve().parents[5] / "examples"


def _example_inputs():
    book = read_book_csv(
        EXAMPLES / "book_incurred.csv",
        EXAMPLES / "book_open_counts.csv",
        EXAMPLES / "book_reported_counts.csv",
        EXAMPLES / "book_exposure.csv",
    )
    return book, read_account_csv(EXAMPLES / "account_history.csv")


def _page() -> AppTest:
    at = AppTest.from_file(str(APP), default_timeout=60)
    at.run()
    return at


def _results(at: AppTest) -> pd.DataFrame | None:
    for frame in at.dataframe:
        if {"ultimate loss", "portfolio loss factor"} <= set(frame.value.columns):
            return frame.value
    return None


def _number_input(at: AppTest, label: str):
    return next(n for n in at.sidebar.number_input if n.label.startswith(label))


def _assumption(at: AppTest, name: str) -> str:
    for frame in at.dataframe:
        if "Assumption" in frame.value.columns:
            table = frame.value.set_index("Assumption")["Value"]
            return next(v for k, v in table.items() if k.startswith(name))
    raise AssertionError("no assumptions table")


def test_example_files_show_the_results_of_the_computation_entry():
    at = _page()
    assert not at.exception
    shown = _results(at)
    expected = compute(*_example_inputs()).rows
    np.testing.assert_allclose(shown["ultimate loss"], expected["ultimate loss"])
    np.testing.assert_allclose(shown["ultimate count"], expected["ultimate count"])
    np.testing.assert_allclose(shown["loss factor"], expected["loss factor"])
    assert any("status" in m.value for m in at.markdown)
    assert len(at.get("download_button")) == 1


def test_uploaded_csv_files_give_the_same_results_as_the_examples():
    at = _page()
    at.radio[0].set_value("Three CSV files").run()
    for name, file in (
        ("portfolio incurred", "book_incurred.csv"),
        ("portfolio open counts", "book_open_counts.csv"),
        ("portfolio reported counts", "book_reported_counts.csv"),
        ("portfolio exposure (optional)", "book_exposure.csv"),
    ):
        at.file_uploader(key=name).set_value((file, (EXAMPLES / file).read_bytes(), "text/csv"))
    at.run()
    at.radio[1].set_value("Upload CSV").run()
    account = (EXAMPLES / "account_history.csv").read_bytes()
    at.file_uploader(key="account csv").set_value(("account.csv", account, "text/csv")).run()
    assert not at.exception
    expected = compute(*_example_inputs()).rows
    np.testing.assert_allclose(_results(at)["ultimate loss"], expected["ultimate loss"])


def test_invalid_account_rows_show_the_blocking_message_and_no_results():
    at = _page()
    at.radio[1].set_value("Type rows").run()
    text = (
        (EXAMPLES / "account_history.csv")
        .read_text()
        .replace("2025,12,79385.27,5,3", "2025,12,79385.27,5,7")
    )
    at.text_area[0].input(text).run()
    assert at.error and "accident year 2025 exceeds the reported count" in at.error[0].value
    assert _results(at) is None


def test_blank_book_cell_shows_the_blocking_message_naming_the_cell():
    at = _page()
    at.radio[0].set_value("Three CSV files").run()
    incurred = pd.read_csv(EXAMPLES / "book_incurred.csv")
    incurred.loc[3, "24"] = np.nan
    broken = incurred.to_csv(index=False).encode()
    uploads = {
        "portfolio incurred": ("incurred.csv", broken),
        "portfolio open counts": ("open.csv", (EXAMPLES / "book_open_counts.csv").read_bytes()),
        "portfolio reported counts": (
            "rep.csv",
            (EXAMPLES / "book_reported_counts.csv").read_bytes(),
        ),
    }
    for key, (name, content) in uploads.items():
        at.file_uploader(key=key).set_value((name, content, "text/csv"))
    at.run()
    assert at.error and "accident year 2019, age 24 is blank" in at.error[0].value
    assert _results(at) is None


@pytest.mark.parametrize(
    "label, value, assumption",
    [
        ("Late-report severity relativity", 1.3, "Late-report severity relativity"),
        ("Closed-claim load", 0.05, "Closed-claim load"),
        ("Credibility constant", 2.0, "Credibility constant"),
    ],
)
def test_changing_an_assumption_changes_results_and_the_printed_assumptions(
    label, value, assumption
):
    at = _page()
    before = _results(at)["ultimate loss"].to_numpy()
    _number_input(at, label).set_value(value).run()
    after = _results(at)["ultimate loss"].to_numpy()
    assert not np.allclose(before, after)
    assert _assumption(at, assumption) == f"{value:g}"


def test_exported_workbook_holds_inputs_calibration_results_and_warnings():
    book, account = _example_inputs()
    result = compute(book, account, Assumptions(late_relativity=1.2))
    sheets = pd.read_excel(io.BytesIO(export_workbook(result, book, account)), sheet_name=None)
    for name in (
        "portfolio incurred",
        "portfolio open counts",
        "portfolio reported counts",
        "portfolio exposure",
        "account rows",
        "calibration",
        "results",
        "warnings",
        "assumptions",
        "limitations",
        "estimator",
    ):
        assert name in sheets
    np.testing.assert_allclose(sheets["results"]["ultimate loss"], result.rows["ultimate loss"])
    np.testing.assert_allclose(
        sheets["calibration"]["development per open claim d"],
        result.calibration["development per open claim d"],
    )
    assert sheets["warnings"]["warning"].tolist() == list(result.warnings)
    np.testing.assert_allclose(sheets["account rows"]["reported incurred"], account.incurred)
    assert "1.2" in sheets["assumptions"]["Value"].astype(str).tolist()


def test_sidebar_switches_reserve_basis_and_limits_the_adjustment_by_age():
    at = _page()
    _number_input(at, "Reserve adjustment (%)").set_value(20.0).run()
    _number_input(at, "Apply through age").set_value(12).run()
    assert not at.exception and not at.error
    expected = 0.2 * 69_369.89
    np.testing.assert_allclose(_results(at)["reserve impact"], [0, 0, 0, 0, expected])
    metrics = {metric.label: metric.value for metric in at.metric}
    assert metrics["Reserve impact"] == f"{expected:+,.2f}"
    assert _assumption(at, "Reserve adjustment (% of booked case reserves)") == "20"
    assert _assumption(at, "Reserve adjustment through age") == "12"
    at.sidebar.selectbox[0].select("Amount per open claim").run()
    _number_input(at, "Amount per open claim").set_value(500.0).run()
    assert not at.exception and not at.error
    np.testing.assert_allclose(_results(at)["reserve impact"], [0, 0, 0, 0, 1500])
    assert _assumption(at, "Reserve adjustment per open claim") == "500"


def test_missing_reserve_with_percentage_explains_the_missing_balance():
    at = _page()
    at.radio[1].set_value("Type rows").run()
    at.text_area[0].input(
        "accident_year,age,reported_incurred,reported_count,open_count\n2025,17,50000,4,2"
    ).run()
    assert _results(at) is not None
    _number_input(at, "Reserve adjustment (%)").set_value(10.0).run()
    assert not at.exception
    assert "2025 needs a booked case reserve" in at.error[0].value
    assert _results(at) is None


def test_workbook_audits_reserve_basis_base_estimate_and_impact():
    book, account = _example_inputs()
    adjustment = ReserveAdjustment(percent=-20, through_age=24)
    result = compute(book, account, Assumptions(reserve_adjustment=adjustment))
    sheets = pd.read_excel(io.BytesIO(export_workbook(result, book, account)), sheet_name=None)
    np.testing.assert_allclose(
        sheets["account rows"]["case reserve"], account.case_reserve.astype(float)
    )
    expected = -0.2 * (69_369.89 + 28_370.92)
    totals = sheets["totals"].set_index("item")["value"]
    assert totals["reserve adjustment"] == pytest.approx(expected)
    assert totals["ultimate loss"] - totals["base ultimate loss"] == pytest.approx(expected)
    assert sheets["results"]["reserve impact"].sum() == pytest.approx(expected)
    assumptions = sheets["assumptions"].set_index("Assumption")["Value"]
    assert float(assumptions["Reserve adjustment (% of booked case reserves)"]) == -20
    assert float(assumptions["Reserve adjustment through age (months)"]) == 24


def test_page_says_when_no_open_claim_adjustment_qualified(monkeypatch):
    import importlib

    module = importlib.import_module("ldf.features.calculator.compute")
    monkeypatch.setitem(module.SELECTED_ESTIMATOR, "with exposure", "book-factor")
    monkeypatch.setitem(module.ADJUSTMENT_QUALIFIED, "with exposure", False)
    at = _page()
    assert any("No open-claim adjustment qualified" in m.value for m in at.markdown)


def test_type_intermediate_age_and_export_split_links():
    at = _page()
    at.radio[1].set_value("Type rows").run()
    text = at.text_area[0].value.replace("2025,12,", "2025,17,")
    at.text_area[0].input(text).run()
    assert not at.exception and not at.error
    assert _results(at)["age"].iloc[-1] == 17
    assert any("17 interpolated" in w.value for w in at.warning)
    links = next(d.value for d in at.dataframe if "loss link after age" in d.value)
    assert links.iloc[0]["portfolio loss factor"] == pytest.approx(1.431212, abs=1e-6)

    book, account = _example_inputs()
    account.age[-1] = 17
    result = compute(book, account)
    saved = io.BytesIO(export_workbook(result, book, account))
    # Excel stores the example's all-zero rate as an integer.
    exported = pd.read_excel(
        saved, sheet_name="interpolated links", dtype={"rate on positive incurred": float}
    )
    pd.testing.assert_frame_equal(links, exported)
