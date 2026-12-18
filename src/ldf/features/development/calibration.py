from dataclasses import dataclass

import numpy as np

from ldf.account_level_ldf import _TAIL_CAUTION, _thin_age_rates, _youngest_support_warning
from ldf.features.development.factors import (
    BookInputError,
    Development,
    fit_development,
    observed_lengths,
)
from ldf.shared import BookTriangles

DEFAULT_MINIMUM_SUPPORT = 10.0


@dataclass(frozen=True)
class Calibration:
    book: BookTriangles
    development: Development
    closed_load: np.ndarray
    late_relativity: np.ndarray
    minimum_support: float
    open_development: np.ndarray
    incurred_rate: np.ndarray
    support: np.ndarray
    pooled: np.ndarray
    pool_start: np.ndarray
    pooled_support: np.ndarray
    residual: np.ndarray
    unallocated: np.ndarray
    open_share: np.ndarray
    open_development_all: np.ndarray
    reported_development_share: np.ndarray
    diagonal_difference: np.ndarray
    frequency: np.ndarray | None
    pure_premium: np.ndarray | None
    warnings: tuple[str, ...]

    @property
    def ages(self) -> np.ndarray:
        return self.development.ages

    @property
    def origins(self) -> np.ndarray:
        return self.development.origins


def _per_age(value, n_ages: int, name: str) -> np.ndarray:
    array = np.broadcast_to(np.asarray(value, dtype=float), (n_ages,)).copy()
    if not np.all(np.isfinite(array)):
        raise BookInputError(f"{name} must be a finite number at every age")
    return array


def _check_late_relativity(late: np.ndarray, reported_share: np.ndarray, ages) -> None:
    overshoot = np.flatnonzero(reported_share > 1.0 + 1e-12)
    if overshoot.size:
        k = overshoot[0]
        raise BookInputError(
            f"the reported counts imply {reported_share[k]:.1%} of ultimate claims reported by age "
            f"{ages[k]}: a reported-count age-to-age factor below 1 or a count tail below 1"
        )
    share = (1.0 - reported_share) * late
    for k, value in enumerate(share):
        if value > 1.0:
            raise BookInputError(
                f"late-report relativity {late[k]:g} at age {ages[k]} implies unreported loss of "
                f"{value:.0%} of ultimate, more than the ultimate holds"
            )
    rising = np.flatnonzero(np.diff(share) > 1e-12)
    if rising.size:
        k = rising[0] + 1
        raise BookInputError(
            f"the unreported share of ultimate implied by the late-report relativity rises from "
            f"{share[k - 1]:.1%} at age {ages[k - 1]} to {share[k]:.1%} at age {ages[k]}"
        )


def _column_sums(values: np.ndarray, observed: np.ndarray) -> np.ndarray:
    return np.where(observed, values, 0.0).sum(axis=0)


def _pool(numerator, denominator, support, minimum_support):
    n_ages = len(support)
    start = np.arange(n_ages)
    for k in range(n_ages):
        if support[k] >= minimum_support:
            continue
        total = support[k]
        while start[k] > 0 and total < minimum_support:
            start[k] -= 1
            total += support[start[k]]
    carried = np.where(support > 0, numerator, 0.0)
    development = np.zeros(n_ages)
    pooled_support = np.zeros(n_ages)
    for k in range(n_ages):
        window = slice(start[k], k + 1)
        den = denominator[window].sum()
        pooled_support[k] = support[window].sum()
        development[k] = carried[window].sum() / den if den > 0 else 0.0
    return development, start, pooled_support


