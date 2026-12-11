from pathlib import Path

import numpy as np
import pandas as pd

from ldf.features.simulator import SCENARIOS
from ldf.features.study.runner import MASTER_SEED, observe

EXAMPLE_RUN = "S0"
EXAMPLE_BAND = 10.0
MONEY_UNIT = 25_000.0
EXAMPLE_SPAWN_KEY = (0, 9)


def example_observation(master_seed: int = MASTER_SEED):
    seed = np.random.SeedSequence(master_seed, spawn_key=EXAMPLE_SPAWN_KEY)
    observation, _ = observe(SCENARIOS[EXAMPLE_RUN], seed)
    rows = observation.rows
    candidates = [
        a
        for a in np.unique(rows.account)
        if observation.band[rows.account == a][0] == EXAMPLE_BAND
        and rows.open[rows.account == a].sum() > 0
    ]
    return observation, int(candidates[0])


def _triangle_frame(triangle, scale: float = 1.0, digits: int = 2) -> pd.DataFrame:
    frame = pd.DataFrame(
        (triangle.values * scale).round(digits), columns=[str(a) for a in triangle.ages]
    )
    frame.insert(0, "accident_year", triangle.origins)
    return frame


def write_examples(out: Path, master_seed: int = MASTER_SEED) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    observation, account = example_observation(master_seed)
    book = observation.book
    frames = {
        "incurred": _triangle_frame(book.incurred, MONEY_UNIT),
        "open_counts": _triangle_frame(book.open_counts, digits=0),
        "reported_counts": _triangle_frame(book.reported_counts, digits=0),
    }
    exposure = pd.DataFrame({"accident_year": book.origins, "exposure": book.exposure.round(2)})
    frames["incurred"].to_csv(out / "book_incurred.csv", index=False)
    frames["open_counts"].to_csv(out / "book_open_counts.csv", index=False)
    frames["reported_counts"].to_csv(out / "book_reported_counts.csv", index=False)
    exposure.to_csv(out / "book_exposure.csv", index=False)
    with pd.ExcelWriter(out / "book_triangles.xlsx") as writer:
        for name, frame in frames.items():
            frame.to_excel(writer, sheet_name=name, index=False)
        exposure.to_excel(writer, sheet_name="exposure", index=False)
    rows = observation.rows
    mine = rows.account == account
    pd.DataFrame(
        {
            "accident_year": rows.origin[mine],
            "age": rows.age[mine],
            "reported_incurred": (rows.incurred[mine] * MONEY_UNIT).round(2),
            "reported_count": rows.reported[mine].astype(int),
            "open_count": rows.open[mine].astype(int),
            "exposure": rows.exposure[mine].round(2),
        }
    ).to_csv(out / "account_history.csv", index=False)
    return account
