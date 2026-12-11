from dataclasses import dataclass

import numpy as np
import pandas as pd

from ldf.features.simulator import (
    AccountRelativities,
    Scenario,
    relativity_grid,
    simulate_book,
)
from ldf.features.snapshots.valuation import STUDY_AGES, snapshot


@dataclass(frozen=True)
class ClaimParameters:
    ages: np.ndarray
    claim_count: int
    severity: float
    reported_share: np.ndarray
    open_share: np.ndarray
    open_incurred: np.ndarray
    closed_incurred: np.ndarray
    open_development: np.ndarray
    closed_development: np.ndarray
    unreported_severity: np.ndarray
    incurred_factor: np.ndarray
    incurred_tail: float
    count_tail: float
    reserve_band_edges: np.ndarray
    reserve_band_ultimate: np.ndarray
    reserve_band_incurred: np.ndarray


@dataclass(frozen=True)
class Calibration:
    book: ClaimParameters
    grid: AccountRelativities
    grid_parameters: tuple[ClaimParameters, ...]


def _ratio(numerator: np.ndarray, denominator: np.ndarray) -> np.ndarray:
    numerator = np.asarray(numerator, dtype=float)
    denominator = np.asarray(denominator, dtype=float)
    out = np.full(np.broadcast(numerator, denominator).shape, np.nan)
    return np.divide(numerator, denominator, out=out, where=denominator != 0)


