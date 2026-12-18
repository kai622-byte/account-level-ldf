from dataclasses import dataclass, field, replace

import numpy as np
import pandas as pd

from ldf.account_level_ldf import ReserveAdjustment
from ldf.features.calculator.inputs import InputError, check_account
from ldf.features.development import DEFAULT_MINIMUM_SUPPORT, BookInputError, calibrate
from ldf.features.estimators import ESTIMATORS, Context, EstimatorInputError, EstimatorSettings
from ldf.shared import AccountRows, BookTriangles

WITHOUT_EXPOSURE = "without exposure"
WITH_EXPOSURE = "with exposure"
SELECTED_ESTIMATOR = {WITHOUT_EXPOSURE: "status", WITH_EXPOSURE: "status"}
ADJUSTMENT_QUALIFIED = {WITHOUT_EXPOSURE: True, WITH_EXPOSURE: True}
LARGE_SHARE = 0.20
LIMITATIONS = (
    "Portfolio-wide redundant case reserves (development negative and proportional to incurred): "
    "in simulation the adjustment did worse than the portfolio factor.",
    "Accounts that keep claims open after their development has finished (a closure lag "
    "longer than the portfolio's): in simulation the adjustment overstated development and did "
    "worse than developing the account's claims at the portfolio's open share.",
    "One large open claim dominating the account's incurred: development per open claim "
    "understates it when case reserves on large claims are as inadequate in proportion as on "
    "small ones; the portfolio factor does better on such an account.",
    "How much of the adjustment to apply is not settled: in simulation the full adjustment beat "
    "a 75% blend with the portfolio factor on one half of the replicate "
    "portfolios but not, beyond noise, on the other.",
    "All of these results are conditional on the simulated claim process; nothing here was "
    "fitted to a real portfolio.",
)


@dataclass(frozen=True)
class Assumptions:
    tail_incurred: float = 1.0
    tail_count: float = 1.0
    closed_load: float = 0.0
    late_relativity: float = 1.0
    credibility: float = 10.0
    minimum_support: float = DEFAULT_MINIMUM_SUPPORT
    policy_year: bool = False
    book_basis: str = ""
    account_basis: str = ""
    reserve_adjustment: ReserveAdjustment = ReserveAdjustment()
    sparse_method: str = "same_age"


@dataclass(frozen=True)
class CalculatorResult:
    mode: str
    estimator: str
    adjustment_qualified: bool
    rows: pd.DataFrame
    totals: pd.Series
    calibration: pd.DataFrame
    diagonal: pd.DataFrame
    interpolation: pd.DataFrame
    assumptions: pd.DataFrame
    warnings: tuple[str, ...]
    limitations: tuple[str, ...] = field(default=LIMITATIONS)


def _assumption_table(assumptions: Assumptions, mode: str) -> pd.DataFrame:
    reserve = assumptions.reserve_adjustment
    rows = [
        ("Incurred tail factor", f"{assumptions.tail_incurred:g}"),
        ("Count tail factor", f"{assumptions.tail_count:g}"),
        ("Closed-claim load c (units of severity)", f"{assumptions.closed_load:g}"),
        ("Late-report severity relativity r", f"{assumptions.late_relativity:g}"),
        (
            "Minimum portfolio open claims per age",
            f"{assumptions.minimum_support:g}",
        ),
        ("Method for later ages below minimum support", assumptions.sparse_method),
        ("Reserve adjustment (% of booked case reserves)", f"{reserve.percent:.15g}"),
        ("Reserve adjustment per open claim", f"{reserve.per_open:.15g}"),
        ("Reserve adjustment through age (months)", str(reserve.through_age or "All ages")),
    ]
    if mode == WITH_EXPOSURE:
        rows.append(
            ("Credibility constant K for the unreported count", f"{assumptions.credibility:g}")
        )
    else:
        rows.append(("Unreported count", "pooled across the account's years (no exposure)"))
    rows.append(
        (
            "Account basis",
            "policy year read as accident year" if assumptions.policy_year else "accident year",
        )
    )
    if assumptions.book_basis or assumptions.account_basis:
        rows.append(
            (
                "Loss basis, portfolio / account",
                f"{assumptions.book_basis or 'not given'} / "
                f"{assumptions.account_basis or 'not given'}",
            )
        )
    return pd.DataFrame(rows, columns=["Assumption", "Value"])


