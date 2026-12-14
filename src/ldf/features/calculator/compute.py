from dataclasses import dataclass, field

import numpy as np
import pandas as pd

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
    rows = [
        ("Incurred tail factor", f"{assumptions.tail_incurred:g}"),
        ("Count tail factor", f"{assumptions.tail_count:g}"),
        ("Closed-claim load c (units of severity)", f"{assumptions.closed_load:g}"),
        ("Late-report severity relativity r", f"{assumptions.late_relativity:g}"),
        (
            "Minimum portfolio open claims per age before pooling",
            f"{assumptions.minimum_support:g}",
        ),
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


def compute(
    book: BookTriangles, account: AccountRows, assumptions: Assumptions | None = None
) -> CalculatorResult:
    assumptions = assumptions or Assumptions()
    check_account(book, account)
    try:
        cal = calibrate(
            book,
            tail_incurred=assumptions.tail_incurred,
            tail_count=assumptions.tail_count,
            closed_load=assumptions.closed_load,
            late_relativity=assumptions.late_relativity,
            minimum_support=assumptions.minimum_support,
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

    rows = pd.DataFrame(
        {
            "accident year": account.origin,
            "age": account.age,
            "reported incurred": account.incurred,
            "reported count": account.reported,
            "open count": account.open,
            "exposure": np.full(len(account), np.nan)
            if account.exposure is None
            else account.exposure,
            "ultimate loss": result.loss,
            "ultimate count": result.count,
            "loss factor": result.loss_factor,
            "portfolio loss factor": context.to_ultimate,
            "count factor": result.count_factor,
            "portfolio count factor": context.count_to_ultimate,
            "reported": result.reported,
            "development on open claims": result.open_development,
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
    warnings = list(dict.fromkeys(cal.warnings + result.warnings))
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
