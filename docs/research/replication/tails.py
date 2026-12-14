"""Repeat the project's independent claim calibration for each scenario."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from design import HERE, QUALIFYING, SEEDS

from ldf.features.study.runner import RESERVE_BANDS, SCENARIOS, measure_parameters, run_index


def measure(job):
    seed, name = job
    stream = np.random.SeedSequence(seed, spawn_key=(run_index(name), 1, 0))
    params = measure_parameters(SCENARIOS[name], stream, reserve_bands=RESERVE_BANDS).book
    return dict(seed=seed, run=name, incurred=params.incurred_tail, count=params.count_tail)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    path = HERE / "tails.jsonl"
    done = (
        {(d["seed"], d["run"]) for d in map(json.loads, path.read_text().splitlines())}
        if path.exists()
        else set()
    )
    jobs = [(s, r) for s in SEEDS for r in QUALIFYING if (s, r) not in done]
    with ProcessPoolExecutor(args.workers) as pool, path.open("a") as out:
        for n, row in enumerate(pool.map(measure, jobs), 1):
            print(json.dumps(row), file=out, flush=True)
            if n % 11 == 0:
                print(f"{n}/{len(jobs)} calibrated", flush=True)
