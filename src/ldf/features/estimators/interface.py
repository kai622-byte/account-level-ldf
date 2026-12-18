from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cached_property

import numpy as np

from ldf.account_level_ldf import _TAIL_CAUTION, Interval
from ldf.features.development import Calibration
from ldf.shared import AccountRows


class EstimatorInputError(ValueError):
    pass


@dataclass(frozen=True)
class EstimatorSettings:
    credibility: float = 10.0
    severity_credibility: float = 100.0
    regression_minimum_years: int = 5


@dataclass(frozen=True)
class Estimate:
    name: str
    split: str
    loss: np.ndarray
    count: np.ndarray
    reported: np.ndarray
    reported_count: np.ndarray
    development: np.ndarray
    open_development: np.ndarray
    incurred_development: np.ndarray
    closed_development: np.ndarray
    unreported: np.ndarray
    unreported_count: np.ndarray
    floored: np.ndarray
    fallbacks: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()

    @property
    def loss_factor(self) -> np.ndarray:
        positive = self.reported > 0
        return np.divide(
            self.loss, self.reported, out=np.full(len(self.loss), np.nan), where=positive
        )

    @property
    def count_factor(self) -> np.ndarray:
        positive = self.reported_count > 0
        return np.divide(
            self.count, self.reported_count, out=np.full(len(self.count), np.nan), where=positive
        )


@dataclass
class Context:
    calibration: Calibration
    rows: AccountRows
    settings: EstimatorSettings
    claim_parameters: object = None
    location_warnings: list[str] = field(default_factory=list)
    cache: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        self._locate()

    def _locate(self) -> None:
        cal = self.calibration
        origins = np.asarray(cal.origins)
        ages = np.asarray(cal.ages)
        row_origin = np.asarray(self.rows.origin)
        position = np.clip(np.searchsorted(origins, row_origin), 0, len(origins) - 1)
        missing = origins[position] != row_origin
        if missing.any():
            raise EstimatorInputError(
                f"accident year "
                f"{row_origin[missing][0]} is not among the portfolio's accident years"
            )
        row_age = np.asarray(self.rows.age)
        k = np.clip(np.searchsorted(ages, row_age), 0, len(ages) - 1)
        beyond = row_age > ages[-1]
        below = row_age < ages[0]
        if below.any():
            raise EstimatorInputError(f"account age {row_age[below][0]} is below the first age")
        self.intervals: list[tuple[int, Interval]] = []
        for age in np.unique(row_age[(ages[k] != row_age) & ~beyond]):
            if not np.isfinite(age) or age != int(age):
                raise EstimatorInputError("account ages must be whole months")
            upper = int(np.searchsorted(ages, age))
            interval = Interval(int(ages[upper - 1]), int(age), int(ages[upper]))
            self.intervals.append((upper, interval))
            self.location_warnings.append(interval.warning)
        for age in np.unique(row_age[beyond]):
            self.location_warnings.append(
                f"account age {age} is above the last triangle age {ages[-1]}; "
                "last-age values and the tail are used"
            )
        # A sparse last column can also be reused or interpolated at ten years.
        low = cal.support < max(10, cal.minimum_support)
        left = np.where((ages[k] != row_age) & ~beyond, k - 1, k)
        if np.any((row_age >= 120) & (low[left] | low[k])):
            self.location_warnings.append(_TAIL_CAUTION)
        self.origin_index = position
        self.age_index = k
        self.beyond_last_age = beyond
        self.group = np.unique(np.asarray(self.rows.account), return_inverse=True)[1]
        self.n_groups = int(self.group.max()) + 1 if len(self.group) else 0

    @cached_property
    def incurred(self) -> np.ndarray:
        return np.asarray(self.rows.incurred, dtype=float)

    @cached_property
    def incurred_development(self) -> np.ndarray:
        return self.at_age(self.calibration.incurred_rate) * np.maximum(self.incurred, 0.0)

    @cached_property
    def reported(self) -> np.ndarray:
        return np.asarray(self.rows.reported, dtype=float)

    @cached_property
    def open(self) -> np.ndarray:
        return np.asarray(self.rows.open, dtype=float)

    @cached_property
    def closed(self) -> np.ndarray:
        return self.reported - self.open

    def at_age(self, values: np.ndarray, *, factor: bool = False) -> np.ndarray:
        out = np.asarray(values, dtype=float)[self.age_index]
        for k, interval in self.intervals:
            interpolate = interval.factor if factor else interval.linear
            try:
                out[self.rows.age == interval.age] = interpolate(values[k - 1], values[k])
            except ValueError as error:
                raise EstimatorInputError(str(error)) from None
        return out

    def at_cell(self, values: np.ndarray) -> np.ndarray:
        """Read observed portfolio cells, capping each row at its latest observation."""
        i = self.origin_index
        latest = self.calibration.development.latest_age_index[i]
        out = np.asarray(values, dtype=float)[i, np.minimum(self.age_index, latest)]
        for k, interval in self.intervals:
            mask = (self.rows.age == interval.age) & (latest >= k)
            out[mask] = interval.linear(values[i[mask], k - 1], values[i[mask], k])
        return out

    def at_origin(self, values: np.ndarray) -> np.ndarray:
        return np.asarray(values)[self.origin_index]

    @cached_property
    def severity(self) -> np.ndarray:
        return self.at_origin(self.calibration.development.severity)

    @cached_property
    def to_ultimate(self) -> np.ndarray:
        return self.at_age(self.calibration.development.to_ultimate, factor=True)

    @cached_property
    def count_to_ultimate(self) -> np.ndarray:
        return self.at_age(self.calibration.development.count_to_ultimate, factor=True)

    @cached_property
    def reported_share(self) -> np.ndarray:
        return 1.0 / self.count_to_ultimate

    @property
    def has_exposure(self) -> bool:
        return self.rows.exposure is not None and self.calibration.frequency is not None

    def group_sum(self, values: np.ndarray) -> np.ndarray:
        return np.bincount(self.group, weights=values, minlength=self.n_groups)

    def per_row(self, per_group: np.ndarray) -> np.ndarray:
        return per_group[self.group]

    def require_exposure(self, name: str) -> np.ndarray:
        if self.rows.exposure is None:
            raise EstimatorInputError(f"{name} needs the account's exposure")
        if self.calibration.frequency is None:
            raise EstimatorInputError(f"{name} needs the portfolio's exposure")
        return np.asarray(self.rows.exposure, dtype=float)


