"""Generate independent calibration triangles, scored accounts and tail pilots."""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from ldf.features.simulator import SCENARIOS, simulate_book
from ldf.features.snapshots import account_histories, account_truth, book_triangles, snapshot

OUT = Path(__file__).resolve().parents[2] / "dist" / "credibility"
SEED = 2026121807
RUNS = ("S0", "S4", "S5", "S3b-high", "S8-high", "S10", "S14", "R1")
SIZES = (5, 15, 30)  # portfolio accounts, each with 10 expected claims per year
BANDS = np.repeat([2, 5, 10, 25], 12)
REPLICATES = 300
DEVELOPMENT = ("fit", "test", "repeat2", "repeat3", "repeat4", "repeat5")
HOLDOUT = ("final1", "final2", "final3", "final4")
SPLITS = DEVELOPMENT + HOLDOUT


def draw(run, seed, counts):
    return simulate_book(SCENARIOS[run], seed, expected_claims=counts)


def pilot(run, seed):
    """Rate 60- and 120-month tails from separate fully run-off cohorts."""
    amount = count = 0
    incurred = np.zeros(2)
    reported = np.zeros(2)
    ages = np.array([60, 120])
    for stream in seed.spawn(10):
        sim = draw(run, stream, np.full(250, 10))
        cells = snapshot(sim.events, ages)
        amount += sim.claims.ultimate.sum()
        count += len(sim.claims)
        for i, age in enumerate(ages):
            at_age = cells[cells.age == age]
            incurred[i] += at_age.incurred.sum()
            reported[i] += (at_age.status != "unreported").sum()
    return np.column_stack([amount / incurred, count / reported])


def trial(run, size, seed):
    book_seed, account_seed = seed.spawn(2)
    sim = draw(run, book_seed, np.full(size, 10))
    book = book_triangles(snapshot(sim.events), sim.accounts)
    sim = draw(run, account_seed, BANDS)
    history = account_histories(snapshot(sim.events), sim.accounts).latest()
    truth = account_truth(sim.claims, sim.accounts, sim.scenario.mean_severity)
    assert np.array_equal(history.account, truth.account)
    assert np.array_equal(history.origin, truth.origin)
    assert np.array_equal(truth.expected_ultimate, np.repeat(BANDS, 10))
    assert np.all(history.age.reshape(-1, 10) == book.ages[::-1])
    # Both arrays use increasing age. Portfolio rows run from oldest to newest.
    triangles = np.stack(
        [book.incurred.values, book.reported_counts.values, book.open_counts.values]
    )
    accounts = np.stack(
        [
            v.reshape(-1, 10)[:, ::-1]
            for v in (
                history.incurred,
                history.reported,
                history.open,
                history.exposure,
                truth.ultimate_loss,
            )
        ]
    )
    return triangles, accounts


def generate(job):
    split, run, size = job
    seed = np.random.SeedSequence(SEED, spawn_key=(SPLITS.index(split), RUNS.index(run), size))
    if not size:
        np.save(OUT / f"{split}-{run}-tails.npy", pilot(run, seed))
        return
    books, accounts = zip(
        *(trial(run, size, stream) for stream in seed.spawn(REPLICATES)), strict=True
    )
    np.savez(OUT / f"{split}-{run}-{size}.npz", books=books, accounts=accounts)


def generate_splits(splits):
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [(s, r, n) for s in splits for r in RUNS for n in (0, *SIZES)]
    with ProcessPoolExecutor(max_workers=4) as pool:
        for i, _ in enumerate(pool.map(generate, jobs), 1):
            if i % 4 == 0:
                print(i, "of", len(jobs), *jobs[i - 1][:2], flush=True)


if __name__ == "__main__":
    generate_splits(SPLITS)
