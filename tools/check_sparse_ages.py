"""Compare five and ten years of held-out accounts under sparse portfolio support.

Run with .venv/bin/python tools/check_sparse_ages.py. This stress test is separate
from the original study. Run both fits with unit tails, then with independent
simulated loss and count tails. No test outcomes enter either calibration.
"""

from dataclasses import replace

import numpy as np
from check_portable import profile_from

from ldf.account_level_ldf import AccountYear, estimate
from ldf.features.simulator import SCENARIOS, simulate_book
from ldf.features.snapshots import (
    account_histories,
    account_truth,
    book_triangles,
    measure_claim_parameters,
    snapshot,
)
from ldf.features.study import MONEY_UNIT

BOOKS = 100
HOLDOUT = 100
SEED = 20261218


def draw(size, stream):
    scenario = replace(SCENARIOS["S0"], bands=(10.0,), band_counts=(size,))
    return simulate_book(scenario, stream)


def compare(stream, tails):
    train_seed, test_seed = stream.spawn(2)
    train = draw(30, train_seed)
    book = book_triangles(snapshot(train.events), train.accounts)
    current = profile_from(book, **tails)
    original = profile_from(book, sparse_method="pooled", **tails)
    test = draw(HOLDOUT, test_seed)
    rows = account_histories(snapshot(test.events), test.accounts).latest()
    truth = account_truth(test.claims, test.accounts, test.scenario.mean_severity)
    np.testing.assert_array_equal(rows.account, truth.account)
    np.testing.assert_array_equal(rows.origin, truth.origin)
    errors = {"5 years": [], "10 years": [], "120 mo, account open": []}
    for start in range(0, len(rows.account), 10):
        history = [
            AccountYear(
                int(rows.origin[i]),
                int(rows.age[i]),
                float(rows.incurred[i]),
                float(rows.reported[i]),
                float(rows.open[i]),
                float(rows.exposure[i]),
            )
            for i in range(start, start + 10)
        ]
        assert history[0].age == 120 and history[-1].age == 12
        outcomes = truth.ultimate_loss[start : start + 10]
        for years in (5, 10):
            # Recompute the frequency estimate using just the supplied history.
            old = estimate(original, history[-years:])
            new = estimate(current, history[-years:])
            estimates = [
                old.totals.ultimate_loss,
                new.totals.ultimate_loss,
                new.totals.portfolio_loss,
            ]
            errors[f"{years} years"].append(np.array(estimates) - outcomes[-years:].sum())
        if history[0].open > 0:
            estimates = [
                old.rows[0].ultimate_loss,
                new.rows[0].ultimate_loss,
                new.rows[0].portfolio_loss,
            ]
            errors["120 mo, account open"].append(np.array(estimates) - outcomes[0])
    return current.by_age[120].support, errors


def report(**tails):
    print(f"\nTail assumptions {tails or 'both 1.000'}")
    results = [compare(stream, tails) for stream in np.random.SeedSequence(SEED).spawn(BOOKS)]
    thin = sum(support < 10 for support, _ in results)
    print(f"{thin} of {BOOKS} portfolios had fewer than ten open claims at 120 months.")
    print("Mean absolute error in dollars, with independent account histories and exposure")
    print(f"{'History':24} {'N':>7} {'Pooled':>12} {'Same age':>12} {'Portfolio':>12}")
    for key in results[0][1]:
        errors = np.array([e for _, group in results for e in group[key]]) * MONEY_UNIT
        mae = np.mean(np.abs(errors), axis=0)
        print(f"{key:24} {len(errors):7,} " + " ".join(f"{v:12,.2f}" for v in mae))
        # Accounts sharing one calibration are dependent. Resample whole books
        # together, retaining the paired errors and the number of eligible rows.
        changes = [
            [sum(abs(e[1]) - abs(e[0]) for e in group[key]), len(group[key])]
            for _, group in results
        ]
        rng = np.random.default_rng(SEED)
        samples = np.array(changes)[rng.integers(BOOKS, size=(5000, BOOKS))].sum(axis=1)
        lower, upper = np.quantile(MONEY_UNIT * samples[:, 0] / samples[:, 1], [0.025, 0.975])
        print(
            f"  Change in MAE {mae[1] - mae[0]:+,.2f}, 95% bootstrap interval "
            f"[{lower:+,.2f}, {upper:+,.2f}]. Changed estimates "
            f"{np.count_nonzero(errors[:, 0] != errors[:, 1]):,}."
        )
        print("  Mean signed error    " + " ".join(f"{v:+12,.2f}" for v in errors.mean(axis=0)))


if __name__ == "__main__":
    report()
    pilot = draw(2000, np.random.SeedSequence(SEED, spawn_key=(BOOKS,)))
    parameters = measure_claim_parameters(snapshot(pilot.events, np.array([120])), pilot.claims)
    report(tail_incurred=parameters.incurred_tail, tail_count=parameters.count_tail)
