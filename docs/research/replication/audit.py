"""Audit the full results. Optionally replay fresh books through the standard observation path."""

import argparse
import json
from dataclasses import replace
from math import expm1, fsum, log

import numpy as np
import pandas as pd
from decisions import decision_path
from design import BOOKS, FIXED, HERE, MODES, NAMES, QUALIFYING, SEEDS
from engine import indices, read_jsonl, scenario_path

from ldf.features.estimators import EstimatorSettings, estimate, estimate_many
from ldf.features.study import runner as r


def replay(params, book_id):
    # Use the original snapshots, accounting, calibration and pandas aggregation.
    seed, name = params["seed"], params["run"]
    obs, truth = r.observe(r.SCENARIOS[name], r.book_seed(name, book_id, seed))
    cal = r.calibrate(obs.book, tail_incurred=params["incurred"], tail_count=params["count"])
    idx = np.searchsorted(cal.ages, obs.rows.age)
    raw = np.load(scenario_path(params), mmap_mode="r")[book_id]
    largest = 0
    for mode in MODES:
        rows = obs.rows if mode == r.WITH_EXPOSURE else replace(obs.rows, exposure=None)
        k, m = params["settings"][mode]
        settings = EstimatorSettings(severity_credibility=k, regression_minimum_years=m)
        est = estimate_many(NAMES[mode], cal, rows, settings)
        est[FIXED] = estimate(
            "status-severity", cal, rows, EstimatorSettings(severity_credibility=300)
        )
        frame = pd.DataFrame(
            {
                "account": rows.account,
                "band": obs.band,
                "truth": truth.ultimate_loss,
                "expected": truth.expected_loss,
                "reported": rows.reported,
                "open": rows.open,
                "implied": cal.open_share[idx] * rows.reported,
                **{key: value.loss for key, value in est.items()},
            }
        )
        grouped = frame[frame.band.isin(r.CELL_BANDS)].groupby("account").sum()
        errors = grouped[list(est)].sub(grouped.truth, axis=0).div(grouped.expected, axis=0)
        np.testing.assert_array_equal(grouped.reported, raw[:, 0])
        np.testing.assert_allclose(
            grouped.open / grouped.implied, raw[:, 1], atol=1e-13, rtol=1e-13
        )
        observed = raw[:, indices(mode)]
        np.testing.assert_allclose(observed, errors.to_numpy(), atol=1e-13, rtol=1e-13)
        largest = max(largest, float(abs(observed - errors.to_numpy()).max()))
    return largest


def check_raw(tuning):
    worst = 0
    n = 0
    for i, s in enumerate(SEEDS):
        for j, run in enumerate(QUALIFYING):
            for parity in (0, 1):
                book = 2 * ((i * len(QUALIFYING) + j) % (BOOKS // 2)) + parity
                worst = max(worst, replay(tuning[s, run], book))
                n += 1
    print("Fresh books replayed", n, "largest absolute error difference", worst, flush=True)


def check_summaries():
    tails = read_jsonl(HERE / "tails.jsonl")
    tuning = read_jsonl(HERE / "tuning.jsonl")
    keys = {(s, r) for s in SEEDS for r in QUALIFYING}
    assert set(tails) == set(tuning) == keys
    for p in ("tails", "tuning"):
        assert len((HERE / f"{p}.jsonl").read_text().splitlines()) == len(keys)
    for key, params in tuning.items():
        assert tails[key].items() <= params.items()
        for mode, ms in zip(MODES, params["grid_mse"], strict=True):
            n = len(r.SEVERITY_CREDIBILITY_GRID)
            assert params["settings"][mode] == [
                r.SEVERITY_CREDIBILITY_GRID[np.argmin(ms[:n])],
                r.REGRESSION_YEARS_GRID[np.argmin(ms[n:])],
            ]
    choices = pd.read_csv(HERE / "selection.csv").set_index(["mode", "method"])
    held = pd.read_csv(HERE / "heldout.csv").set_index(["mode", "method"])
    pairs = pd.read_csv(HERE / "pairwise.csv").set_index(["mode", "method", "reference"])
    assert len(choices) == sum(map(len, NAMES.values()))
    for mode in MODES:
        rows = {}
        selected = []
        for seed in SEEDS:
            data = json.loads(decision_path(seed).read_text())[mode]
            chosen = data["decision"]["applied"]
            selected.append(chosen)
            row = {}
            for i, method in enumerate(data["methods"]):
                logs = [
                    log(cell[i]) - log(cell[0])
                    for run in data["cells"]["reporting"]
                    for cell in run
                ]
                assert len(logs) == 44
                row[method] = fsum(logs) / len(logs)
            row["rule"] = row[chosen]
            row["hindsight"] = min(row[m] for m in NAMES[mode])
            row["lowest-on-selection"] = row[
                min(
                    NAMES[mode],
                    key=lambda m: fsum(
                        log(cell[data["methods"].index(m)])
                        for run in data["cells"]["selection"]
                        for cell in run
                    ),
                )
            ]
            rows[seed] = row
        for m in NAMES[mode]:
            assert choices.loc[(mode, m), "selected"] == selected.count(m)
        for m in rows[SEEDS[0]]:
            delta = [row[m] for row in rows.values()]
            np.testing.assert_allclose(
                100 * expm1(fsum(delta) / len(delta)), held.loc[(mode, m), "delta_pct"], atol=1e-8
            )
            for other in rows[SEEDS[0]]:
                gap = fsum(x[m] - x[other] for x in rows.values()) / len(rows)
                np.testing.assert_allclose(
                    100 * expm1(gap), pairs.loc[(mode, m, other), "delta_pct"], atol=1e-8
                )
    print("All settings, winner counts, held-out means and pairwise comparisons verified.")
    return tuning


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", action="store_true", help="Also replay two books per seed and run")
    args = parser.parse_args()
    tuning = check_summaries()
    if args.raw:
        check_raw(tuning)
