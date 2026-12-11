import numpy as np
import pandas as pd
import pytest

from ldf.features.simulator import EVENT_TYPES, Scenario, simulate_book
from ldf.features.snapshots import snapshot


def hand_built_log() -> pd.DataFrame:
    rows = [
        (0, 0, 0, 0.5, "report", 10.0, 10.0, 0.0),
        (2, 1, 1, 1.2, "report", 8.0, 8.0, 0.0),
        (0, 0, 0, 1.5, "revision", 15.0, 10.0, 5.0),
        (2, 1, 1, 1.8, "close", 6.0, 0.0, 6.0),
        (1, 0, 0, 2.0, "report", 5.0, 5.0, 0.0),
        (1, 0, 0, 2.2, "close", 0.0, 0.0, 0.0),
        (0, 0, 0, 2.5, "close", 20.0, 0.0, 20.0),
        (2, 1, 1, 2.5, "reopen", 9.0, 3.0, 6.0),
        (2, 1, 1, 3.4, "close", 9.5, 0.0, 9.5),
        (3, 1, 1, 3.5, "report", 4.0, 4.0, 0.0),
        (3, 1, 1, 4.0, "close", 4.0, 0.0, 4.0),
    ]
    log = pd.DataFrame(
        rows,
        columns=["claim", "account", "origin", "time", "event", "incurred", "outstanding", "paid"],
    )
    log["event"] = pd.Categorical(log["event"], categories=EVENT_TYPES)
    return log


def hand_built_claims() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "claim": [0, 1, 2, 3],
            "account": [0, 0, 1, 1],
            "origin": [0, 0, 1, 1],
            "ultimate": [20.0, 0.0, 9.5, 4.0],
        }
    )


EXPECTED_STATES = {
    (0, 12): ("open", 10.0),
    (0, 24): ("open", 15.0),
    (0, 36): ("closed", 20.0),
    (1, 12): ("unreported", 0.0),
    (1, 24): ("open", 5.0),
    (1, 36): ("closed", 0.0),
    (2, 12): ("closed", 6.0),
    (2, 24): ("open", 9.0),
    (2, 36): ("closed", 9.5),
    (3, 12): ("unreported", 0.0),
    (3, 24): ("unreported", 0.0),
    (3, 36): ("closed", 4.0),
}


def test_hand_built_log_gives_status_and_incurred_at_each_valuation_date():
    snap = snapshot(hand_built_log(), ages=np.array([12, 24, 36]))

    observed = {
        (row.claim, row.age): (row.status, row.incurred) for row in snap.itertuples(index=False)
    }
    assert observed == EXPECTED_STATES


def test_claim_reported_exactly_on_a_valuation_date_counts_as_reported_then():
    snap = snapshot(hand_built_log(), ages=np.array([12, 24]))

    claim_one = snap[snap["claim"] == 1].set_index("age")
    assert claim_one.loc[12, "status"] == "unreported"
    assert claim_one.loc[24, "status"] == "open"
    assert claim_one.loc[24, "incurred"] == 5.0


def test_snapshot_reads_back_unchanged_from_parquet(tmp_path):
    book = simulate_book(Scenario(name="S0", family="S0", role="qualifying"), 11)
    snap = snapshot(book.events)
    path = tmp_path / "snapshots.parquet"

    snap.to_parquet(path)

    pd.testing.assert_frame_equal(pd.read_parquet(path), snap)


@pytest.fixture(scope="module")
def simulated():
    scenario = Scenario(name="S0", family="S0", role="qualifying")
    book = simulate_book(scenario, 5)
    return book, snapshot(book.events)


def test_simulated_snapshots_reconcile_to_claim_report_and_closure_times(simulated):
    book, snap = simulated
    claims = book.claims.set_index("claim").loc[snap["claim"].to_numpy()]
    valuation = snap["origin"].to_numpy() + snap["age"].to_numpy() / 12
    reported = claims["report"].to_numpy() <= valuation
    closed = claims["closure"].to_numpy() <= valuation

    expected = np.where(~reported, "unreported", np.where(closed, "closed", "open"))
    np.testing.assert_array_equal(snap["status"].to_numpy(dtype=str), expected)
    is_closed = snap["status"].to_numpy(dtype=str) == "closed"
    np.testing.assert_allclose(
        snap["incurred"].to_numpy()[is_closed], claims["ultimate"].to_numpy()[is_closed]
    )
    assert (snap["incurred"].to_numpy()[~reported] == 0).all()


def test_simulated_snapshots_reconcile_to_the_last_logged_incurred(simulated):
    book, snap = simulated
    events = book.events
    at_ten = snap[snap["origin"] + snap["age"] / 12 == 10.0]
    due = events[events["time"] <= 10.0]
    last = due.groupby("claim")["incurred"].last()

    reported = at_ten[at_ten["status"] != "unreported"].set_index("claim")["incurred"]
    pd.testing.assert_series_equal(
        reported.sort_index(), last.loc[reported.index].sort_index(), check_names=False
    )
    assert set(last.index) == set(reported.index)
