from dataclasses import dataclass

import numpy as np

from ldf.features.development import Calibration
from ldf.features.estimators.interface import Context, EstimatorInputError, EstimatorSettings
from ldf.shared import AccountRows


@dataclass(frozen=True)
class UnreportedCounts:
    count: np.ndarray
    relativity: np.ndarray
    credibility: np.ndarray
    fallbacks: tuple[str, ...]
    warnings: tuple[str, ...]


def unreported_counts(
    calibration: Calibration, rows: AccountRows, settings: EstimatorSettings | None = None
) -> UnreportedCounts:
    return counts_in(Context(calibration, rows, settings or EstimatorSettings()))


def counts_in(context: Context) -> UnreportedCounts:
    if "unreported" not in context.cache:
        context.cache["unreported"] = _compute(context)
    return context.cache["unreported"]


def _compute(context: Context) -> UnreportedCounts:
    share = context.reported_share
    reported = context.reported
    pooled_reported = context.group_sum(reported)
    warnings = []
    if context.has_exposure:
        exposure = np.asarray(context.rows.exposure, dtype=float)
        prior = context.at_origin(context.calibration.frequency) * exposure
        expected_reported = context.group_sum(prior * share)
        k = context.settings.credibility
        if k == 0 and np.any(expected_reported == 0):
            raise EstimatorInputError(
                "Zero expected reports require positive credibility constant K"
            )
        weight = expected_reported / (expected_reported + k)
        observed = np.divide(
            pooled_reported,
            expected_reported,
            out=np.ones_like(pooled_reported),
            where=expected_reported > 0,
        )
        relativity = weight * observed + (1 - weight)
        count = context.per_row(relativity) * prior * (1 - share)
        return UnreportedCounts(
            count=count,
            relativity=context.per_row(relativity),
            credibility=context.per_row(weight),
            fallbacks=(),
            warnings=(),
        )
    fallbacks = ["unreported count pooled across the account's years (no exposure)"]
    if context.rows.exposure is not None:
        warnings.append(
            "account exposure was given but the portfolio "
            "has none; the pooled unreported count is used"
        )
    pooled_share = context.group_sum(share)
    per_reported = pooled_reported / pooled_share
    count = (1 - share) * context.per_row(per_reported)
    if np.any(pooled_reported == 0):
        warnings.append(
            "no exposure and no reported claims in any year: the unreported count is zero"
        )
    return UnreportedCounts(
        count=count,
        relativity=np.full(len(count), np.nan),
        credibility=np.full(len(count), np.nan),
        fallbacks=tuple(fallbacks),
        warnings=tuple(warnings),
    )
