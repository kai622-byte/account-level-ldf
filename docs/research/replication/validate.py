"""Compare optimized outputs directly with published account-level data and production code."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from design import HERE, MODES, NAMES, QUALIFYING, SEEDS
from engine import indices, observe, read_jsonl, score_book, tune_book

from ldf.features.study import runner as r


def published(name):
    folder = Path("results/full") / name
    meta = json.loads((folder / "manifest.json").read_text())
    return {
        "seed": meta["master_seed"],
        "run": name,
        "incurred": meta["tail_incurred"],
        "count": meta["tail_count"],
        "settings": {
            m: [meta["severity_credibility"][m], meta["regression_minimum_years"][m]] for m in MODES
        },
    }


def compare_frame(data, account):
    worst = 0
    for mode in MODES:
        frame = account[(account.band <= 25) & (account["mode"] == mode)].copy()
        frame["error"] = (frame.estimate - frame.truth) / frame.expected
        pivot = frame.pivot(index="account", columns="estimator", values="error")
        expect = pivot[list(NAMES[mode])].to_numpy()
        x = data[:, indices(mode)][:, :-1]
        np.testing.assert_allclose(x, expect, atol=1e-13, rtol=1e-13)
        worst = max(worst, float(np.max(abs(x - expect))))
        ref = frame[frame.estimator == "status"].sort_values("account")
        np.testing.assert_array_equal(data[:, 0], ref.reported)
        np.testing.assert_allclose(data[:, 1], ref.open_ratio, atol=1e-13, rtol=1e-13)
    return worst


def published_check():
    worst = 0
    ids = [0, 1, 498, 501, 998, 999]
    for name in QUALIFYING:
        params = published(name)
        path = Path("results/full") / name / "accounts.parquet"
        accounts = pd.read_parquet(path, filters=[("book", "in", ids), ("band", "<=", 25)])
        for j in ids:
            worst = max(worst, compare_frame(score_book(params, j), accounts[accounts.book == j]))
    print(
        "Archived books compared",
        len(ids) * len(QUALIFYING),
        "max absolute error difference",
        worst,
    )


def fresh_check():
    tails = read_jsonl(HERE / "tails.jsonl")
    worst = 0
    for name in QUALIFYING:
        seed = SEEDS[0]
        tail = tails[seed, name]
        job = np.random.SeedSequence(seed, spawn_key=(r.run_index(name), 1, 1, 0))
        book, rows, band, loss, exp = observe(name, job)
        job = np.random.SeedSequence(seed, spawn_key=(r.run_index(name), 1, 1, 0))
        obs, truth = r.observe(r.SCENARIOS[name], job)
        for attr in ("incurred", "reported_counts", "open_counts"):
            np.testing.assert_array_equal(
                getattr(book, attr).values, getattr(obs.book, attr).values
            )
        np.testing.assert_array_equal(book.exposure, obs.book.exposure)
        for att in vars(rows):
            np.testing.assert_array_equal(getattr(rows, att), getattr(obs.rows, att))
        np.testing.assert_array_equal(band, obs.band)
        np.testing.assert_array_equal(loss, truth.ultimate_loss)
        np.testing.assert_array_equal(exp, truth.expected_loss)

        class Tails:
            def calibrate(self, book, factors=tail):
                return r.calibrate(
                    book, tail_incurred=factors["incurred"], tail_count=factors["count"]
                )

            rows = r.Tuned.rows

        ref = r._tuning_errors(Tails(), obs, truth)
        actual, count = tune_book(tail, 0)
        assert {q["accounts"] for q in ref} == {count}
        diff = actual.ravel() - [q["squared"] for q in ref]
        np.testing.assert_allclose(diff, 0, atol=1e-12)
        worst = max(worst, float(np.max(abs(diff))))
    print("Fresh tuning books compared", len(QUALIFYING), "max grid SSE difference", worst)


def reference_calibration():
    reference = r.calibration_run("S0", master_seed=SEEDS[0])
    data = read_jsonl(HERE / "tuning.jsonl")[SEEDS[0], "S0"]
    assert data["incurred"] == reference.tail_incurred and data["count"] == reference.tail_count
    worst = 0
    for i, mode in enumerate(MODES):
        assert data["settings"][mode] == [
            reference.severity_credibility[mode],
            reference.regression_minimum_years[mode],
        ]
        grid = [
            reference.tuning[f"{mode} | {kind} | {value:g}"]
            for kind, values in (
                ("severity", r.SEVERITY_CREDIBILITY_GRID),
                ("regression", r.REGRESSION_YEARS_GRID),
            )
            for value in values
        ]
        worst = max(worst, max(abs(np.asarray(grid) - np.asarray(data["grid_mse"][i]))))
    assert worst < 1e-12
    print("Full S0 calibration and tuning replay", SEEDS[0], "maximum MSE difference", worst)


if __name__ == "__main__":
    published_check()
    fresh_check()
    reference_calibration()
