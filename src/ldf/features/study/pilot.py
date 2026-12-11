import json
import math
from pathlib import Path

import pandas as pd

from ldf.features.study.runner import MODES, run
from ldf.features.study.scoring import cell_scores, with_errors

PILOT_RUN = "S0"
PILOT_BAND = 2.0
PRECISION_TARGET = 0.005
DEFAULT_BOOKS = 1000
BOOK_STEP = 1000
MAX_BOOKS = 5000


def pilot_precision(accounts) -> dict[str, float]:
    table = with_errors(accounts[accounts["band"] == PILOT_BAND])
    result = {}
    for mode in MODES:
        scores = cell_scores(table[table["mode"] == mode], "status", "known-count")
        result[mode] = float(scores["se"].iloc[0])
    return result


def planned_books(precision: dict[str, float], pilot_books: int) -> int | None:
    worst = max(precision.values())
    books = DEFAULT_BOOKS
    while worst * math.sqrt(pilot_books / books) > PRECISION_TARGET:
        books += BOOK_STEP
        if books > MAX_BOOKS:
            return None
    return books


def run_pilot(out: Path, books: int = 100, **kwargs) -> dict:
    manifest = run(PILOT_RUN, books, out, **kwargs)
    accounts = pd.read_parquet(Path(out) / PILOT_RUN / "accounts.parquet")
    precision = pilot_precision(accounts)
    planned = planned_books(precision, books)
    summary = {
        "run": PILOT_RUN,
        "books": books,
        "band": PILOT_BAND,
        "standard_error": precision,
        "scaled_to_default_books": {
            mode: se * math.sqrt(books / DEFAULT_BOOKS) for mode, se in precision.items()
        },
        "target": PRECISION_TARGET,
        "planned_books": planned,
        "seconds_per_book": manifest["seconds_per_book"],
        "workers": manifest["workers"],
        "calibration_seconds": manifest["calibration_seconds"],
        "scoring_seconds": manifest["scoring_seconds"],
    }
    (Path(out) / "pilot.json").write_text(json.dumps(summary, indent=2))
    return summary