def _interpolation(context: Context) -> pd.DataFrame:
    """Show split links separately so estimated points never look like observed cells."""
    records = []
    dev = context.calibration.development
    for k, interval in context.intervals:
        i = np.flatnonzero(context.rows.age == interval.age)[0]
        loss = context.to_ultimate[i]
        count = context.count_to_ultimate[i]
        d = context.calibration.open_development
        rate = context.calibration.incurred_rate
        records.append(
            {
                "from": interval.lower,
                "age": interval.age,
                "to": interval.upper,
                "loss link to age": dev.to_ultimate[k - 1] / loss,
                "loss link after age": loss / dev.to_ultimate[k],
                "portfolio loss factor": loss,
                "count link to age": dev.count_to_ultimate[k - 1] / count,
                "count link after age": count / dev.count_to_ultimate[k],
                "portfolio count factor": count,
                "development per open claim d": interval.linear(d[k - 1], d[k]),
                "rate on positive incurred": interval.linear(rate[k - 1], rate[k]),
            }
        )
    return pd.DataFrame(records)


def _large_share_warning(context: Context) -> str | None:
    book_total = context.at_cell(context.calibration.book.reported_counts.values).sum()
    share = float(np.sum(context.reported) / book_total) if book_total > 0 else 0.0
    if share > LARGE_SHARE:
        return (
            f"the account holds {share:.0%} of the portfolio's reported claims in its cells; the "
            "calibration is partly the account's own experience"
        )
    return None


def _reserve_amounts(account: AccountRows, reserve: ReserveAdjustment) -> np.ndarray:
    if not isinstance(reserve, ReserveAdjustment):
        raise InputError("reserve_adjustment must be a ReserveAdjustment")
    amounts = np.zeros(len(account))
    for i in range(len(account)):
        booked = None if account.case_reserve is None else account.case_reserve[i]
        try:
            amounts[i] = reserve.amount(
                year=int(account.origin[i]),
                age=int(account.age[i]),
                incurred=float(account.incurred[i]),
                open_count=float(account.open[i]),
                case_reserve=booked.item() if isinstance(booked, np.generic) else booked,
            )
        except (ValueError, OverflowError) as error:
            raise InputError(str(error)) from None
    return amounts


