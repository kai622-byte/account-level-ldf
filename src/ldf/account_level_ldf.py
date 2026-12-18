"""Account loss development by claim status. Standard library only, Python 3.10+.

Calibrate once per portfolio and assumption set. Estimate one account's years
together. All amounts are untrended, in the same units as the portfolio.
"""

from bisect import bisect_left
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from math import exp, expm1, isfinite, log, log1p, pow
from types import MappingProxyType

__all__ = [
    "AccountYear",
    "AgeFactors",
    "DevelopedYear",
    "Estimate",
    "Portfolio",
    "PortfolioYear",
    "ReserveAdjustment",
    "Totals",
    "calibrate",
    "estimate",
]


@dataclass(frozen=True, slots=True)
class PortfolioYear:
    """One row of all three triangles, without the unobserved trailing cells."""

    year: int
    incurred: tuple[float, ...]
    reported: tuple[float, ...]
    open: tuple[float, ...]
    exposure: float | None = None


@dataclass(frozen=True, slots=True)
class AccountYear:
    year: int
    age: int  # months
    incurred: float
    reported: float
    open: float
    exposure: float | None = None
    case_reserve: float | None = None  # outstanding on open claims, already in incurred


@dataclass(frozen=True, slots=True)
class AgeFactors:
    loss_factor: float
    count_factor: float
    open_development: float
    incurred_rate: float = field(default=0.0, kw_only=True)

    @property
    def reported_share(self) -> float:
        return 1 / self.count_factor


@dataclass(frozen=True, slots=True)
class FittedAge(AgeFactors):
    support: float
    pooled_support: float
    pool_start: int
    residual: float


@dataclass(frozen=True, slots=True)
class Interval:
    """Split one observed link at a valuation month strictly inside it."""

    lower: int
    age: int
    upper: int

    @property
    def weight(self) -> float:
        return (self.age - self.lower) / (self.upper - self.lower)

    def supports_weibull(self, left: float, right: float) -> bool:
        return self.lower > 0 and left > right > 1

    def factor(self, left: float, right: float, weibull_weight: float = 0.0) -> float:
        if not (isfinite(left) and isfinite(right) and left > 0 and right > 0):
            raise ValueError(f"Age {self.age} requires positive bracketing factors")
        if not weibull_weight or not self.supports_weibull(left, right):
            return right * pow(left / right, 1 - self.weight)

        # A Weibull curve is linear in log cumulative hazard versus log age.
        w = log(self.age / self.lower) / log(self.upper / self.lower)
        a, b = -log1p(-1 / left), -log1p(-1 / right)
        hazard = exp(log(a) + w * (log(b) - log(a)))
        weibull = -1 / expm1(-hazard)
        if weibull_weight == 1:
            return weibull
        return _blend(self.factor(left, right), weibull, weibull_weight)

    def linear(self, left: float, right: float) -> float:
        return left + self.weight * (right - left)

    @property
    def warning(self) -> str:
        return (
            f"Age {self.age} interpolated between {self.lower} and {self.upper} months "
            "using compounded links and linear open-claim development."
        )

    def blend_warning(self, by_age: Mapping[int, FittedAge], weight: float) -> str:
        if not weight:
            return self.warning
        lead = f"Age {self.age} interpolated between {self.lower} and {self.upper} months "
        left, right = by_age[self.lower], by_age[self.upper]
        loss = self.supports_weibull(left.loss_factor, right.loss_factor)
        count = self.supports_weibull(left.count_factor, right.count_factor)
        if not loss and not count:
            return lead + "using compounded links. Neither factor supports Weibull interpolation."
        message = lead + f"with Weibull weight {weight:g} and linear open-claim development."
        if not loss or not count:
            fallback = "count" if loss else "loss"
            message += f" Using a compounded link for the {fallback} factor."
        return message


@dataclass(frozen=True, slots=True)
class YearFactors:
    severity: float
    frequency: float | None
    reported: tuple[float, ...]  # for the account's share of portfolio claims


