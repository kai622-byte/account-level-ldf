"""Fit sparse-age weights and save the choices before scoring the test split."""

import json

import numpy as np

from .design import batches
from .simulate import BANDS, DEVELOPMENT, OUT, REPLICATES, RUNS

GRID = np.arange(101) / 100
GROUPS = ("interior", "60 last", "120 last")
CURRENT = np.arange(10, 100, 10)
# Score these as a separate question about the existing minimum_support setting.
MINIMA = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15, 20, 25, 30, 40, 50, 75, 100, 150, 200)


def monotone(loss):
    """Minimum grid loss subject to nondecreasing Z by open count, ties go lower."""
    best = loss[0].copy()
    paths = []
    for row in loss[1:]:
        prefix_min = np.minimum.accumulate(best)
        improved = np.r_[True, np.diff(prefix_min) < 0]
        paths.append(np.maximum.accumulate(np.where(improved, np.arange(len(best)), 0)))
        best = row + prefix_min
    result = [int(np.argmin(best))]
    for path in paths[::-1]:
        result.append(int(path[result[-1]]))
    return result[::-1]


def add_grid(scores, counts, p):
    # The count belongs to the calibration portfolio. Include all evaluation
    # accounts in a qualifying age, even those with no currently open claim.
    informative = p.sparse & (np.max(np.abs(p.change), axis=1) > 1e-12)
    b, a = np.nonzero(informative)
    group = np.where(p.terminal[a], 1 if p.years == 5 else 2, 0)
    n = p.support[b, a] - 1
    np.add.at(counts, (b, group, n), len(BANDS))
    for lo in range(0, len(b), 128):
        part = slice(lo, lo + 128)
        i, j = b[part], a[part]
        raw = p.base[i, :, j, None] + p.change[i, :, j, None] * GRID
        err = np.maximum(raw, 0) - p.truth[i, :, j, None]
        values = np.stack(
            [
                ((err / BANDS[:, None]) ** 2).sum(axis=1),
                np.abs(err).sum(axis=1),
                err.sum(axis=1),
            ],
            axis=1,
        )
        np.add.at(scores, (i, group[part], n[part]), values)


def surface(split, source):
    """Retain independent replicate blocks for paired portfolio resampling."""
    shape = (REPLICATES, len(GROUPS), len(CURRENT))
    scores = np.zeros((*shape, 3, len(GRID)))
    counts = np.zeros(shape, dtype=int)
    by_run = np.zeros((len(RUNS), *scores.shape[1:]))
    by_run_n = np.zeros((len(RUNS), *counts.shape[1:]), dtype=int)
    for run, _, p in batches(split, source):
        s, c = np.zeros_like(scores), np.zeros_like(counts)
        add_grid(s, c, p)
        scores += s
        counts += c
        by_run[RUNS.index(run)] += s.sum(axis=0)
        by_run_n[RUNS.index(run)] += c.sum(axis=0)
    np.savez_compressed(
        OUT / f"{split}-{source}-surface.npz",
        scores=scores,
        counts=counts,
        by_run=by_run,
        by_run_n=by_run_n,
    )
    return scores.sum(axis=0)


def select(scores):
    # No observations for a unit-tail endpoint. Its rate is immaterial there.
    loss = scores[:, :, 0]
    total = loss.sum(axis=0)
    return dict(
        common=total.argmin(axis=1).tolist(),
        common_mae=scores[:, :, 1].sum(axis=0).argmin(axis=1).tolist(),
        monotone=monotone(total),
        by_position=[monotone(part) if part.any() else CURRENT.tolist() for part in loss],
        individual=[part.argmin(axis=1).tolist() if part.any() else None for part in loss],
    )


def tune_minimum(source):
    # Each of the three account/portfolio history combinations gets equal weight.
    sums = np.zeros((3, len(MINIMA)))
    for _, _, p in batches("fit", source, totals=True):
        length = p.support.shape[1]
        row = {(5, 5): 0, (5, 10): 1, (10, 10): 2}[length, p.years]
        for j, minimum in enumerate(MINIMA):
            err = p.errors(np.minimum(p.support / minimum, 1)).sum(axis=2)
            sums[row, j] += np.square(err / (BANDS * length)).sum()
    np.savetxt(
        OUT / f"fit-{source}-minima.csv",
        np.column_stack([MINIMA, sums.T]),
        delimiter=",",
        header="minimum,sse_5_5,sse_5_10,sse_10_10",
        comments="",
    )
    return MINIMA[sums.sum(axis=0).argmin()]


if __name__ == "__main__":
    chosen = {}
    for source in ("pilot", "unit"):
        chosen[source] = select(sum(surface(split, source) for split in DEVELOPMENT))
        # Keep the original single-threshold challenger from the first training run.
        chosen[source]["minimum"] = tune_minimum(source)
        print(source, chosen[source], flush=True)
    (OUT / "locked.json").write_text(json.dumps(chosen, indent=2) + "\n")
