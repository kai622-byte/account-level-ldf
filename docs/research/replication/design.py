"""Fixed design for the supplementary Monte Carlo study."""

import hashlib
from pathlib import Path

from ldf.features.study.report import QUALIFYING
from ldf.features.study.runner import MASTER_SEED, MODES, TUNING_BOOKS, benchmarks
from ldf.features.study.selection import CANDIDATES

HERE = Path(__file__).resolve().parent
SEEDS = tuple(
    int.from_bytes(hashlib.sha256(f"ldf-replication-v1/{i}".encode()).digest()[:8], "big")
    % (2**31 - 1)
    for i in range(1, 33)
)
assert len(set(SEEDS)) == 32 and not set(SEEDS) & {MASTER_SEED, 98630173}
assert TUNING_BOOKS == 200 and len(QUALIFYING) == 11
BOOKS = 1000
NAMES = {m: CANDIDATES + benchmarks(m) for m in MODES}
FIXED = "severity-K300"
