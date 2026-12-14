import io
from pathlib import Path

import pandas as pd
import streamlit as st

from ldf.features.calculator import (
    WITH_EXPOSURE,
    Assumptions,
    InputError,
    account_from_frame,
    compute,
    export_workbook,
    read_book_csv,
    read_book_workbook,
)
from ldf.features.calculator.display import styled

EXAMPLES = Path(__file__).resolve().parents[4] / "examples"
RESULT_COLUMNS = [
    "accident year",
    "age",
    "reported incurred",
    "reported count",
    "open count",
    "ultimate loss",
    "ultimate count",
    "loss factor",
    "portfolio loss factor",
    "count factor",
    "portfolio count factor",
]
SPLIT_COLUMNS = [
    "accident year",
    "reported",
    "development on open claims",
    "development on closed claims",
    "not-yet-reported claims",
    "ultimate loss",
]


def _book():
    source = st.radio(
        "Portfolio triangles", ["Example files", "One workbook", "Three CSV files"], horizontal=True
    )
    if source == "Example files":
        return read_book_csv(
            EXAMPLES / "book_incurred.csv",
            EXAMPLES / "book_open_counts.csv",
            EXAMPLES / "book_reported_counts.csv",
            EXAMPLES / "book_exposure.csv",
        )
    if source == "One workbook":
        workbook = st.file_uploader(
            "Workbook with sheets incurred, open_counts, reported_counts and optionally exposure",
            type=["xlsx"],
        )
        if workbook is None:
            st.info("Upload the portfolio workbook to continue.")
            st.stop()
        return read_book_workbook(workbook)
    columns = st.columns(4)
    names = ("incurred", "open counts", "reported counts", "exposure (optional)")
    files = [
        column.file_uploader(f"Portfolio {name}", type=["csv"], key=f"portfolio {name}")
        for column, name in zip(columns, names, strict=True)
    ]
    if any(f is None for f in files[:3]):
        st.info("Upload the three portfolio triangles to continue.")
        st.stop()
    return read_book_csv(*files)


def _account():
    st.caption(
        "Enter the actual age in whole months. For example, age 17 uses the 12- and "
        "24-month factors when those are the adjacent portfolio ages."
    )
    source = st.radio(
        "Account rows", ["Example account", "Upload CSV", "Type rows"], horizontal=True
    )
    if source == "Example account":
        return account_from_frame(pd.read_csv(EXAMPLES / "account_history.csv"))
    if source == "Upload CSV":
        upload = st.file_uploader(
            "Account CSV: accident_year, age, reported_incurred, reported_count, open_count, "
            "and optionally exposure",
            type=["csv"],
            key="account csv",
        )
        if upload is None:
            st.info("Upload the account rows to continue.")
            st.stop()
        return account_from_frame(pd.read_csv(upload))
    text = st.text_area(
        "Account rows as CSV",
        value=(EXAMPLES / "account_history.csv").read_text(),
        height=180,
    )
    return account_from_frame(pd.read_csv(io.StringIO(text)))


def _assumptions() -> Assumptions:
    default = Assumptions()
    with st.sidebar:
        st.header("Assumptions")
        tail_incurred = st.number_input(
            "Incurred tail factor",
            value=default.tail_incurred,
            min_value=0.5,
            step=0.001,
            format="%.4f",
        )
        tail_count = st.number_input(
            "Count tail factor",
            value=default.tail_count,
            min_value=0.5,
            step=0.0001,
            format="%.5f",
        )
        closed_load = st.number_input(
            "Closed-claim load c (units of severity)", value=default.closed_load, step=0.01
        )
        late_relativity = st.number_input(
            "Late-report severity relativity r",
            value=default.late_relativity,
            min_value=0.0,
            step=0.05,
        )
        credibility = st.number_input(
            "Credibility constant K (with exposure)",
            value=default.credibility,
            min_value=0.0,
            step=1.0,
        )
        minimum_support = st.number_input(
            "Minimum portfolio open claims per age",
            value=default.minimum_support,
            min_value=0.0,
            step=1.0,
        )
        policy_year = st.checkbox("Account rows are policy years", value=default.policy_year)
        book_basis = st.text_input("Portfolio loss basis (limit, deductible)")
        account_basis = st.text_input("Account loss basis (limit, deductible)")
    return Assumptions(
        tail_incurred=tail_incurred,
        tail_count=tail_count,
        closed_load=closed_load,
        late_relativity=late_relativity,
        credibility=credibility,
        minimum_support=minimum_support,
        policy_year=policy_year,
        book_basis=book_basis,
        account_basis=account_basis,
    )


def main() -> None:
    st.set_page_config(page_title="Account loss development", layout="wide")
    st.title("Account loss development by claim status")
    assumptions = _assumptions()
    try:
        book = _book()
        account = _account()
        result = compute(book, account, assumptions)
    except InputError as error:
        st.error(f"Cannot compute: {error}")
        st.stop()

    st.subheader("Portfolio development")
    st.dataframe(styled(result.calibration), hide_index=True)
    st.caption("Latest diagonal: the column balance holds by age, not by accident year.")
    st.dataframe(styled(result.diagonal), hide_index=True)

    if not result.interpolation.empty:
        st.subheader("Interpolated development factors")
        st.caption(
            "Each pair of links covers the months before and after the account age. "
            "Multiply them to recover the original portfolio link. The portfolio factors "
            "run from the account age to ultimate."
        )
        st.dataframe(styled(result.interpolation), hide_index=True)

    st.subheader("Account results")
    st.markdown(
        f"Estimator in force: **{result.estimator}** ({result.mode}). "
        + (
            "It applies the open-claim adjustment the simulation study selected."
            if result.adjustment_qualified
            else "No open-claim adjustment qualified in the simulation study for this mode."
        )
    )
    st.dataframe(styled(result.rows[RESULT_COLUMNS]), hide_index=True)
    totals = result.totals
    columns = st.columns(4)
    columns[0].metric("Ultimate loss", f"{totals['ultimate loss']:,.0f}")
    columns[1].metric("Ultimate count", f"{totals['ultimate count']:,.1f}")
    columns[2].metric(
        "Loss factor (total ultimate / total reported)", f"{totals['loss factor']:.3f}"
    )
    columns[3].metric(
        "Portfolio-factor ultimate loss", f"{totals['portfolio-factor ultimate loss']:,.0f}"
    )
    st.markdown("How each ultimate splits:")
    st.dataframe(styled(result.rows[SPLIT_COLUMNS]), hide_index=True)

    for warning in result.warnings:
        st.warning(warning)
    st.markdown("Assumptions in force:")
    st.dataframe(result.assumptions, hide_index=True)
    if result.mode != WITH_EXPOSURE:
        st.caption(
            "Supply exposure for the portfolio and the account to use the credibility count."
        )
    st.markdown("When the adjustment is unreliable (from the simulation study):")
    st.markdown("\n".join(f"- {item}" for item in result.limitations))
    st.download_button(
        "Export workbook",
        data=export_workbook(result, book, account),
        file_name="account-loss-development.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


main()