def _reserve_bands(
    open_incurred: np.ndarray, open_ultimate: np.ndarray, n_bands: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    if len(open_incurred) == 0:
        return np.full(n_bands - 1, np.nan), np.full(n_bands, np.nan), np.full(n_bands, np.nan)
    edges = np.quantile(open_incurred, np.arange(1, n_bands) / n_bands)
    band = np.searchsorted(edges, open_incurred, side="right")
    counts = np.bincount(band, minlength=n_bands)
    ultimate = np.bincount(band, weights=open_ultimate, minlength=n_bands)
    incurred = np.bincount(band, weights=open_incurred, minlength=n_bands)
    return edges, _ratio(ultimate, counts), _ratio(incurred, counts)


def measure_claim_parameters(
    snapshots: pd.DataFrame, claims: pd.DataFrame, *, reserve_bands: int = 10
) -> ClaimParameters:
    return _measure(snapshots, claims, by_account=False, reserve_bands=reserve_bands)[0]


def measure_account_parameters(
    snapshots: pd.DataFrame, claims: pd.DataFrame, *, reserve_bands: int = 10
) -> dict[int, ClaimParameters]:
    return _measure(snapshots, claims, by_account=True, reserve_bands=reserve_bands)


def _measure(
    snapshots: pd.DataFrame, claims: pd.DataFrame, *, by_account: bool, reserve_bands: int
) -> dict[int, ClaimParameters]:
    claim_ids = claims["claim"].to_numpy()
    claim_order = np.argsort(claim_ids)
    ultimate_by_claim = claims["ultimate"].to_numpy()[claim_order]
    position = np.searchsorted(claim_ids[claim_order], snapshots["claim"].to_numpy())
    ultimate = ultimate_by_claim[position]

    ages = np.unique(snapshots["age"].to_numpy())
    age_index = np.searchsorted(ages, snapshots["age"].to_numpy())
    incurred = snapshots["incurred"].to_numpy()
    is_open = (snapshots["status"] == "open").to_numpy()
    is_closed = (snapshots["status"] == "closed").to_numpy()
    is_unreported = ~(is_open | is_closed)

    if by_account:
        groups, group_index = np.unique(snapshots["account"].to_numpy(), return_inverse=True)
        claim_groups = np.searchsorted(groups, claims["account"].to_numpy())
    else:
        groups = np.array([0])
        group_index = np.zeros(len(snapshots), dtype=np.int64)
        claim_groups = np.zeros(len(claims), dtype=np.int64)
    n_groups, n_ages = len(groups), len(ages)
    cell = group_index * n_ages + age_index

    def total(weights: np.ndarray) -> np.ndarray:
        return np.bincount(cell, weights=weights, minlength=n_groups * n_ages).reshape(
            n_groups, n_ages
        )

    claim_count = np.bincount(claim_groups, minlength=n_groups)
    ultimate_total = np.bincount(
        claim_groups, weights=claims["ultimate"].to_numpy(), minlength=n_groups
    )
    severity = _ratio(ultimate_total, claim_count)
    unit = severity[:, None]

    n_open, n_closed, n_unreported = total(is_open), total(is_closed), total(is_unreported)
    n_reported = n_open + n_closed
    open_incurred = total(incurred * is_open)
    closed_incurred = total(incurred * is_closed)
    open_ultimate = total(ultimate * is_open)
    closed_ultimate = total(ultimate * is_closed)
    unreported_ultimate = total(ultimate * is_unreported)
    reported_incurred = open_incurred + closed_incurred

    open_rows = np.flatnonzero(is_open)
    open_rows = open_rows[np.argsort(cell[open_rows], kind="stable")]
    open_cells = np.split(
        open_rows, np.searchsorted(cell[open_rows], np.arange(1, n_groups * n_ages))
    )

    results = {}
    for g, group in enumerate(groups):
        edges = np.full((n_ages, reserve_bands - 1), np.nan)
        band_ultimate = np.full((n_ages, reserve_bands), np.nan)
        band_incurred = np.full((n_ages, reserve_bands), np.nan)
        for a in range(n_ages):
            rows = open_cells[g * n_ages + a]
            edges[a], band_ultimate[a], band_incurred[a] = _reserve_bands(
                incurred[rows] / severity[g], ultimate[rows] / severity[g], reserve_bands
            )
        results[int(group)] = ClaimParameters(
            ages=ages,
            claim_count=int(claim_count[g]),
            severity=float(severity[g]),
            reported_share=_ratio(n_reported[g], claim_count[g]),
            open_share=_ratio(n_open[g], n_reported[g]),
            open_incurred=_ratio(open_incurred[g], n_open[g] * unit[g]),
            closed_incurred=_ratio(closed_incurred[g], n_closed[g] * unit[g]),
            open_development=_ratio(open_ultimate[g] - open_incurred[g], n_open[g] * unit[g]),
            closed_development=_ratio(
                closed_ultimate[g] - closed_incurred[g], n_closed[g] * unit[g]
            ),
            unreported_severity=_ratio(unreported_ultimate[g], n_unreported[g] * unit[g]),
            incurred_factor=_ratio(ultimate_total[g], reported_incurred[g]),
            incurred_tail=float(_ratio(ultimate_total[g], reported_incurred[g, -1])),
            count_tail=float(_ratio(claim_count[g], n_reported[g, -1])),
            reserve_band_edges=edges,
            reserve_band_ultimate=band_ultimate,
            reserve_band_incurred=band_incurred,
        )
    return results


def calibrate(
    scenario: Scenario,
    seed: int | np.random.SeedSequence,
    *,
    book_scale: float = 20.0,
    claims_per_setting: int = 50_000,
    quantiles: tuple[float, ...] = (0.05, 0.25, 0.5, 0.75, 0.95),
    reserve_bands: int = 10,
) -> Calibration:
    sequence = seed if isinstance(seed, np.random.SeedSequence) else np.random.SeedSequence(seed)
    book_seed, grid_seed = sequence.spawn(2)
    book = simulate_book(scenario, book_seed, exposure_scale=book_scale)
    book_parameters = measure_claim_parameters(
        snapshot(book.events, STUDY_AGES), book.claims, reserve_bands=reserve_bands
    )
    grid = relativity_grid(scenario, quantiles)
    grid_book = simulate_book(
        scenario,
        grid_seed,
        expected_claims=np.full(len(grid), claims_per_setting / scenario.n_years),
        relativities=grid,
    )
    by_account = measure_account_parameters(
        snapshot(grid_book.events, STUDY_AGES), grid_book.claims, reserve_bands=reserve_bands
    )
    return Calibration(
        book=book_parameters,
        grid=grid,
        grid_parameters=tuple(by_account[account] for account in range(len(grid))),
    )
