"""Score each tuned scenario in a separate job."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from time import monotonic

from decisions import decide, decision_path, paths
from design import HERE, QUALIFYING, SEEDS
from engine import read_jsonl, scenario_path, score_run

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--first", type=int, default=1)
    parser.add_argument("--last", type=int, default=len(SEEDS))
    parser.add_argument("--decide", action="store_true", help="Run the selector as seeds finish")
    args = parser.parse_args()
    tuned = read_jsonl(HERE / "tuning.jsonl")
    jobs = [tuned[s, r] for s in SEEDS[args.first - 1 : args.last] for r in QUALIFYING]
    jobs = [x for x in jobs if not scenario_path(x).exists()]
    start = monotonic()
    pending = []
    with ProcessPoolExecutor(args.workers) as pool, ProcessPoolExecutor(1) as analysis:
        submitted = set()
        for n, file in enumerate(pool.map(score_run, jobs), 1):
            if args.decide:
                seed = int(file.split("-")[0])
                if (
                    seed not in submitted
                    and not decision_path(seed).exists()
                    and all(p.exists() for p in paths(seed))
                ):
                    submitted.add(seed)
                    pending.append(analysis.submit(decide, seed))
            if n % 11 == 0 or n == len(jobs):
                print(f"{n}/{len(jobs)} scored, {monotonic() - start:.0f}s, {file}", flush=True)
        for future in pending:
            future.result()