@dataclass(frozen=True, slots=True)
class Portfolio:
    ages: tuple[int, ...]
    by_age: Mapping[int, FittedAge]
    by_year: Mapping[int, YearFactors]
    closed_load: float
    late_relativity: float
    warnings: tuple[str, ...]
    minimum_support: float = 10.0
    sparse_method: str = "same_age"
    weibull_weight: float = field(default=0.0, kw_only=True)

    def __post_init__(self) -> None:
        w = self.weibull_weight
        if isinstance(w, bool) or not isinstance(w, (int, float)) or not 0 <= w <= 1:
            raise ValueError("weibull_weight must be a number between 0 and 1 inclusive")

    def at_age(self, age: int) -> AgeFactors:
        """Return weighted age-to-ultimate factors and development per open claim."""
        return self._lookup(age, self.weibull_weight)[0]

    def link_ratios(self, start: int, end: int) -> tuple[float, float]:
        """Return incurred and reported-count links from start to end, in months."""
        if not self.ages[0] <= start < end <= self.ages[-1]:
            raise ValueError("Choose two increasing ages within the observed range")
        a, b = self.at_age(start), self.at_age(end)
        if a.loss_factor <= 0 or b.loss_factor <= 0:
            raise ValueError("Link ratios require positive loss factors")
        return a.loss_factor / b.loss_factor, a.count_factor / b.count_factor

    def _lookup(self, age: int, weight: float) -> tuple[AgeFactors, int, Interval | None]:
        if type(age) is not int or age < self.ages[0]:
            raise ValueError(f"Use a whole month at or above the first age {self.ages[0]}")
        k = min(bisect_left(self.ages, age), len(self.ages) - 1)
        right = self.by_age[self.ages[k]]
        if age >= self.ages[k]:
            return right, k, None
        interval = Interval(self.ages[k - 1], age, self.ages[k])
        left = self.by_age[interval.lower]
        factors = AgeFactors(
            interval.factor(left.loss_factor, right.loss_factor, weight),
            interval.factor(left.count_factor, right.count_factor, weight),
            interval.linear(left.open_development, right.open_development),
            incurred_rate=interval.linear(left.incurred_rate, right.incurred_rate),
        )
        return factors, k, interval


@dataclass(frozen=True, slots=True)
class Totals:
    incurred: float
    reported: float
    ultimate_loss: float
    ultimate_count: float
    portfolio_loss: float
    base_ultimate_loss: float = field(kw_only=True)
    reserve_adjustment: float = field(kw_only=True)

    @property
    def reserve_impact(self) -> float:
        """Actual change in ultimate after the annual zero floors."""
        return self.ultimate_loss - self.base_ultimate_loss

    @property
    def loss_factor(self) -> float | None:
        return self.ultimate_loss / self.incurred if self.incurred > 0 else None

    @property
    def count_factor(self) -> float | None:
        return self.ultimate_count / self.reported if self.reported > 0 else None


@dataclass(frozen=True, slots=True)
class DevelopedYear(Totals):
    year: int
    age: int
    open_development: float
    incurred_development: float = field(default=0.0, kw_only=True)
    closed_development: float
    unreported: float
    unreported_count: float
    portfolio_loss_factor: float
    portfolio_count_factor: float
    floored: bool


@dataclass(frozen=True, slots=True)
class Estimate:
    rows: tuple[DevelopedYear, ...]
    totals: Totals
    mode: str
    warnings: tuple[str, ...]


def _finite(*values: float) -> None:
    if not all(
        isinstance(v, (int, float)) and not isinstance(v, bool) and isfinite(v) for v in values
    ):
        raise ValueError("Expected finite numbers. Check missing values and units.")


def _check_counts(year: int, reported: float, opened: float) -> None:
    if not 0 <= opened <= reported:
        raise ValueError(f"{year} requires 0 <= open count <= reported count")


@dataclass(frozen=True, slots=True, kw_only=True)
class ReserveAdjustment:
    """Extra open-claim correction relative to the portfolio's reserving practice.

    Choose one basis. percent=20 adds 20% of booked outstanding case reserves.
    per_open=500 adds 500 currency units per open claim. through_age is inclusive.
    """

    percent: float = 0.0
    per_open: float = 0.0
    through_age: int | None = None

    def __post_init__(self) -> None:
        _finite(self.percent, self.per_open)
        if self.percent and self.per_open:
            raise ValueError("Choose either a reserve percentage or an amount per open claim")
        if self.percent < -100:
            raise ValueError("Reserve adjustment cannot reduce booked reserves by more than 100%")
        if self.through_age is not None and (
            type(self.through_age) is not int or self.through_age < 1
        ):
            raise ValueError("Reserve adjustment age must be a positive whole number of months")

    @property
    def active(self) -> bool:
        return bool(self.percent or self.per_open)

    def amount(
        self,
        *,
        year: int,
        age: int,
        incurred: float,
        open_count: float,
        case_reserve: float | None,
    ) -> float:
        """Return the signed correction before the annual ultimate loss floor."""
        if case_reserve is not None:
            _finite(case_reserve)
            if case_reserve < 0 or case_reserve > max(incurred, 0.0):
                raise ValueError(f"{year} case reserve must be nonnegative and within incurred")
            if case_reserve and not open_count:
                raise ValueError(f"{year} has a case reserve but no open claims")
        if (
            not self.active
            or not open_count
            or (self.through_age is not None and age > self.through_age)
        ):
            return 0.0
        if case_reserve is None and (self.percent or self.per_open < 0):
            raise ValueError(f"{year} needs a booked case reserve for this adjustment")
        if self.percent:
            change = case_reserve * (self.percent / 100)
        else:
            change = self.per_open * open_count
            if case_reserve is not None and change < -case_reserve:
                # Three releases of 0.10 can exceed a 0.30 balance by one binary ulp.
                if -change - case_reserve > 1e-9:
                    raise ValueError(f"{year} reserve reduction exceeds the booked case reserve")
                change = -case_reserve
        _finite(change)
        return change


