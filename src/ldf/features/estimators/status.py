from dataclasses import dataclass

import numpy as np

from ldf.features.development import Calibration, observed_lengths
from ldf.features.estimators.counts import counts_in
from ldf.features.estimators.interface import Context, Estimate, finish


def develop_by_status(incurred, open_, closed, severity, d, c, r, unreported_count):
    return incurred + severity * (d * open_ + c * closed + r * unreported_count)


def _status_like(name, context: Context, d, c, r, scale=1.0, fallbacks=()) -> Estimate:
    counts = counts_in(context)
    s = context.severity * scale
    open_development = d * s * context.open
    closed_development = c * s * context.closed
    unreported = r * s * counts.count
    return finish(
        name,
        context,
        "status",
        development=open_development
        + closed_development
        + unreported
        + context.incurred_development,
        incurred_development=context.incurred_development,
        unreported_count=counts.count,
        open_development=open_development,
        closed_development=closed_development,
        unreported=unreported,
        fallbacks=counts.fallbacks + tuple(fallbacks),
        warnings=counts.warnings,
    )


def _balance(context: Context):
    cal = context.calibration
    late = context.at_age(cal.late_relativity)
    for k, interval in context.intervals:
        # For age-specific relativities, preserve the validated loss shares.
        # Interpolating r independently of F could allocate more than 100%.
        left, right = cal.late_relativity[k - 1 : k + 1]
        if left != right:
            shares = cal.development.reported_share
            cost = interval.linear(left * (1 - shares[k - 1]), right * (1 - shares[k]))
            mask = (context.rows.age == interval.age) & (context.reported_share < 1)
            late[mask] = cost / (1 - context.reported_share[mask])
    return (
        context.at_age(cal.open_development),
        context.at_age(cal.closed_load),
        late,
    )


def status(context: Context) -> Estimate:
    return _status_like("status", context, *_balance(context))


def known_count(context: Context) -> Estimate:
    d, c, r = _balance(context)
    share = context.at_age(context.calibration.open_share)
    counts = counts_in(context)
    s = context.severity
    open_development = d * s * share * context.reported
    closed_development = c * s * (1 - share) * context.reported
    unreported = r * s * counts.count
    return finish(
        "known-count",
        context,
        "status",
        development=open_development
        + closed_development
        + unreported
        + context.incurred_development,
        incurred_development=context.incurred_development,
        unreported_count=counts.count,
        open_development=open_development,
        closed_development=closed_development,
        unreported=unreported,
        fallbacks=counts.fallbacks,
        warnings=counts.warnings,
    )


def severity_relativity(context: Context) -> np.ndarray:
    book = context.calibration.book
    book_reported = context.at_cell(book.reported_counts.values)
    book_per_claim = np.divide(
        context.at_cell(book.incurred.values),
        book_reported,
        out=np.zeros(len(book_reported)),
        where=book_reported > 0,
    )
    expected = context.group_sum(context.reported * book_per_claim)
    reported = context.group_sum(context.reported)
    raw = np.divide(
        context.group_sum(context.incurred),
        expected,
        out=np.ones_like(expected),
        where=expected > 0,
    )
    weight = np.where(
        expected > 0, reported / (reported + context.settings.severity_credibility), 0.0
    )
    return context.per_row(weight * raw + (1 - weight))


def status_severity(context: Context) -> Estimate:
    return _status_like(
        "status-severity", context, *_balance(context), scale=severity_relativity(context)
    )


@dataclass(frozen=True)
class RegressionParameters:
    open_development: np.ndarray
    closed_load: np.ndarray
    late_relativity: np.ndarray
    fitted_steps: np.ndarray
    first_balance_age: int


def fit_regression(calibration: Calibration, minimum_years: int) -> RegressionParameters:
    book = calibration.book
    dev = calibration.development
    incurred = book.incurred.values
    open_ = book.open_counts.values
    reported = book.reported_counts.values
    closed = reported - open_
    m, n_ages = incurred.shape
    lengths = observed_lengths(m, n_ages)
    severity = dev.severity
    share = dev.reported_share
    coefficients = np.full((n_ages - 1, 6), np.nan)
    first_balance = n_ages - 1
    for k in range(n_ages - 1):
        rows = lengths >= k + 2
        if rows.sum() < minimum_years:
            first_balance = k
            break
        design = np.column_stack(
            (open_[rows, k], closed[rows, k], reported[rows, k + 1] - reported[rows, k])
        )
        if np.linalg.matrix_rank(design) < 3:
            first_balance = k
            break
        step = (incurred[rows, k + 1] - incurred[rows, k]) / severity[rows]
        coefficients[k, :3] = np.linalg.lstsq(design, step, rcond=None)[0]
        coefficients[k, 3:] = np.clip(
            np.linalg.lstsq(design, open_[rows, k + 1], rcond=None)[0], 0.0, 1.0
        )
    d = calibration.open_development.copy()
    c = calibration.closed_load.copy()
    r = calibration.late_relativity.copy()
    ultimate_of_new = np.zeros(n_ages)
    for k in range(first_balance - 1, -1, -1):
        alpha, beta, eta, stay_open, reopen, new_open = coefficients[k]
        d[k] = alpha + stay_open * d[k + 1] + (1 - stay_open) * c[k + 1]
        c[k] = beta + reopen * d[k + 1] + (1 - reopen) * c[k + 1]
        ultimate_of_new[k] = eta + new_open * d[k + 1] + (1 - new_open) * c[k + 1]
    for k in range(first_balance):
        unreported_share = 1 - share[k]
        if unreported_share <= 0:
            continue
        later = sum(
            (share[step + 1] - share[step]) * ultimate_of_new[step]
            for step in range(k, first_balance)
        )
        r[k] = (later + (1 - share[first_balance]) * calibration.late_relativity[first_balance]) / (
            unreported_share
        )
    return RegressionParameters(
        open_development=d,
        closed_load=c,
        late_relativity=r,
        fitted_steps=~np.isnan(coefficients[:, 0]),
        first_balance_age=first_balance,
    )


def status_regression(context: Context) -> Estimate:
    key = ("regression", context.settings.regression_minimum_years)
    if key not in context.cache:
        context.cache[key] = fit_regression(
            context.calibration, context.settings.regression_minimum_years
        )
    params: RegressionParameters = context.cache[key]
    fallbacks = ()
    if params.first_balance_age < len(context.calibration.ages) - 1:
        age = context.calibration.ages[params.first_balance_age]
        fallbacks = (f"status-regression uses the balance values from age {age}",)
    return _status_like(
        "status-regression",
        context,
        context.at_age(params.open_development),
        context.at_age(params.closed_load),
        context.at_age(params.late_relativity),
        fallbacks=fallbacks,
    )
