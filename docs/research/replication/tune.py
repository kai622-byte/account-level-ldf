"""Tune on the 200 dedicated books per run."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor

from design import HERE, QUALIFYING, SEEDS
from engine import read_jsonl, tune

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    path = HERE / "tuning.jsonl"
    done = read_jsonl(path) if path.exists() else {}
    tails = read_jsonl(HERE / "tails.jsonl")
    jobs = [
        tails[s, r] for s in SEEDS for r in QUALIFYING if (s, r) in tails and (s, r) not in done
    ]
    with ProcessPoolExecutor(args.workers) as pool, path.open("a") as out:
        for n, row in enumerate(pool.map(tune, jobs), 1):
            print(json.dumps(row), file=out, flush=True)
            if n % 11 == 0:
                print(f"{n}/{len(jobs)} tuned", flush=True)
