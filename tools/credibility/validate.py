"""Apply the locked fits to independent books and accumulate paired errors."""

import json

import numpy as np

from .design import batches
from .fit import surface
from .simulate import BANDS, HOLDOUT, OUT, REPLICATES

METHODS = (
    "current",
    "incurred",
    "open",
    "sqrt",
    "monotone",
    "by_position",
    "two_by_position",
    "only_two",
    "tuned_minimum",
    "portfolio",
)
VIEWS = (
    "5 of 5",
    "5 of 10",
    "10 of 10",
    "60 open",
    "120 open",
    "60 open, support 2",
    "120 open, support 2",
)


def weights(p, choices):
    q = p.support
    idx = np.clip(q - 1, 0, 8)
    current = np.minimum(q / 10, 1.0)
    by_pos = np.array(choices["by_position"]) / 100
    group = np.where(p.terminal, 1 if p.years == 5 else 2, 0)

    def sparse_only(z):
        return np.where(p.sparse, z, current)

    # Only tuned_minimum also changes the calibration above nine opens.
    return {
        "current": current,
        "incurred": sparse_only(0),
        "open": sparse_only(1),
        "sqrt": np.sqrt(current),
        "monotone": sparse_only(np.array(choices["monotone"])[idx] / 100),
        "by_position": sparse_only(by_pos[group, idx]),
        "two_by_position": np.where(q == 2, by_pos[group, 1], current),
        "only_two": np.where(q == 2, choices["common"][1] / 100, current),
        "tuned_minimum": np.minimum(q / choices["minimum"], 1.0),
    }


def measures(errors, years, mask):
    return np.stack(
        [
            ((errors / (years * BANDS)) ** 2 * mask).sum(axis=1),
            (np.abs(errors) * mask).sum(axis=1),
            (errors * mask).sum(axis=1),
            mask.sum(axis=1),
        ],
        axis=1,
    )


def totals(split, source, choices):
    stats = np.zeros((REPLICATES, len(VIEWS), len(METHODS), 4))
    for _, _, p in batches(split, source, totals=True):
        length = p.support.shape[1]
        view = VIEWS.index(f"{length} of {p.years}")
        rules = weights(p, choices)
        for k, name in enumerate(METHODS):
            err = p.portfolio - p.truth if name == "portfolio" else p.errors(rules[name])
            stats[:, view, k] += measures(err.sum(axis=2), length, np.ones_like(err[:, :, 0]))
            if length == p.years:
                label = f"{length * 12} open"
                opened = p.opened[:, :, -1] > 0
                stats[:, VIEWS.index(label), k] += measures(err[:, :, -1], 1, opened)
                pair = opened & (p.support[:, -1, None] == 2)
                stats[:, VIEWS.index(label + ", support 2"), k] += measures(err[:, :, -1], 1, pair)
    np.save(OUT / f"{split}-{source}-totals.npy", stats)


def validate(splits):
    chosen = json.loads((OUT / "locked.json").read_text())
    for split in splits:
        for source, choices in chosen.items():
            surface(split, source)
            totals(split, source, choices)
            print("Scored", split, source, flush=True)


if __name__ == "__main__":
    validate(HOLDOUT)