def compute(
    book: BookTriangles, account: AccountRows, assumptions: Assumptions | None = None
) -> CalculatorResult:
    assumptions = assumptions or Assumptions()
    check_account(book, account)
    adjustment = _reserve_amounts(account, assumptions.reserve_adjustment)
    try:
        cal = calibrate(
            book,
            tail_incurred=assumptions.tail_incurred,
            tail_count=assumptions.tail_count,
            closed_load=assumptions.closed_load,
            late_relativity=assumptions.late_relativity,
            minimum_support=assumptions.minimum_support,
            sparse_method=assumptions.sparse_method,
        )
    except BookInputError as error:
        raise InputError(str(error)) from None
    mode = (
        WITH_EXPOSURE
        if account.exposure is not None and book.exposure is not None
        else WITHOUT_EXPOSURE
    )
    name = SELECTED_ESTIMATOR[mode]
    try:
        context = Context(cal, account, EstimatorSettings(credibility=assumptions.credibility))
        result = ESTIMATORS[name].function(context)
        book_factor = ESTIMATORS["book-factor"].function(context)
    except EstimatorInputError as error:
        raise InputError(str(error)) from None

    base_loss = result.loss
    warnings = list(dict.fromkeys(cal.warnings + result.warnings))
    if assumptions.reserve_adjustment.active:
        # Start with the unfloored projection so the zero floor applies only once.
        with np.errstate(over="ignore", invalid="ignore"):
            raw = result.reported + result.development + adjustment
            loss = np.maximum(raw, 0.0)
            sums = (base_loss.sum(), adjustment.sum(), loss.sum())
            if not np.isfinite(raw).all() or not np.isfinite(sums).all():
                raise InputError("reserve adjustment produces a non-finite amount or loss")
        floored = raw < 0
        if np.any(floored != result.floored):
            # The estimator's warnings describe the base projection.
            warnings = [w for w in warnings if "ultimate below zero floored at zero" not in w]
            for year in account.origin[floored]:
                warnings.append(f"Ultimate loss floored at zero for accident year {year}")
        if not np.any(adjustment):
            warnings.append("No eligible open claim amount for the selected reserve adjustment.")
        result = replace(result, loss=loss, floored=floored)

    rows = pd.DataFrame(
        {
            "accident year": account.origin,
            "age": account.age,
            "reported incurred": account.incurred,
            "reported count": account.reported,
            "open count": account.open,
            "case reserve": np.nan
            if account.case_reserve is None
            else np.asarray(account.case_reserve, dtype=float),
            "exposure": np.full(len(account), np.nan)
            if account.exposure is None
            else account.exposure,
            "base ultimate loss": base_loss,
            "reserve adjustment": adjustment,
            "reserve impact": result.loss - base_loss,
            "ultimate loss": result.loss,
            "ultimate count": result.count,
            "loss factor": result.loss_factor,
            "portfolio loss factor": context.to_ultimate,
            "count factor": result.count_factor,
            "portfolio count factor": context.count_to_ultimate,
            "reported": result.reported,
            "development on open claims": result.open_development,
            "development on positive incurred": result.incurred_development,
            "development on closed claims": result.closed_development,
            "not-yet-reported claims": result.unreported,
            "not-yet-reported count": result.unreported_count,
            "portfolio-factor ultimate loss": book_factor.loss,
            "floored at zero": result.floored,
        }
    )
    total_reported = float(np.sum(account.incurred))
    total_count = float(np.sum(account.reported))
    totals = pd.Series(
        {
            "reported incurred": total_reported,
            "reported count": total_count,
            "base ultimate loss": float(base_loss.sum()),
            "reserve adjustment": float(adjustment.sum()),
            "reserve impact": float(result.loss.sum() - base_loss.sum()),
            "ultimate loss": float(result.loss.sum()),
            "ultimate count": float(result.count.sum()),
            "loss factor": float(result.loss.sum() / total_reported)
            if total_reported > 0
            else np.nan,
            "count factor": float(result.count.sum() / total_count) if total_count > 0 else np.nan,
            "portfolio-factor ultimate loss": float(book_factor.loss.sum()),
        }
    )
    calibration = pd.DataFrame(
        {
            "age": cal.ages,
            "age-to-ultimate factor": cal.development.to_ultimate,
            "share of counts reported F": cal.development.reported_share,
            "portfolio open share": cal.open_share,
            "development per open claim d": cal.open_development,
            "rate on positive incurred": cal.incurred_rate,
            "portfolio open claims": cal.support,
            "pooled open claims": cal.pooled_support,
            "pooled": cal.pooled,
            "unallocated": cal.unallocated,
            "column residual": cal.residual,
        }
    )
    diagonal = pd.DataFrame(
        {
            "accident year": cal.origins,
            "severity S": cal.development.severity,
            "chain-ladder ultimate": cal.development.ultimate_loss,
            "difference on the latest diagonal": cal.diagonal_difference,
        }
    )
    if assumptions.policy_year:
        warnings.append(
            "policy-year account read as accident years of the same label; exposure within a "
            "policy year is spread differently from an accident year's"
        )
    share_warning = _large_share_warning(context)
    if share_warning:
        warnings.append(share_warning)
    return CalculatorResult(
        mode=mode,
        estimator=name,
        adjustment_qualified=ADJUSTMENT_QUALIFIED[mode],
        rows=rows,
        totals=totals,
        calibration=calibration,
        diagonal=diagonal,
        interpolation=_interpolation(context),
        assumptions=_assumption_table(assumptions, mode),
        warnings=tuple(warnings),
    )