_TAIL_CAUTION = (
    "At 120 months (10 years) or later, few portfolio open claims make development "
    "uncertain. Use affected account LDFs with caution. Review the tail and open files."
)


def _thin_age_rates(
    age: int,
    balance: float,
    open_base: float,
    incurred_base: float,
    opens: float,
    minimum: float,
) -> tuple[float, float, str]:
    """Split one later age's signed balance, preserving its total whenever feasible."""
    claims = "claim" if opens == 1 else "claims"
    message = f"Age {age} has {opens:g} portfolio open {claims}. "
    if incurred_base <= 0:
        if open_base <= 0:
            return 0.0, 0.0, message + f"Residual {balance:,.0f} unallocated. No positive base."
        return balance / open_base, 0.0, message + "No positive incurred. Using open claims only."
    # Only called below the support threshold or with zero opens. The threshold
    # is a modeling choice, separate from credibility for the unreported count.
    weight = opens / minimum if open_base > 0 and minimum > 0 else 0.0
    d = weight * balance / open_base if open_base > 0 else 0.0
    rate = (1 - weight) * balance / incurred_base
    message += (
        f"Same-age allocation uses {100 * weight:g}% on open claims "
        "and the rest on positive incurred."
    )
    return d, rate, message


def _factors(
    triangle: list[tuple[float, ...]], ages: tuple[int, ...], tail: float, label: str
) -> list[float]:
    # Only origins observed at both ages contribute to each volume-weighted link.
    factors = [tail] * len(ages)
    product = 1.0
    for k in range(len(ages) - 2, -1, -1):
        pairs = triangle[: len(triangle) - k - 1]
        base = sum(row[k] for row in pairs)
        if base <= 0:
            raise ValueError(f"Undefined {label} link at age {ages[k]} (nonpositive base)")
        product *= sum(row[k + 1] for row in pairs) / base
        factors[k] = product * tail
    _finite(*factors)
    return factors


def _youngest_support_warning(age: int, opens: float, minimum_support: float) -> str:
    claims = "claim" if opens == 1 else "claims"
    return (
        f"Age {age} has only {opens:g} open {claims}, below the minimum of {minimum_support:g}. "
        "There is no earlier age to pool with. Use the estimate with caution."
    )


