import numpy as np
import pandas as pd
import pytest

from ldf.features.simulator import SCENARIOS, AccountRelativities, simulate_book

S0 = SCENARIOS["S0"]


def test_same_scenario_and_seed_give_an_identical_log_and_another_seed_does_not():
    first = simulate_book(S0, 2024)
    again = simulate_book(S0, 2024)
    other = simulate_book(S0, 2025)

    pd.testing.assert_frame_equal(first.events, again.events)
    pd.testing.assert_frame_equal(first.claims, again.claims)
    pd.testing.assert_frame_equal(first.accounts, again.accounts)
    assert len(first.events) != len(other.events) or not first.events.equals(other.events)


def test_mean_claim_counts_by_account_year_match_the_poisson_mean():
    expected = np.array([2.0, 25.0])
    replicates = 400
    counts = np.zeros((replicates, len(expected), S0.n_years))
    for replicate in range(replicates):
        claims = simulate_book(S0, replicate, expected_claims=expected).claims
        np.add.at(counts[replicate], (claims["account"], claims["origin"]), 1)

    mean = counts.mean(axis=0)
    standard_error = np.sqrt(expected[:, None] / replicates)
    assert np.all(np.abs(mean - expected[:, None]) < 4 * standard_error)


@pytest.mark.parametrize("name", sorted(SCENARIOS))
def test_every_event_keeps_incurred_equal_to_paid_plus_outstanding(name):
    events = simulate_book(SCENARIOS[name], 7).events
    incurred, paid, outstanding = (
        events[column].to_numpy() for column in ("incurred", "paid", "outstanding")
    )

    assert (outstanding >= 0).all()
    assert (incurred >= paid).all()
    np.testing.assert_allclose(incurred, paid + outstanding, rtol=1e-12, atol=1e-12)
    final = events.groupby("claim").tail(1)
    assert (final["event"] == "close").all()
    np.testing.assert_array_equal(final["incurred"].to_numpy(), final["paid"].to_numpy())


@pytest.mark.parametrize("name", sorted(SCENARIOS))
def test_each_claims_true_ultimate_equals_its_final_cumulative_paid(name):
    book = simulate_book(SCENARIOS[name], 8)

    final_paid = book.events.groupby("claim")["paid"].last()
    np.testing.assert_array_equal(
        final_paid.loc[book.claims["claim"]].to_numpy(), book.claims["ultimate"].to_numpy()
    )


@pytest.mark.parametrize("name", ["S0", "S3b-high", "S8-high", "S9", "S12"])
def test_event_times_run_from_occurrence_to_report_to_closure(name):
    book = simulate_book(SCENARIOS[name], 9)
    claims, events = book.claims, book.events

    assert (claims["occurrence"] <= claims["report"]).all()
    assert (claims["report"] <= claims["closure"]).all()
    assert (claims["occurrence"] >= claims["origin"]).all()
    assert (claims["occurrence"] < claims["origin"] + 1).all()
    same_claim = events["claim"].to_numpy()[1:] == events["claim"].to_numpy()[:-1]
    assert (np.diff(events["time"].to_numpy())[same_claim] >= 0).all()
    first = events.groupby("claim").head(1).set_index("claim")
    last = events.groupby("claim").tail(1).set_index("claim")
    assert (first["event"] == "report").all()
    np.testing.assert_array_equal(first["time"], claims.set_index("claim")["report"])
    np.testing.assert_array_equal(last["time"], claims.set_index("claim")["closure"])


@pytest.mark.parametrize("name", ["S8-low", "S8-high"])
def test_every_reopening_follows_a_closure_and_ends_in_another(name):
    events = simulate_book(SCENARIOS[name], 10).events
    kind = events["event"].to_numpy(dtype=str)
    claim = events["claim"].to_numpy()

    reopen_rows = np.flatnonzero(kind == "reopen")
    assert len(reopen_rows) > 0
    assert (kind[reopen_rows - 1] == "close").all()
    assert (claim[reopen_rows - 1] == claim[reopen_rows]).all()
    closes = pd.Series(kind == "close").groupby(claim).sum()
    reopens = pd.Series(kind == "reopen").groupby(claim).sum()
    np.testing.assert_array_equal(closes.to_numpy(), 1 + reopens.to_numpy())
    non_final_close = np.flatnonzero((kind[:-1] == "close") & (claim[:-1] == claim[1:]))
    assert (kind[non_final_close + 1] == "reopen").all()


def test_an_account_year_with_no_claims_produces_no_rows():
    book = simulate_book(S0, 12, expected_claims=np.array([0.0, 3.0]))

    assert (book.claims["account"] == 1).any()
    assert not (book.claims["account"] == 0).any()
    assert not (book.events["account"] == 0).any()
    assert (book.accounts["account"] == 0).sum() == S0.n_years


def test_fixed_relativities_are_used_as_given():
    relativities = AccountRelativities.constant(2, severity=1.5, closure_lag=0.5)

    book = simulate_book(S0, 13, expected_claims=np.array([3.0, 4.0]), relativities=relativities)

    assert (book.accounts["severity"] == 1.5).all()
    assert (book.accounts["closure_lag"] == 0.5).all()
    assert (book.events["event"] == "payment").any()


def test_scaled_default_composition_keeps_the_large_account_and_its_closure_lag():
    scenario = SCENARIOS["S9"]

    book = simulate_book(scenario, 14, exposure_scale=3.0)

    accounts = book.accounts.drop_duplicates("account")
    assert len(accounts) == 81
    large = accounts.iloc[-1]
    assert large["expected_claims"] == pytest.approx(3.0 * 1675 * 0.3 / 0.7)
    assert large["closure_lag"] == scenario.large_account_closure_lag
    assert (accounts["closure_lag"].iloc[:-1] == 0).all()
