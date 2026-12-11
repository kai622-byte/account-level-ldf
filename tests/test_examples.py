from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from ldf.features.calculator import (
    WITH_EXPOSURE,
    WITHOUT_EXPOSURE,
    Assumptions,
    compute,
    read_account_csv,
    read_book_csv,
    read_book_workbook,
)
from ldf.features.development import calibrate
from ldf.features.estimators import EstimatorSettings, estimate
from ldf.features.study import MONEY_UNIT, example_observation
from ldf.shared import AccountRows

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def _book_from_csv():
    return read_book_csv(
        EXAMPLES / "book_incurred.csv",
        EXAMPLES / "book_open_counts.csv",
        EXAMPLES / "book_reported_counts.csv",
        EXAMPLES / "book_exposure.csv",
    )


def test_example_files_run_end_to_end_and_csv_and_workbook_agree():
    account = read_account_csv(EXAMPLES / "account_history.csv")
    from_csv = compute(_book_from_csv(), account)
    from_workbook = compute(read_book_workbook(EXAMPLES / "book_triangles.xlsx"), account)
    assert from_csv.mode == WITH_EXPOSURE
    assert len(from_csv.rows) == 5
    np.testing.assert_allclose(from_csv.rows["ultimate loss"], from_workbook.rows["ultimate loss"])
    np.testing.assert_allclose(
        from_csv.rows["ultimate count"], from_workbook.rows["ultimate count"]
    )


@pytest.mark.parametrize("with_exposure", [True, False])
def test_example_files_reproduce_the_study_estimator_on_the_simulated_account(with_exposure):
    observation, account_id = example_observation()
    rows = observation.rows
    mine = rows.account == account_id
    study_rows = AccountRows(
        account=rows.account[mine],
        origin=rows.origin[mine],
        age=rows.age[mine],
        incurred=rows.incurred[mine],
        reported=rows.reported[mine],
        open=rows.open[mine],
        exposure=rows.exposure[mine] if with_exposure else None,
    )
    study = estimate("status", calibrate(observation.book), study_rows, EstimatorSettings())
    account = read_account_csv(EXAMPLES / "account_history.csv")
    if not with_exposure:
        account = replace(account, exposure=None)
    result = compute(_book_from_csv(), account, Assumptions())
    assert result.mode == (WITH_EXPOSURE if with_exposure else WITHOUT_EXPOSURE)
    np.testing.assert_allclose(result.rows["ultimate loss"], study.loss * MONEY_UNIT, rtol=1e-6)
    np.testing.assert_allclose(result.rows["ultimate count"], study.count, rtol=1e-6)
