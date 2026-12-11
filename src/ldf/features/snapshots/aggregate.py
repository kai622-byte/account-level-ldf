from dataclasses import dataclass

import numpy as np
import pandas as pd

from ldf.shared import AccountRows, BookTriangles, Triangle

FIRST_ORIGIN = 2016


@dataclass(frozen=True)
class AccountHistories:
    accounts: np.ndarray
    origins: np.ndarray
    ages: np.ndarray
    incurred: np.ndarray
    reported: np.ndarray
    open: np.ndarray
    exposure: np.ndarray
    valuation_ages: np.ndarray

    def latest(self) -> AccountRows:
        n_accounts, n_origins = len(self.accounts), len(self.origins)
        age_index = np.searchsorted(self.ages, self.valuation_ages)
        rows = np.arange(n_origins)

        def diagonal(values: np.ndarray) -> np.ndarray:
            return values[:, rows, age_index].ravel()

        return AccountRows(
            account=np.repeat(self.accounts, n_origins),
            origin=np.tile(self.origins, n_accounts),
            age=np.tile(self.valuation_ages, n_accounts),
            incurred=diagonal(self.incurred),
            reported=diagonal(self.reported),
            open=diagonal(self.open),
            exposure=self.exposure.ravel(),
        )


@dataclass(frozen=True)
class AccountTruth:
    account: np.ndarray
    origin: np.ndarray
    ultimate_loss: np.ndarray
    ultimate_count: np.ndarray
    expected_ultimate: np.ndarray


def _cell_sums(
    snapshots: pd.DataFrame, group: np.ndarray, n_groups: int, ages: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    age_index = np.searchsorted(ages, snapshots["age"].to_numpy())
    cell = group * len(ages) + age_index
    size = n_groups * len(ages)
    is_open = (snapshots["status"] == "open").to_numpy()
    is_reported = is_open | (snapshots["status"] == "closed").to_numpy()
    incurred = np.bincount(cell, weights=snapshots["incurred"].to_numpy(), minlength=size)
    reported = np.bincount(cell, weights=is_reported, minlength=size)
    opened = np.bincount(cell, weights=is_open, minlength=size)
    return incurred, reported, opened


def _observed(n_origins: int, ages: np.ndarray, valuation_time: float) -> np.ndarray:
    return np.arange(n_origins)[:, None] + ages[None, :] / 12 <= valuation_time


def _origin_count(accounts: pd.DataFrame) -> int:
    return int(accounts["origin"].max()) + 1


def book_triangles(
    snapshots: pd.DataFrame,
    accounts: pd.DataFrame,
    *,
    valuation_time: float = 10.0,
    first_origin: int = FIRST_ORIGIN,
) -> BookTriangles:
    ages = np.unique(snapshots["age"].to_numpy())
    n_origins = _origin_count(accounts)
    sums = _cell_sums(snapshots, snapshots["origin"].to_numpy(), n_origins, ages)
    observed = _observed(n_origins, ages, valuation_time)
    origins = first_origin + np.arange(n_origins)

    def triangle(values: np.ndarray) -> Triangle:
        return Triangle(
            origins=origins,
            ages=ages,
            values=np.where(observed, values.reshape(n_origins, len(ages)), np.nan),
        )

    incurred, reported, opened = sums
    exposure = np.bincount(
        accounts["origin"].to_numpy(),
        weights=accounts["measured_exposure"].to_numpy(),
        minlength=n_origins,
    )
    return BookTriangles(
        incurred=triangle(incurred),
        open_counts=triangle(opened),
        reported_counts=triangle(reported),
        exposure=exposure,
    )


def account_histories(
    snapshots: pd.DataFrame,
    accounts: pd.DataFrame,
    *,
    valuation_time: float = 10.0,
    first_origin: int = FIRST_ORIGIN,
) -> AccountHistories:
    ages = np.unique(snapshots["age"].to_numpy())
    n_origins = _origin_count(accounts)
    account_ids = np.unique(accounts["account"].to_numpy())
    n_accounts = len(account_ids)
    group = (
        np.searchsorted(account_ids, snapshots["account"].to_numpy()) * n_origins
        + snapshots["origin"].to_numpy()
    )
    shape = (n_accounts, n_origins, len(ages))
    observed = _observed(n_origins, ages, valuation_time)[None, :, :]
    incurred, reported, opened = (
        np.where(observed, values.reshape(shape), np.nan)
        for values in _cell_sums(snapshots, group, n_accounts * n_origins, ages)
    )
    exposure = np.zeros((n_accounts, n_origins))
    exposure[
        np.searchsorted(account_ids, accounts["account"].to_numpy()),
        accounts["origin"].to_numpy(),
    ] = accounts["measured_exposure"].to_numpy()
    valuation_ages = np.round(12 * (valuation_time - np.arange(n_origins))).astype(ages.dtype)
    return AccountHistories(
        accounts=account_ids,
        origins=first_origin + np.arange(n_origins),
        ages=ages,
        incurred=incurred,
        reported=reported,
        open=opened,
        exposure=exposure,
        valuation_ages=valuation_ages,
    )


def account_truth(
    claims: pd.DataFrame,
    accounts: pd.DataFrame,
    mean_severity: float,
    *,
    first_origin: int = FIRST_ORIGIN,
) -> AccountTruth:
    n_origins = _origin_count(accounts)
    account_ids = np.unique(accounts["account"].to_numpy())
    n_cells = len(account_ids) * n_origins
    cell = (
        np.searchsorted(account_ids, claims["account"].to_numpy()) * n_origins
        + claims["origin"].to_numpy()
    )
    account_cell = (
        np.searchsorted(account_ids, accounts["account"].to_numpy()) * n_origins
        + accounts["origin"].to_numpy()
    )
    expected = np.zeros(n_cells)
    expected[account_cell] = accounts["expected_claims"].to_numpy() * mean_severity
    return AccountTruth(
        account=np.repeat(account_ids, n_origins),
        origin=np.tile(first_origin + np.arange(n_origins), len(account_ids)),
        ultimate_loss=np.bincount(cell, weights=claims["ultimate"].to_numpy(), minlength=n_cells),
        ultimate_count=np.bincount(cell, minlength=n_cells).astype(float),
        expected_ultimate=expected,
    )
