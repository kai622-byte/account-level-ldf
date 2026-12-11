from functools import cache

import numpy as np
import pandas as pd

from ldf.features.development import calibrate
from ldf.features.simulator import SCENARIOS, simulate_book
from ldf.features.snapshots import (
    book_triangles,
    measure_claim_parameters,
    snapshot,
)
from ldf.features.snapshots import calibrate as measure_parameters

CLAIMS_PER_YEAR = 10.0


CALIBRATION_SCALE = 60.0
RESERVE_BANDS = 50


@cache
def claim_parameters(name: str):
    return measure_parameters(
        SCENARIOS[name],
        np.random.SeedSequence([7, *name.encode()]),
        book_scale=CALIBRATION_SCALE,
        reserve_bands=RESERVE_BANDS,
    ).book


def _band_line(incurred, band_incurred, band_ultimate):
    known = ~(np.isnan(band_incurred) | np.isnan(band_ultimate))
    x, inverse = np.unique(band_incurred[known], return_inverse=True)
    y = np.bincount(inverse, weights=band_ultimate[known]) / np.bincount(inverse)
    slope = (y[-1] - y[-2]) / (x[-1] - x[-2])
    return np.where(incurred > x[-1], y[-1] + slope * (incurred - x[-1]), np.interp(incurred, x, y))


@cache
def account_years(name: str, accounts: int, seed: int) -> pd.DataFrame:
    scenario = SCENARIOS[name]
    sim = simulate_book(
        scenario,
        np.random.SeedSequence(seed),
        expected_claims=np.full(accounts, CLAIMS_PER_YEAR),
    )
    snaps = snapshot(sim.events)
    params = claim_parameters(name)
    is_open = (snaps["status"] == "open").to_numpy()
    reported = (snaps["status"] != "unreported").to_numpy()
    age_index = np.searchsorted(params.ages, snaps["age"].to_numpy())
    expected = snaps["incurred"].to_numpy() + params.severity * np.nan_to_num(
        params.closed_development[age_index]
    )
    for k in np.unique(age_index[is_open]):
        rows = is_open & (age_index == k)
        expected[rows] = params.severity * _band_line(
            snaps["incurred"].to_numpy()[rows] / params.severity,
            params.reserve_band_incurred[k],
            params.reserve_band_ultimate[k],
        )
    snaps = snaps.assign(
        reported=reported.astype(float),
        open=is_open.astype(float),
        expected_reported=np.where(reported, expected, 0.0),
    )
    cells = snaps.groupby(["account", "origin", "age"])[
        ["reported", "open", "incurred", "expected_reported"]
    ].sum()
    ages = np.sort(snaps["age"].unique())
    full = pd.MultiIndex.from_product(
        [np.arange(accounts), np.arange(scenario.n_years), ages], names=["account", "origin", "age"]
    )
    cells = cells.reindex(full, fill_value=0.0).reset_index()
    totals = sim.claims.groupby(["account", "origin"]).agg(
        claims=("claim", "size"), ultimate=("ultimate", "sum")
    )
    cells = cells.join(totals, on=["account", "origin"]).fillna({"claims": 0, "ultimate": 0.0})
    cells["closed"] = cells["reported"] - cells["open"]
    cells["unreported"] = cells["claims"] - cells["reported"]
    relativity = sim.accounts.groupby("account")["frequency"].first()
    cells["frequency"] = relativity.loc[cells["account"]].to_numpy()
    return cells


@cache
def large_book(name: str, scale: float, seed: int):
    scenario = SCENARIOS[name]
    sim = simulate_book(scenario, np.random.SeedSequence(seed), exposure_scale=scale)
    snaps = snapshot(sim.events)
    return book_triangles(snaps, sim.accounts), measure_claim_parameters(snaps, sim.claims)


def calibrated_development(book, params, closed_load=0.0, late_relativity=1.0):
    return calibrate(
        book,
        tail_incurred=params.incurred_tail,
        tail_count=params.count_tail,
        closed_load=closed_load,
        late_relativity=late_relativity,
    )


def mean_and_se(values) -> tuple[float, float]:
    values = np.asarray(values, dtype=float)
    return float(values.mean()), float(values.std(ddof=1) / np.sqrt(len(values)))


def slope_and_se(x, y) -> tuple[float, float]:
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    centred = x - x.mean()
    slope = float((centred * (y - y.mean())).sum() / (centred**2).sum())
    residual = y - y.mean() - slope * centred
    se = float(np.sqrt((residual**2).sum() / (len(x) - 2) / (centred**2).sum()))
    return slope, se


def correlation_and_se(x, y) -> tuple[float, float]:
    r = float(np.corrcoef(x, y)[0, 1])
    return r, float((1 - r**2) / np.sqrt(len(x) - 1))
