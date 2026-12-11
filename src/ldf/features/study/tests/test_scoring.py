import numpy as np
import pandas as pd
import pytest

from ldf.features.study.report import bias_rmse
from ldf.features.study.scoring import (
    cell_scores,
    mean_signed_error,
    primary_difference,
    slope,
    with_errors,
)


def _table(errors: dict[str, list[list[float]]]) -> pd.DataFrame:
    rows = []
    for estimator, books in errors.items():
        for book, values in enumerate(books):
            for account, error in enumerate(values):
                rows.append(
                    dict(
                        run="S0",
                        band=2,
                        book=book,
                        account=account,
                        estimator=estimator,
                        estimate=1.0 + error,
                        truth=1.0,
                        expected=1.0,
                    )
                )
    return with_errors(pd.DataFrame(rows))


def test_three_hand_built_account_years_give_expected_bias_and_rmse():
    table = with_errors(
        pd.DataFrame(
            dict(
                estimator=["status"] * 3,
                estimate=[110.0, 90.0, 100.0],
                truth=[100.0, 100.0, 100.0],
                expected=[100.0, 50.0, 80.0],
            )
        )
    )
    stats = bias_rmse(table, ["estimator"]).loc["status"]
    assert stats["bias"] == pytest.approx(-0.1 / 3)
    assert stats["rmse"] == pytest.approx(np.sqrt(0.05 / 3))


def test_paired_log_ratio_and_standard_error_over_book_means():
    root2, root6 = np.sqrt(2), np.sqrt(6)
    table = _table(
        {
            "x": [[1.0, 1.0], [2.0, 0.0], [root6, 0.0]],
            "y": [[root2, root2]] * 3,
            "z": [[1.0, 1.0]] * 3,
        }
    )
    scores = cell_scores(table, "x", "y").loc[("S0", 2)]
    assert scores["score"] == pytest.approx(0.0, abs=1e-12)
    assert scores["se"] == pytest.approx(np.sqrt(0.25 / 3))
    against_z = cell_scores(table, "x", "z").loc[("S0", 2)]
    assert against_z["score"] == pytest.approx(np.log(2.0))
    assert against_z["se"] == pytest.approx(np.sqrt(0.25 / 3))
    primary = primary_difference(table, "x", "z")
    assert primary.value == pytest.approx(np.log(2.0))
    assert primary.se == pytest.approx(np.sqrt(0.25 / 3))


def test_slope_metric_recovers_a_known_linear_bias():
    positions = np.array([0.1, 0.4, 0.6, 0.9, 1.1, 1.4, 1.75, 2.5])
    rows = []
    for book in range(4):
        for account, x in enumerate(positions):
            rows.append(
                dict(
                    run="S0",
                    band=5,
                    book=book,
                    account=account,
                    estimator="known-count",
                    estimate=1.0 + 0.3 * (x - 1.0),
                    truth=1.0,
                    expected=1.0,
                    open_ratio=x,
                    reported=3.0,
                )
            )
    result = slope(with_errors(pd.DataFrame(rows)), "known-count")
    assert result.value == pytest.approx(0.3)
    assert result.se == pytest.approx(0.0, abs=1e-12)


def test_mean_signed_error_and_its_standard_error_over_books():
    table = _table({"x": [[0.1, 0.3], [-0.1, 0.1], [0.0, 0.2]]})
    result = mean_signed_error(table, "x")
    assert result.value == pytest.approx(0.1)
    book_sums = np.array([0.4, 0.0, 0.2])
    expected_var = 3 / 2 * ((book_sums - 0.1 * 2) ** 2).sum() / 6**2
    assert result.se == pytest.approx(np.sqrt(expected_var))