def calibrate(
    ages: tuple[int, ...],
    years: Sequence[PortfolioYear],
    *,
    tail_incurred: float = 1.0,
    tail_count: float = 1.0,
    closed_load: float = 0.0,
    late_relativity: float = 1.0,
    minimum_support: float = 10.0,
    weibull_weight: float = 0.0,
    sparse_method: str = "same_age",
) -> Portfolio:
    """Fit increasing ages. Use sparse_method="pooled" to reproduce the original study.

    weibull_weight is the share of the two-point Weibull projection between
    observed ages, from 0 (compounded, default) to 1 (Weibull where supported).
    """
    if sparse_method not in ("same_age", "pooled"):
        raise ValueError("Choose same_age or pooled for sparse_method")
    _finite(tail_incurred, tail_count, closed_load, late_relativity, minimum_support)
    if tail_incurred <= 0 or tail_count < 1 or late_relativity < 0 or minimum_support < 0:
        raise ValueError("Invalid tail, late-report relativity or minimum support")
    if not 1 <= len(ages) <= len(years):
        raise ValueError("Need at least one age and at least as many years as ages")
    for labels in (ages, tuple(y.year for y in years)):
        if any(type(v) is not int for v in labels) or sorted(set(labels)) != list(labels):
            raise ValueError("Years and ages must be strictly increasing whole numbers")
    for i, y in enumerate(years):
        size = min(len(ages), len(years) - i)
        if any(len(row) != size for row in (y.incurred, y.reported, y.open)):
            raise ValueError(f"Expected {size} observed cells in each triangle for {y.year}")
        _finite(*y.incurred, *y.reported, *y.open)
        for n, o in zip(y.reported, y.open, strict=True):
            _check_counts(y.year, n, o)
        if (y.exposure is None) != (years[0].exposure is None):
            raise ValueError("Provide portfolio exposure for all years or none")
        if y.exposure is not None:
            _finite(y.exposure)
            if y.exposure <= 0:
                raise ValueError(f"Portfolio exposure must be positive for {y.year}")

    loss = _factors([y.incurred for y in years], ages, tail_incurred, "incurred")
    count = _factors([y.reported for y in years], ages, tail_count, "reported count")
    warnings = []
    if len(ages) > 1 and tail_incurred == 1 and loss[-2] > 1.005:
        warnings.append(f"Last incurred link is {loss[-2]:.4f}. A tail factor may be needed.")

    # Project each origin's latest observed cell to get its cost per ultimate claim.
    by_year = {}
    ultimate_loss = []
    ultimate_count = []
    for y in years:
        k = len(y.incurred) - 1
        amount = y.incurred[k] * loss[k]
        claims = y.reported[k] * count[k]
        _finite(amount, claims)
        if claims <= 0:
            raise ValueError(f"No ultimate claims to estimate severity for {y.year}")
        ultimate_loss.append(amount)
        ultimate_count.append(claims)
        frequency = None if y.exposure is None else claims / y.exposure
        if frequency is not None:
            _finite(frequency)
        by_year[y.year] = YearFactors(amount / claims, frequency, tuple(y.reported))

    # Deduct closed and late costs once, before allocating the remaining balance.
    by_age = {}
    support: list[float] = []
    denominators: list[float] = []
    carried: list[float] = []
    previous_late = 1.0
    for k, age in enumerate(ages):
        if count[k] <= 0:
            raise ValueError(f"Nonpositive count factor at age {age}")
        share = 1 / count[k]
        late = (1 - share) * late_relativity
        if share > 1 + 1e-12 or late > 1 or late > previous_late + 1e-12:
            raise ValueError(f"Inconsistent reported or late share at age {age}")
        previous_late = late
        development = closed_cost = late_cost = denominator = opens = incurred_base = 0.0
        for i, y in enumerate(years[: len(years) - k]):
            severity = by_year[y.year].severity
            development += ultimate_loss[i] - y.incurred[k]
            closed_cost += severity * (y.reported[k] - y.open[k])
            late_cost += severity * (ultimate_count[i] - y.reported[k])
            denominator += severity * y.open[k]
            incurred_base += max(y.incurred[k], 0.0)
            opens += y.open[k]
        balance = development - closed_load * closed_cost - late_relativity * late_cost
        support.append(opens)
        denominators.append(denominator)
        carried.append(balance if opens else 0.0)
        start = k
        pooled = opens
        rate = 0.0
        # The first age has no earlier age to borrow from. Preserve its direct fit.
        thin = k > 0 and sparse_method == "same_age" and (opens < minimum_support or not opens)
        if thin:
            d, rate, message = _thin_age_rates(
                age, balance, denominator, incurred_base, opens, minimum_support
            )
            warnings.append(message)
        else:
            while start and pooled < minimum_support:
                start -= 1
                pooled += support[start]
            base = sum(denominators[start:])
            d = sum(carried[start:]) / base if base > 0 else 0.0
        residual = balance - d * denominator - rate * incurred_base
        _finite(share, d, rate, residual, pooled)
        by_age[age] = FittedAge(
            loss[k], count[k], d, opens, pooled, ages[start], residual, incurred_rate=rate
        )
        if age >= 120 and opens < max(10, minimum_support) and _TAIL_CAUTION not in warnings:
            warnings.append(_TAIL_CAUTION)
        if k == 0 and opens < minimum_support:
            warnings.append(_youngest_support_warning(age, opens, minimum_support))
        if start < k:
            warnings.append(f"Age {age} pooled from age {ages[start]} ({pooled:g} open claims)")
        if opens == 0 and not thin:
            warnings.append(f"Age {age} has no open claims. Residual {residual:,.0f} unallocated.")
        if d < 0:
            warnings.append(
                f"Age {age} has negative open development {d:.4f} at r={late_relativity:g}"
            )
    return Portfolio(
        tuple(ages),
        MappingProxyType(by_age),
        MappingProxyType(by_year),
        closed_load,
        late_relativity,
        tuple(warnings),
        minimum_support,
        sparse_method,
        weibull_weight=weibull_weight,
    )


