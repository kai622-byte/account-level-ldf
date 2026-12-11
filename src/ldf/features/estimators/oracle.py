from dataclasses import dataclass

import numpy as np

from ldf.features.estimators.interface import Context, Estimate, EstimatorInputError, finish


@dataclass(frozen=True)
class AccountTruth:
    severity: np.ndarray
    reported_share: np.ndarray
    open_development: np.ndarray
    closed_development: np.ndarray
    unreported_severity: np.ndarray


@dataclass(frozen=True)
class CeilingInputs:
    ages: np.ndarray
    severity: float
    reported_share: np.ndarray
    open_development: np.ndarray
    closed_development: np.ndarray
    unreported_severity: np.ndarray
    reserve_band_incurred: np.ndarray
    reserve_band_ultimate: np.ndarray
    expected_count: np.ndarray
    account: AccountTruth
    open_claim_row: np.ndarray
    open_claim_incurred: np.ndarray


def _inputs(context: Context, name: str) -> CeilingInputs:
    inputs = context.claim_parameters
    if not isinstance(inputs, CeilingInputs):
        raise EstimatorInputError(
            f"{name} needs claim-level parameters, which only a simulation has"
        )
    if len(inputs.expected_count) != len(context.incurred):
        raise EstimatorInputError(f"{name} claim-level inputs do not match the account rows")
    return inputs


def _age_index(inputs: CeilingInputs, context: Context) -> np.ndarray:
    ages = np.asarray(inputs.ages)
    row_age = np.minimum(np.asarray(context.rows.age), ages[-1])
    index = np.searchsorted(ages, row_age)
    if np.any(ages[np.clip(index, 0, len(ages) - 1)] != row_age):
        raise EstimatorInputError("claim-level parameters lack an account age")
    return index


def _status_ceiling(name, context, severity, share, d, c, r, expected_count) -> Estimate:
    unreported_count = expected_count * (1 - share)
    open_development = d * severity * context.open
    closed_development = c * severity * context.closed
    unreported = r * severity * unreported_count
    return finish(
        name,
        context,
        "status",
        development=open_development + closed_development + unreported,
        unreported_count=unreported_count,
        open_development=open_development,
        closed_development=closed_development,
        unreported=unreported,
    )


def oracle_status_book(context: Context) -> Estimate:
    inputs = _inputs(context, "oracle-status-book")
    k = _age_index(inputs, context)
    return _status_ceiling(
        "oracle-status-book",
        context,
        inputs.severity,
        inputs.reported_share[k],
        inputs.open_development[k],
        inputs.closed_development[k],
        inputs.unreported_severity[k],
        inputs.expected_count,
    )


def oracle_status_account(context: Context) -> Estimate:
    inputs = _inputs(context, "oracle-status-account")
    truth = inputs.account
    return _status_ceiling(
        "oracle-status-account",
        context,
        truth.severity,
        truth.reported_share,
        truth.open_development,
        truth.closed_development,
        truth.unreported_severity,
        inputs.expected_count,
    )


def expected_ultimate_by_incurred(
    incurred: np.ndarray, band_incurred: np.ndarray, band_ultimate: np.ndarray
) -> np.ndarray:
    known = ~(np.isnan(band_incurred) | np.isnan(band_ultimate))
    x, inverse = np.unique(band_incurred[known], return_inverse=True)
    y = np.bincount(inverse, weights=band_ultimate[known]) / np.bincount(inverse)
    if len(x) == 0:
        return np.full(len(incurred), np.nan)
    if len(x) == 1:
        return incurred * y[0] / x[0] if x[0] > 0 else np.full(len(incurred), y[0])
    inside = np.interp(incurred, x, y)
    slope = (y[-1] - y[-2]) / (x[-1] - x[-2])
    return np.where(incurred > x[-1], y[-1] + slope * (incurred - x[-1]), inside)


def oracle_case(context: Context) -> Estimate:
    inputs = _inputs(context, "oracle-case")
    k = _age_index(inputs, context)
    rows = inputs.open_claim_row
    claim_k = k[rows]
    expected_ultimate = np.empty(len(rows))
    for age in np.unique(claim_k):
        mine = claim_k == age
        expected_ultimate[mine] = expected_ultimate_by_incurred(
            inputs.open_claim_incurred[mine],
            inputs.reserve_band_incurred[age],
            inputs.reserve_band_ultimate[age],
        )
    n_rows = len(context.incurred)
    open_ultimate = np.bincount(rows, weights=expected_ultimate, minlength=n_rows)
    open_incurred = np.bincount(rows, weights=inputs.open_claim_incurred, minlength=n_rows)
    open_development = open_ultimate - open_incurred
    closed_development = inputs.closed_development[k] * inputs.severity * context.closed
    unreported_count = inputs.expected_count * (1 - inputs.reported_share[k])
    unreported = inputs.unreported_severity[k] * inputs.severity * unreported_count
    return finish(
        "oracle-case",
        context,
        "status",
        development=open_development + closed_development + unreported,
        unreported_count=unreported_count,
        open_development=open_development,
        closed_development=closed_development,
        unreported=unreported,
    )