def finish(
    name: str,
    context: Context,
    split: str,
    development: np.ndarray,
    unreported_count: np.ndarray,
    open_development: np.ndarray | None = None,
    closed_development: np.ndarray | None = None,
    unreported: np.ndarray | None = None,
    fallbacks: tuple[str, ...] = (),
    warnings: tuple[str, ...] = (),
    incurred_development: np.ndarray | None = None,
) -> Estimate:
    n_rows = len(context.incurred)
    blank = np.full(n_rows, np.nan)
    raw = context.incurred + development
    floored = raw < 0
    loss = np.where(floored, 0.0, raw)
    all_warnings = list(context.location_warnings) + list(warnings)
    for origin in np.asarray(context.rows.origin)[floored]:
        all_warnings.append(
            f"{name}: ultimate below zero floored at zero for accident year {origin}"
        )
    return Estimate(
        name=name,
        split=split,
        loss=loss,
        count=context.reported + np.maximum(unreported_count, 0.0),
        reported=context.incurred,
        reported_count=context.reported,
        development=development,
        open_development=blank if open_development is None else open_development,
        incurred_development=np.zeros(n_rows)
        if incurred_development is None
        else incurred_development,
        closed_development=blank if closed_development is None else closed_development,
        unreported=blank if unreported is None else unreported,
        unreported_count=unreported_count,
        floored=floored,
        fallbacks=tuple(fallbacks),
        warnings=tuple(all_warnings),
    )


@dataclass(frozen=True)
class EstimatorSpec:
    name: str
    role: str
    function: Callable[[Context], Estimate]
    needs_exposure: bool = False
    needs_claim_parameters: bool = False