def _blend(current: float, weibull: float, weight: float) -> float:
    if current == weibull:
        return current
    return (1 - weight) * current + weight * weibull


def _blend_year(a: DevelopedYear, b: DevelopedYear, w: float) -> DevelopedYear:
    # The inputs, reserve adjustment and open/closed development are shared.
    return replace(
        a,
        ultimate_loss=_blend(a.ultimate_loss, b.ultimate_loss, w),
        base_ultimate_loss=_blend(a.base_ultimate_loss, b.base_ultimate_loss, w),
        ultimate_count=_blend(a.ultimate_count, b.ultimate_count, w),
        portfolio_loss=_blend(a.portfolio_loss, b.portfolio_loss, w),
        portfolio_loss_factor=_blend(a.portfolio_loss_factor, b.portfolio_loss_factor, w),
        portfolio_count_factor=_blend(a.portfolio_count_factor, b.portfolio_count_factor, w),
        unreported=_blend(a.unreported, b.unreported, w),
        unreported_count=_blend(a.unreported_count, b.unreported_count, w),
        floored=a.floored or b.floored,
    )


def estimate(
    portfolio: Portfolio,
    rows: Sequence[AccountYear],
    *,
    credibility: float = 10.0,
    policy_year: bool = False,
    reserve_adjustment: ReserveAdjustment = ReserveAdjustment(),
) -> Estimate:
    """Pool all years for each interpolation method, then blend the projections."""
    if not isinstance(reserve_adjustment, ReserveAdjustment):
        raise ValueError("Supply the reserve assumption as a ReserveAdjustment")
    if not 1 <= len(rows) <= 10:
        raise ValueError("Supply one to ten years of account history")
    if len({r.year for r in rows}) != len(rows):
        raise ValueError("Duplicate account year")
    _finite(credibility)
    if credibility < 0:
        raise ValueError("Credibility constant must be nonnegative")

    # Each endpoint must pool all years and apply its own annual floors before
    # mixing. Pooling from a blended count factor gives a different estimate.
    w = portfolio.weibull_weight
    results, reported, mode, warnings = _project(
        portfolio, rows, credibility, policy_year, reserve_adjustment, use_weibull=w == 1
    )
    if 0 < w < 1 and any(
        r.age < portfolio.ages[-1] and r.age not in portfolio.by_age for r in results
    ):
        other, _, _, extra = _project(
            portfolio, rows, credibility, policy_year, reserve_adjustment, use_weibull=True
        )
        results = [_blend_year(a, b, w) for a, b in zip(results, other, strict=True)]
        warnings.extend(extra)

    totals = Totals(
        sum(r.incurred for r in results),
        reported,
        sum(r.ultimate_loss for r in results),
        sum(r.ultimate_count for r in results),
        sum(r.portfolio_loss for r in results),
        base_ultimate_loss=sum(r.base_ultimate_loss for r in results),
        reserve_adjustment=sum(r.reserve_adjustment for r in results),
    )
    _finite(
        totals.incurred,
        reported,
        totals.ultimate_loss,
        totals.ultimate_count,
        totals.portfolio_loss,
        totals.base_ultimate_loss,
        totals.reserve_adjustment,
    )
    return Estimate(tuple(results), totals, mode, tuple(dict.fromkeys(warnings)))


