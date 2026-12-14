"""Score only the estimators and accounts needed by the replication."""

import ctypes
import json
from dataclasses import replace
from functools import cache
from pathlib import Path

import numpy as np
from design import FIXED, HERE, MODES, NAMES

from ldf.features.estimators import EstimatorSettings, estimate, estimate_many
from ldf.features.snapshots.aggregate import FIRST_ORIGIN
from ldf.features.snapshots.valuation import STUDY_AGES
from ldf.features.study import runner as r
from ldf.shared import AccountRows, BookTriangles, Triangle


@cache
def annual():
    fn = ctypes.CDLL(str(HERE / "build" / "annual.so")).annual

    def ptr(t):
        return np.ctypeslib.ndpointer(dtype=t, flags="C_CONTIGUOUS")

    i, f = ptr(np.int64), ptr(np.float64)
    fn.argtypes = [ctypes.c_int64, ctypes.c_int64, i, i, i, f, f, ptr(np.int8), f, f]
    fn.restype = ctypes.c_int
    return fn


def observe(name, seed):
    scenario = r.SCENARIOS[name]
    assert scenario.n_years == scenario.valuation_time == 10 and r.SCORED_YEARS == 5
    sim = r.simulate_book(scenario, seed)
    events, accounts, claims = sim.events, sim.accounts, sim.claims
    n = len(accounts) // 10
    cells = np.zeros((10, 10, 3))
    latest = np.zeros((n * 5, 3))
    fields = [events[c].to_numpy() for c in ("claim", "account", "origin", "time", "incurred")]
    assert all(len(x) == len(events) for x in fields)
    closed = (events["event"] == "close").to_numpy(dtype=np.int8)
    rc = annual()(len(events), n, *fields, closed, cells, latest)
    if rc:
        raise RuntimeError(f"Unexpected simulator event order or index {rc}")
    origins = FIRST_ORIGIN + np.arange(10)
    cells[np.add.outer(np.arange(10), np.arange(10)) >= 10] = np.nan

    def triangle(j):
        return Triangle(origins, STUDY_AGES, cells[:, :, j].copy())

    a, y = accounts.account.to_numpy(), accounts.origin.to_numpy()
    exposure = accounts.measured_exposure.to_numpy()
    book = BookTriangles(triangle(0), triangle(2), triangle(1), np.bincount(y, weights=exposure))
    use = y >= 5
    rows = AccountRows(a[use], origins[y[use]], 12 * (10 - y[use]), *latest.T, exposure[use])
    band = accounts.expected_claims.to_numpy()[use]
    claim_cell = claims.account.to_numpy() * 10 + claims.origin.to_numpy()
    loss = np.bincount(claim_cell, weights=claims.ultimate.to_numpy(), minlength=n * 10)[use]
    return book, rows, band, loss, band * scenario.mean_severity


def total(values):
    # Five consecutive years per account, compensated sums as in pandas groupby.
    years = values.reshape(-1, 5).T
    out = years[0].copy()
    c = 0.0
    for x in years[1:]:
        y = x - c
        z = out + y
        c = (z - out) - y
        out = z
    return out


def inputs(name, seed, tail):
    book, rows, band, truth, expected = observe(name, seed)
    cal = r.calibrate(book, tail_incurred=tail["incurred"], tail_count=tail["count"])
    assert np.array_equal(rows.account, np.repeat(np.arange(len(rows) // 5), 5))
    small = np.isin(band[::5], r.CELL_BANDS)
    return cal, rows, total(truth), total(expected), small


def by_mode(rows):
    return {r.WITHOUT_EXPOSURE: replace(rows, exposure=None), r.WITH_EXPOSURE: rows}


VARIANTS = [
    ("status-severity", EstimatorSettings(severity_credibility=k))
    for k in r.SEVERITY_CREDIBILITY_GRID
] + [
    ("status-regression", EstimatorSettings(regression_minimum_years=m))
    for m in r.REGRESSION_YEARS_GRID
]


def tune_book(tail, j):
    name = tail["run"]
    seed = np.random.SeedSequence(tail["seed"], spawn_key=(r.run_index(name), 1, 1, j))
    cal, rows, truth, expected, small = inputs(name, seed, tail)
    result = np.empty((len(MODES), len(VARIANTS)))
    for i, (mode, data) in enumerate(by_mode(rows).items()):
        assert MODES[i] == mode
        for k, (method, setting) in enumerate(VARIANTS):
            loss = estimate(method, cal, data, setting).loss
            result[i, k] = np.square(((total(loss) - truth) / expected)[small]).sum()
    return result, int(small.sum())


def tune(tail):
    stats = [tune_book(tail, j) for j in range(r.TUNING_BOOKS)]
    mse = np.sum([x[0] for x in stats], axis=0) / sum(x[1] for x in stats)
    assert np.isfinite(mse).all()
    n = len(r.SEVERITY_CREDIBILITY_GRID)
    return {
        **tail,
        "grid_mse": mse.tolist(),
        "settings": {
            mode: [
                r.SEVERITY_CREDIBILITY_GRID[x[:n].argmin()],
                r.REGRESSION_YEARS_GRID[x[n:].argmin()],
            ]
            for mode, x in zip(MODES, mse, strict=True)
        },
    }


def read_jsonl(path):
    return {(d["seed"], d["run"]): d for d in map(json.loads, Path(path).read_text().splitlines())}


def score_book(tuned, j):
    name = tuned["run"]
    stream = r.book_seed(name, j, tuned["seed"])
    cal, rows, truth, expected, small = inputs(name, stream, tuned)
    age = np.searchsorted(cal.ages, rows.age)
    implied = total(cal.open_share[age] * rows.reported)
    ratio = np.divide(total(rows.open), implied, out=np.full(len(truth), np.nan), where=implied > 0)
    result = [total(rows.reported), ratio]
    for mode, data in by_mode(rows).items():
        k, m = tuned["settings"][mode]
        settings = EstimatorSettings(severity_credibility=k, regression_minimum_years=m)
        estimates = estimate_many(NAMES[mode], cal, data, settings)
        estimates[FIXED] = (
            estimates["status-severity"]
            if k == 300
            else estimate("status-severity", cal, data, replace(settings, severity_credibility=300))
        )
        if m == 10:
            np.testing.assert_array_equal(
                estimates["status"].loss, estimates["status-regression"].loss
            )
        result.extend((total(est.loss) - truth) / expected for est in estimates.values())
    return np.column_stack(result)[small]


def indices(mode):
    start = 2
    for m in MODES:
        end = start + len(NAMES[m]) + 1
        if m == mode:
            return slice(start, end)
        start = end
    raise ValueError(mode)


def scenario_path(tuned):
    return HERE / "build" / f"{tuned['seed']}-{tuned['run']}.npy"


def score_run(tuned):
    from design import BOOKS

    path = scenario_path(tuned)
    scores = np.stack([score_book(tuned, j) for j in range(BOOKS)])
    assert np.isfinite(scores[:, :, 2:]).all()
    assert scores.shape == (BOOKS, 68, 2 + sum(len(NAMES[m]) + 1 for m in MODES))
    partial = path.with_suffix(".tmp.npy")
    np.save(partial, scores, allow_pickle=False)
    partial.replace(path)
    return path.name
