"""Apply the original project selector to the even books. Save both halves' cell MSEs."""

import argparse
import json
from dataclasses import asdict
from time import monotonic

import numpy as np
import pandas as pd
from design import BOOKS, FIXED, HERE, MODES, NAMES, QUALIFYING, SEEDS
from engine import indices, scenario_path

from ldf.features.simulator import CELL_BANDS, SCENARIOS, default_expected_claims
from ldf.features.study.report import BASELINE_RUN
from ldf.features.study.runner import benchmarks
from ldf.features.study.selection import CANDIDATES, select


def paths(seed):
    return [scenario_path({"seed": seed, "run": run}) for run in QUALIFYING]


def bands():
    small = []
    for name in QUALIFYING:
        all_bands = default_expected_claims(SCENARIOS[name])
        small.append(all_bands[np.isin(all_bands, CELL_BANDS)])
    assert all(np.array_equal(b, small[0]) for b in small)
    return small[0]


def selection_data(scores, mode):
    names = NAMES[mode]
    nr, nb, na, nm = len(QUALIFYING), BOOKS // 2, len(bands()), len(names)
    shape = (nr, nb, na, nm)

    def flat(x):
        return np.broadcast_to(x, shape).ravel()

    def constant(label):
        return pd.Categorical.from_codes(np.zeros(np.prod(shape), dtype=np.int8), [label])

    def cat(labels, axis):
        key = np.arange(len(labels), dtype=np.int8)
        dims = [1] * 4
        dims[axis] = -1
        return pd.Categorical.from_codes(flat(key.reshape(dims)), labels)

    even = scores[:, ::2]
    return pd.DataFrame(
        {
            "mode": constant(mode),
            "half": constant("selection"),
            "run": cat(QUALIFYING, 0),
            "book": flat(np.arange(0, BOOKS, 2, dtype=np.int16)[None, :, None, None]),
            "band": flat(bands().astype(np.int16)[None, None, :, None]),
            "estimator": cat(names, 3),
            "error": even[:, :, :, indices(mode)][:, :, :, :-1].ravel(),
            "reported": flat(even[:, :, :, 0, None].astype(np.int32)),
            "open_ratio": flat(even[:, :, :, 1, None]),
        },
        copy=False,
    )


def summarize(scores, mode):
    names = NAMES[mode] + (FIXED,)
    errors = scores[:, :, :, indices(mode)]
    # Axes: run, book, band, estimator. Compute independently of the project selector.
    b = bands()
    ms = np.stack([np.mean(errors[:, :, b == v] ** 2, axis=2) for v in CELL_BANDS], axis=2)
    assert np.isfinite(ms).all()
    by_half = {}
    for offset, label in enumerate(("selection", "reporting")):
        cell = ms[:, offset::2].mean(axis=1)
        assert (cell > 0).all()
        by_half[label] = cell.tolist()
    table = selection_data(scores, mode)
    outcome = select(table, mode, QUALIFYING, BASELINE_RUN, list(benchmarks(mode)))
    del table
    # Independent check for every primary score and all paired benchmark comparisons.
    cell = np.asarray(by_half["selection"])
    influence = (ms[:, ::2] / cell[:, None]).mean(axis=2)

    def verify(x, y, stat):
        i, j = names.index(x), names.index(y)
        value = np.log(cell[:, :, i] / cell[:, :, j]).mean()
        paired = influence[:, :, i] - influence[:, :, j]
        se = np.sqrt(paired.var(axis=1, ddof=1).sum() / (len(QUALIFYING) ** 2 * paired.shape[1]))
        np.testing.assert_allclose([value, se], [stat.value, stat.se], atol=1e-12, rtol=1e-12)

    for c in CANDIDATES:
        verify(c, "book-factor", outcome.checks[c].primary)
        for key, stat in outcome.checks[c].against_benchmarks.items():
            verify(c, key, stat)
    for key, stat in outcome.benchmark_primary.items():
        verify(key, "book-factor", stat)
    return {"methods": names, "decision": asdict(outcome), "cells": by_half}


def decision_path(seed):
    return HERE / "evidence" / f"{seed}.json"


def decide(seed):
    start = monotonic()
    scores = np.stack([np.load(p, allow_pickle=False) for p in paths(seed)])
    assert scores.shape == (
        len(QUALIFYING),
        BOOKS,
        len(bands()),
        2 + sum(len(NAMES[m]) + 1 for m in MODES),
    )
    assert np.isfinite(scores[:, :, :, 2:]).all()
    data = {"seed": seed, "runs": QUALIFYING, "bands": CELL_BANDS}
    for mode in MODES:
        data[mode] = summarize(scores, mode)
    path = decision_path(seed)
    path.parent.mkdir(exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(data, allow_nan=False, default=lambda x: x.item(), separators=(",", ":")) + "\n"
    )
    tmp.replace(path)
    print(f"Checked seed {SEEDS.index(seed) + 1}, {monotonic() - start:.1f}s", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--available", action="store_true", help="Process only completed seeds")
    parser.add_argument("--force", action="store_true", help="Regenerate existing evidence")
    args = parser.parse_args()
    for seed in SEEDS:
        if decision_path(seed).exists() and not args.force:
            continue
        if not all(p.exists() for p in paths(seed)):
            if args.available:
                continue
            raise ValueError(f"Incomplete seed {seed}")
        decide(seed)