def _project(
    portfolio: Portfolio,
    rows: Sequence[AccountYear],
    credibility: float,
    policy_year: bool,
    reserve_adjustment: ReserveAdjustment,
    *,
    use_weibull: bool,
) -> tuple[list[DevelopedYear], float, str, list[str]]:
    weight = 1.0 if use_weibull else 0.0
    warnings = list(portfolio.warnings)
    last = portfolio.ages[-1]
    has_exposure = rows[0].exposure is not None
    use_exposure = False
    interpolated = False
    prepared = []
    reported = expected = portfolio_reports = 0.0
    for row in rows:
        if type(row.year) is not int or type(row.age) is not int:
            raise ValueError("Year and age must be whole numbers")
        _finite(row.incurred, row.reported, row.open)
        _check_counts(row.year, row.reported, row.open)
        if (row.exposure is not None) != has_exposure:
            raise ValueError("Provide account exposure for all years or none")
        if row.exposure is not None:
            _finite(row.exposure)
            if row.exposure < 0:
                raise ValueError(f"Negative account exposure for {row.year}")
        origin = portfolio.by_year.get(row.year)
        if origin is None:
            raise ValueError(f"Year {row.year} is absent from the portfolio")
        factors, k, interval = portfolio._lookup(row.age, weight)
        if row.age > last:
            warnings.append(f"Age {row.age} exceeds the last age. Using age {last} and the tail.")
        if interval:
            interpolated = True
            warnings.append(interval.blend_warning(portfolio.by_age, portfolio.weibull_weight))
        if row.age >= 120 and any(
            portfolio.by_age[a].support < max(10, portfolio.minimum_support)
            for a in portfolio.ages[k - int(interval is not None) : k + 1]
        ):
            warnings.append(_TAIL_CAUTION)
        if interval and k < len(origin.reported):
            portfolio_reports += interval.linear(origin.reported[k - 1], origin.reported[k])
        else:
            portfolio_reports += origin.reported[min(k, len(origin.reported) - 1)]
        # Without exposure, every year has unit weight in the pooled frequency.
        prior = 1.0
        if row.exposure is not None and origin.frequency is not None:
            use_exposure = True
            prior = row.exposure * origin.frequency
        reported += row.reported
        expected += prior * factors.reported_share
        prepared.append((row, factors, origin.severity, prior))

    # Credibility-weighted observed/expected simplifies to this single ratio.
    # With no exposure, unit priors and K=0 give the pooled count per year.
    k_prior = credibility if use_exposure else 0.0
    _finite(reported + k_prior, expected + k_prior)
    if expected + k_prior == 0:
        raise ValueError("Zero expected reports require positive credibility constant K")
    scale = (reported + k_prior) / (expected + k_prior)
    if not use_exposure:
        if has_exposure:
            warnings.append("Portfolio has no exposure. Pooled the account's years.")
        if reported == 0:
            warnings.append("No exposure and no reported claims. Unreported count is zero.")

    results = []
    for row, f, severity, prior in prepared:
        missing = scale * prior * (1 - f.reported_share)
        opened = f.open_development * severity * row.open
        by_incurred = f.incurred_rate * max(row.incurred, 0.0)
        closed = portfolio.closed_load * severity * (row.reported - row.open)
        late = portfolio.late_relativity * severity * missing
        base = row.incurred + (opened + closed + late + by_incurred)
        adjustment = reserve_adjustment.amount(
            year=row.year,
            age=row.age,
            incurred=row.incurred,
            open_count=row.open,
            case_reserve=row.case_reserve,
        )
        raw = base + adjustment
        benchmark = row.incurred + (f.loss_factor - 1) * row.incurred
        _finite(raw, benchmark, missing)
        if raw < 0:
            note = ""
            if interpolated and 0 < portfolio.weibull_weight < 1:
                note = (
                    " in the Weibull projection" if use_weibull else " in the compounded projection"
                )
            warnings.append(f"Ultimate loss floored at zero for {row.year}{note}")
        results.append(
            DevelopedYear(
                incurred=row.incurred,
                reported=row.reported,
                ultimate_loss=max(raw, 0.0),
                ultimate_count=row.reported + max(missing, 0.0),
                portfolio_loss=max(benchmark, 0.0),
                base_ultimate_loss=max(base, 0.0),
                reserve_adjustment=adjustment,
                year=row.year,
                age=row.age,
                open_development=opened,
                incurred_development=by_incurred,
                closed_development=closed,
                unreported=late,
                unreported_count=missing,
                portfolio_loss_factor=f.loss_factor,
                portfolio_count_factor=f.count_factor,
                floored=raw < 0,
            )
        )

    if reserve_adjustment.active and not any(r.reserve_adjustment for r in results):
        warnings.append("No eligible open claim amount for the selected reserve adjustment.")
    if policy_year:
        warnings.append("Policy years treated as accident years. Exposure timing may differ.")
    if portfolio_reports > 0 and reported / portfolio_reports > 0.20:
        warnings.append(
            f"Account holds {reported / portfolio_reports:.0%} of portfolio reports in these "
            "cells. Calibration partly reflects its own experience."
        )
    mode = "with exposure" if use_exposure else "without exposure"
    return results, reported, mode, warnings