def calibrate(
    book: BookTriangles,
    tail_incurred: float = 1.0,
    tail_count: float = 1.0,
    closed_load=0.0,
    late_relativity=1.0,
    minimum_support: float = DEFAULT_MINIMUM_SUPPORT,
    sparse_method: str = "pooled",
) -> Calibration:
    """Keep the study's original pooling by default. Calculators select same_age."""
    if sparse_method not in ("same_age", "pooled"):
        raise BookInputError("Choose same_age or pooled for sparse_method")
    if not np.isfinite(minimum_support) or minimum_support < 0:
        raise BookInputError("Minimum support must be finite and nonnegative")
    development = fit_development(book, tail_incurred, tail_count)
    ages = development.ages
    n_origins, n_ages = book.incurred.values.shape
    closed = _per_age(closed_load, n_ages, "closed-claim load")
    late = _per_age(late_relativity, n_ages, "late-report relativity")
    _check_late_relativity(late, development.reported_share, ages)

    observed = np.arange(n_ages)[None, :] < observed_lengths(n_origins, n_ages)[:, None]
    incurred = book.incurred.values
    open_ = book.open_counts.values
    reported = book.reported_counts.values
    severity = development.severity[:, None]
    ultimate = development.ultimate_loss[:, None]
    unreported = development.ultimate_count[:, None] - reported

    total_development = _column_sums(ultimate - incurred, observed)
    late_cost = _column_sums(severity * unreported, observed)
    closed_cost = _column_sums(severity * (reported - open_), observed)
    denominator = _column_sums(severity * open_, observed)
    support = _column_sums(open_, observed)
    numerator = total_development - closed * closed_cost - late * late_cost

    open_development, start, pooled_support = _pool(
        numerator, denominator, support, minimum_support if sparse_method == "pooled" else 0
    )
    incurred_rate = np.zeros(n_ages)
    incurred_base = _column_sums(np.maximum(incurred, 0.0), observed)
    thin = (support < minimum_support) | (support == 0)
    thin &= (np.arange(n_ages) > 0) & (sparse_method == "same_age")
    messages = {}
    for k in np.flatnonzero(thin):
        open_development[k], incurred_rate[k], messages[k] = _thin_age_rates(
            ages[k], numerator[k], denominator[k], incurred_base[k], support[k], minimum_support
        )
    # The open-only research benchmark retains the study's original definition.
    open_development_all, _, _ = _pool(total_development, denominator, support, minimum_support)
    residual = numerator - open_development * denominator - incurred_rate * incurred_base

    rows = np.arange(n_origins)
    latest = development.latest_age_index
    diagonal = (
        incurred[rows, latest]
        + open_development[latest] * development.severity * open_[rows, latest]
        + closed[latest] * development.severity * (reported - open_)[rows, latest]
        + late[latest] * development.severity * unreported[rows, latest]
        + incurred_rate[latest] * np.maximum(incurred[rows, latest], 0.0)
        - development.ultimate_loss
    )

    known = total_development - late * late_cost
    reported_development_share = np.divide(
        known, total_development, out=np.ones(n_ages), where=total_development != 0
    )
    open_share = support / _column_sums(reported, observed)

    pooled = start < np.arange(n_ages)
    warnings = list(development.warnings)
    for k in range(n_ages):
        if thin[k]:
            warnings.append(messages[k])
        if (
            ages[k] >= 120
            and support[k] < max(10, minimum_support)
            and _TAIL_CAUTION not in warnings
        ):
            warnings.append(_TAIL_CAUTION)
        if k == 0 and support[k] < minimum_support:
            warnings.append(_youngest_support_warning(ages[k], support[k], minimum_support))
        if pooled[k]:
            warnings.append(
                f"age {ages[k]} has {support[k]:g} portfolio open claims; d pooled with ages "
                f"{ages[start[k]]} to {ages[k]} ({pooled_support[k]:g} open claims)"
            )
        if support[k] == 0 and not thin[k]:
            warnings.append(
                f"age {ages[k]} has no portfolio open claims; its "
                f"residual of {residual[k]:,.0f} is unallocated"
            )
        if open_development[k] < 0:
            warnings.append(
                f"development per open claim is negative at age {ages[k]} "
                f"({open_development[k]:.3f}) with late-report relativity {late[k]:g}"
            )

    exposure = book.exposure
    return Calibration(
        book=book,
        development=development,
        closed_load=closed,
        late_relativity=late,
        minimum_support=minimum_support,
        open_development=open_development,
        incurred_rate=incurred_rate,
        support=support,
        pooled=pooled,
        pool_start=start,
        pooled_support=pooled_support,
        residual=residual,
        unallocated=np.where(thin, (denominator <= 0) & (incurred_base <= 0), support == 0),
        open_share=open_share,
        open_development_all=open_development_all,
        reported_development_share=reported_development_share,
        diagonal_difference=diagonal,
        frequency=None if exposure is None else development.ultimate_count / exposure,
        pure_premium=None if exposure is None else development.ultimate_loss / exposure,
        warnings=tuple(warnings),
    )
