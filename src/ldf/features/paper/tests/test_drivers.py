import dataclasses

import numpy as np
import pandas as pd
import pytest

from ldf.features.development import calibrate
from ldf.features.estimators import unreported_counts
from ldf.features.paper.drivers import (
    BOOK_FACTOR,
    ESTIMATORS,
    FACTS,
    INCURRED_EDGES,
    KNOWN_COUNT,
    PARTS,
    RUN,
    STATUS,
    StoredResultsError,
    aggregate_error,
    band_table,
    bin_table,
    book_accounts,
    difference_from_stored,
    dollar_parts,
    relative_parts,
    variance_shares,
    write_drivers,
)
from ldf.features.paper.figures import scores_data, strata_data
from ldf.features.simulator import SCENARIOS
from ldf.features.study import MASTER_SEED, WITHOUT_EXPOSURE, book_seed, observe, read_accounts, run

TAIL_INCURRED = 1.002
TAIL_COUNT = 1.0005


@pytest.fixture(scope="module")
def first_book():
    return book_accounts(0, TAIL_INCURRED, TAIL_COUNT, MASTER_SEED)


def _accounts(**columns) -> pd.DataFrame:
    n = len(columns[BOOK_FACTOR])
    frame = pd.DataFrame(
        {
            "book": np.arange(n),
            "account": 0,
            "band": 5.0,
            "incurred": 10.0,
            "reported": 10.0,
            "open": 2.0,
            "implied_open": 2.0,
            "book_incurred": 10.0,
            "truth": 12.0,
            "expected": 25.0,
            "unreported_part": 0.0,
        }
    )
    return frame.assign(**columns)


def test_one_book_gives_one_row_per_account_with_five_year_sums(first_book):
    observation, truth = observe(SCENARIOS[RUN], book_seed(RUN, 0))
    assert len(first_book) == len(np.unique(observation.rows.account)) == 80
    assert first_book["reported"].sum() == observation.rows.reported.sum()
    assert first_book["truth"].sum() == pytest.approx(truth.ultimate_loss.sum())
    assert first_book["expected"].tolist() == (5 * first_book["band"]).tolist()


def test_the_parts_are_the_formulas_of_the_methodology_summed_over_accident_years(first_book):
    observation, _ = observe(SCENARIOS[RUN], book_seed(RUN, 0))
    cal = calibrate(observation.book, tail_incurred=TAIL_INCURRED, tail_count=TAIL_COUNT)
    rows = dataclasses.replace(observation.rows, exposure=None)
    i = np.searchsorted(cal.origins, rows.origin)
    k = np.searchsorted(cal.ages, rows.age)
    severity = cal.development.severity[i]
    d, share = cal.open_development[k], cal.open_share[k]
    reported_share, factor = cal.development.reported_share[k], cal.development.to_ultimate[k]
    pooled = unreported_counts(cal, rows).count
    book_count = rows.reported * (1 - reported_share) / reported_share
    by_year = pd.DataFrame(
        {
            "open_share": severity * d * (rows.open - share * rows.reported),
            "unreported": severity * (pooled - book_count),
            "incurred_per_claim": severity
            * rows.reported
            * (d * share + book_count / rows.reported)
            - (factor - 1) * rows.incurred,
        }
    )
    expected = by_year.groupby(rows.account).sum()
    parts = dollar_parts(first_book)
    for name in PARTS:
        np.testing.assert_allclose(parts[name], expected[name], rtol=1e-9, atol=1e-9)
    np.testing.assert_allclose(parts["total"], expected.sum(axis=1), rtol=1e-9, atol=1e-9)


def test_relative_incurred_is_measured_against_the_books_own_cells(first_book):
    observation, _ = observe(SCENARIOS[RUN], book_seed(RUN, 0))
    book = observation.book
    latest = pd.Series(
        [book.incurred.values[i, 9 - i] / book.reported_counts.values[i, 9 - i] for i in range(10)],
        index=book.origins,
    )
    rows = observation.rows
    expected = pd.Series(rows.reported * latest.loc[rows.origin].to_numpy()).groupby(rows.account)
    np.testing.assert_allclose(first_book["book_incurred"], expected.sum())


def test_variance_shares_sum_to_one_and_follow_the_covariance():
    accounts = _accounts(
        **{
            BOOK_FACTOR: [10.0, 10.0, 10.0, 10.0],
            KNOWN_COUNT: [11.0, 9.0, 12.0, 10.0],
            STATUS: [11.5, 9.0, 13.0, 9.5],
            "unreported_part": [0.1, -0.1, 0.2, 0.0],
        }
    )
    parts = relative_parts(accounts, BOOK_FACTOR)
    shares = variance_shares(parts)
    assert shares.sum() == pytest.approx(1.0)
    assert shares["open_share"] == pytest.approx(
        np.cov(parts["open_share"], parts["total"])[0, 1] / parts["total"].var()
    )
    np.testing.assert_allclose(parts["total"], [0.15, -0.1, 0.3, -0.05])
    np.testing.assert_allclose(parts["incurred_per_claim"], [0.09, -0.09, 0.18, 0.0])


