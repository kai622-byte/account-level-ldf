"""Build matched test scenarios. Keep the reserve calibration independent of evaluation."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from ldf.features.simulator import SCENARIOS, AccountRelativities, simulate_book
from ldf.features.snapshots import account_truth, snapshot
from ldf.features.study.examples import MONEY_UNIT

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "dist" / "ldf-reserve-comparison"
SEED = 20261215
N = 1000
NAMES = ["few", "many", "redundant", "inadequate"]
LABELS = ["Few open claims", "Many open claims", "Redundant reserves", "Inadequate reserves"]
PILOT_BATCHES = 10
PILOT_N = 2000
MONTHS = np.arange(12, 73)
VAL_MONTHS = np.arange(12, 25)
AGES = VAL_MONTHS[:, None] + np.arange(48, -1, -12)[None, :]


def draw(n, stream, scenario="base"):
    sc = replace(SCENARIOS["S0"], n_years=5, valuation_time=5.0, bands=(10.0,), band_counts=(n,))
    if scenario == "many":
        sc = replace(
            sc,
            settlement_fast_share=0.12,
            settlement_median=4.5,
            without_payment_settlement_median=0.30,
        )
    rel = AccountRelativities.constant(n, speed=0.10 if scenario == "few" else 1.0)
    # Always construct a fresh sequence. Each stress uses the same held-out stream.
    return simulate_book(sc, np.random.SeedSequence(SEED, spawn_key=(stream,)), relativities=rel)


def pilot():
    OUT.mkdir(parents=True, exist_ok=True)
    # Pool all origins by age. The baseline claim process has no calendar trends.
    aggregate = np.zeros((len(MONTHS), 2))
    for batch in range(PILOT_BATCHES):
        b = draw(PILOT_N, 100 + batch)
        ev = b.events
        cid = ev.claim.to_numpy()
        assert np.all(np.diff(cid) >= 0)
        close = (ev.event == "close").to_numpy()
        residual = np.where(close, 0.0, b.claims.ultimate.to_numpy()[cid] - ev.paid.to_numpy())
        values = np.column_stack((ev.outstanding.to_numpy(), residual))
        starts = np.r_[True, cid[1:] != cid[:-1]]
        delta = np.diff(values, axis=0, prepend=np.zeros((1, 2)))
        delta[starts] = values[starts]
        age = (ev.time.to_numpy() - ev.origin.to_numpy()) * 12
        # Each change first enters at the next valuation on or after its event.
        k = np.searchsorted(MONTHS, age)
        for j in range(2):
            aggregate[:, j] += np.cumsum(
                np.bincount(k, weights=delta[:, j], minlength=len(MONTHS) + 1)[:-1]
            )
    expected = aggregate[:, 0] / aggregate[:, 1]
    # Target open reserve coverage rises from 25% at 12 months to 75% at 72.
    declining = 0.25 + 0.10 * (MONTHS - 12) / 12
    result = pd.DataFrame(
        dict(
            age=MONTHS,
            pilot_booked=aggregate[:, 0] * MONEY_UNIT,
            pilot_remaining=aggregate[:, 1] * MONEY_UNIT,
            coverage=expected,
            redundant_target=1.20,
            inadequate_target=declining,
            redundant=1.20 / expected,
            inadequate=declining / expected,
        )
    )
    assert (result.coverage > 0).all()
    result.to_csv(OUT / "reserve-calibration.csv", index=False)


def portfolio_shares():
    def total(name):
        return pd.read_csv(ROOT / "examples" / f"book_{name}_counts.csv", index_col=0).sum(axis=0)

    shares = total("open") / total("reported")
    return np.interp(AGES, shares.index.astype(int), shares.to_numpy())


def simulate(index):
    name = NAMES[index]
    book = draw(N, 0, name)
    assert (book.accounts.measured_exposure == 200).all()
    truth = account_truth(
        book.claims, book.accounts, book.scenario.mean_severity, first_origin=2021
    )
    true = truth.ultimate_loss.reshape(N, 5) * MONEY_UNIT
    paid, standard, owed, unreported = np.zeros((4, N, 13, 5))
    n, o = np.zeros((2, N, 13, 5), dtype=int)
    for i in range(5):
        ages = AGES[:, i]
        ev = book.events.loc[book.events.origin == i]
        s = snapshot(ev, ages)
        payments = snapshot(ev.assign(incurred=ev.paid), ages)
        assert payments.claim.equals(s.claim) and payments.status.equals(s.status)
        cell = s.account.to_numpy() * 13 + s.age.to_numpy() - ages[0]

        def agg(v, cell=cell):
            return np.bincount(cell, weights=np.asarray(v), minlength=N * 13).reshape(N, 13)

        op = (s.status == "open").to_numpy()
        rep = (s.status != "unreported").to_numpy()
        claim_true = book.claims.ultimate.to_numpy()[s.claim.to_numpy()] * MONEY_UNIT
        paid_loss = payments.incurred.to_numpy() * MONEY_UNIT
        case = (s.incurred.to_numpy() - payments.incurred.to_numpy()) * MONEY_UNIT
        assert np.allclose(case[~op], 0.0) and np.all(case >= -1e-7)
        n[:, :, i] = agg(rep)
        o[:, :, i] = agg(op)
        paid[:, :, i] = agg(paid_loss)
        standard[:, :, i] = agg(case)
        owed[:, :, i] = agg(np.where(op, claim_true - paid_loss, 0.0))
        unreported[:, :, i] = agg(np.where(~rep, claim_true, 0.0))
    # Only the case reserve changes. Evaluation values never enter the multiplier.
    calibration = pd.read_csv(OUT / "reserve-calibration.csv").set_index("age")
    mult = np.ones_like(AGES, dtype=float)
    if name in ("redundant", "inadequate"):
        mult = calibration[name].to_numpy()[AGES - 12]
    reserved = standard * mult
    inc = (paid + reserved).round(2)
    assert np.allclose(paid + owed + unreported, true[:, None, :], atol=1e-6, rtol=1e-12)
    assert np.all((inc >= 0) & (inc <= 99999999.99)) and np.all((o >= 0) & (o <= n) & (n <= 9999))
    assert (np.diff(n, axis=1) >= 0).all()
    assert (n <= truth.ultimate_count.reshape(N, 1, 5)).all()
    ref = portfolio_shares()
    reports = []
    for j, m in enumerate(VAL_MONTHS):
        for i, age in enumerate(AGES[j]):

            def total(arr, j=j, i=i):
                return float(arr[:, j, i].sum())

            reports.append(
                dict(
                    scenario=name,
                    youngest_month=m,
                    year=2021 + i,
                    age=age,
                    reported=int(total(n)),
                    open=int(total(o)),
                    mean_open=total(o) / N,
                    open_pct=100 * total(o) / total(n),
                    portfolio_open_pct=100 * ref[j, i],
                    open_vs_portfolio=total(o) / total(n) / ref[j, i],
                    paid=total(paid),
                    standard_reserve=total(standard),
                    multiplier=mult[j, i],
                    case_reserve=total(reserved),
                    open_unpaid=total(owed),
                    unreported_ultimate=total(unreported),
                    true_ultimate=true[:, i].sum(),
                    reserve_gap_pct=100 * (total(reserved) / total(owed) - 1)
                    if total(owed) > 0
                    else None,
                    target_gap_pct=100 * (calibration.at[age, name + "_target"] - 1)
                    if name in ("redundant", "inadequate")
                    else None,
                )
            )
    pd.DataFrame(reports).to_csv(OUT / f"{name}-profile.csv", index=False)
    print(
        name,
        len(book.claims),
        "claims. Mean open counts at 17m",
        o[:, 5, :].mean(axis=0),
        "coverage",
        np.round(reserved[:, 5, :].sum(axis=0) / np.maximum(owed[:, 5, :].sum(axis=0), 1.0), 3),
        flush=True,
    )
    return inc, n, o, true, reserved.round(2)


if __name__ == "__main__":
    pilot()
    for idx in range(4):
        simulate(idx)