def test_band_table_leaves_out_accounts_with_no_book_factor_estimate():
    accounts = _accounts(
        **{
            BOOK_FACTOR: [10.0, 10.0, 0.0, 20.0, 20.0],
            KNOWN_COUNT: [11.0, 9.0, 1.0, 22.0, 19.0],
            STATUS: [12.0, 9.0, 1.0, 21.0, 18.0],
            "band": [2.0, 2.0, 2.0, 5.0, 5.0],
        }
    )
    table = band_table(accounts).set_index("band")
    assert table["accounts"].tolist() == [2, 2]
    assert table["excluded"].tolist() == [1, 0]
    assert table.loc[2.0, "median_total"] == pytest.approx(0.15)
    assert table.loc[2.0, "median_open_share"] == pytest.approx(0.05)
    assert table.loc[5.0, "median_incurred_per_claim"] == pytest.approx(0.075)
    assert band_table(accounts, "expected").set_index("band")["accounts"].tolist() == [3, 2]


def test_aggregate_error_is_summed_estimate_over_summed_truth_with_a_book_standard_error():
    group = pd.DataFrame(
        {"book": [0, 0, 1, 2], STATUS: [5.0, 7.0, 9.0, 11.0], "truth": [4.0, 6.0, 12.0, 10.0]}
    )
    error, se = aggregate_error(group, STATUS)
    assert error == pytest.approx(32 / 32 - 1)
    influence = np.array([12 - 10, 9 - 12, 11 - 10]) / 32
    assert se == pytest.approx(np.sqrt(3 / 2 * (influence**2).sum()))
    assert np.isnan(aggregate_error(group[group["book"] == 0], STATUS)[1])


def test_bin_table_bins_the_pooled_bands_and_adds_a_row_for_all_of_them():
    accounts = _accounts(
        **{
            BOOK_FACTOR: [12.0, 12.0, 24.0, 60.0, 12.0],
            KNOWN_COUNT: [13.0, 13.0, 23.0, 50.0, 13.0],
            STATUS: [14.0, 15.0, 22.0, 45.0, 14.0],
            "incurred": [10.0, 10.0, 20.0, 50.0, 10.0],
            "book_incurred": [25.0, 30.0, 25.0, 10.0, 25.0],
            "truth": [14.0, 14.0, 22.0, 40.0, 14.0],
            "band": [5.0, 10.0, 25.0, 5.0, 2.0],
        }
    )
    table = bin_table(accounts, "relative_incurred", INCURRED_EDGES).set_index("bin")
    assert table.index.tolist() == ["under 0.5", "0.75 to 1", "2.5 and over", "all"]
    assert table["accounts"].tolist() == [2, 1, 1, 4]
    assert table.loc["under 0.5", "share"] == pytest.approx(0.5)
    assert table.loc["under 0.5", "adjusted_ldf"] == pytest.approx(1.45)
    assert table.loc["under 0.5", "book_ldf"] == pytest.approx(1.2)
    assert table.loc["under 0.5", f"error_{BOOK_FACTOR}"] == pytest.approx(24 / 28 - 1)
    assert table.loc["all", f"error_{STATUS}"] == pytest.approx(96 / 90 - 1)


def _stored(accounts: pd.DataFrame) -> pd.DataFrame:
    long = accounts.melt(
        id_vars=["book", "account", *FACTS],
        value_vars=list(ESTIMATORS),
        var_name="estimator",
        value_name="estimate",
    )
    return long


def test_stored_results_must_match_the_recomputation(first_book):
    assert difference_from_stored(first_book, _stored(first_book)) == 0.0
    shifted = first_book.assign(**{STATUS: first_book[STATUS] * (1 + 1e-6)})
    with pytest.raises(StoredResultsError, match="differ from their recomputation"):
        difference_from_stored(first_book, _stored(shifted))
    with pytest.raises(StoredResultsError, match="do not cover the same portfolios"):
        difference_from_stored(first_book, _stored(first_book.iloc[1:]))


@pytest.mark.slow
def test_the_commands_run_on_a_small_study_and_reproduce_its_stored_results(tmp_path):
    results = tmp_path / "results"
    run(RUN, 4, results, workers=2, chunk=2, tuning_books=2)
    summary = write_drivers(results, tmp_path / "paper", workers=1)
    assert summary["accounts"] == 4 * 80
    assert summary["difference_from_stored"] < 1e-9
    stored = read_accounts(
        results,
        RUN,
        filters=[("mode", "=", WITHOUT_EXPOSURE), ("estimator", "=", STATUS)],
        columns=["book", "account", "estimator", "estimate", "truth", "expected"],
    )
    assert len(stored) == 4 * 80
    text = (tmp_path / "paper" / "tables" / "drivers.md").read_text()
    assert "all 4 replicate portfolios (320 accounts)" in text
    assert "bands 5, 10, 25 pooled (172 accounts)" in text
    for name in ("drivers-by-band", "drivers-by-incurred", "drivers-by-open-ratio"):
        assert (tmp_path / "paper" / "tables" / f"{name}.tex").exists()
    assert (tmp_path / "paper" / "figures" / "drivers.pdf").stat().st_size > 0
    scores = scores_data(results, runs=(RUN,))
    assert scores["run"].tolist() == [RUN] and np.isfinite(scores["score"]).all()
    assert set(strata_data(results)) == set(ESTIMATORS)
