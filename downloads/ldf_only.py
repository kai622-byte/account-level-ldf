"""Develop one account from industry LDFs alone. Standard library only, Python 3.9+.

Use this when you have a loss LDF and a reported-count LDF for each age but no
portfolio triangles. For each accident year:

    ultimate claims = reported claims x count LDF
    ultimate loss   = incurred + ultimate claims x severity x (1 - 1 / loss LDF)

Severity is the average ultimate cost per claim. It blends your outside estimate
with the account's own severity, which gets weight D / (D + credibility), where
D = sum(ultimate claims / loss LDF). Without an outside estimate the account's own
severity is used alone.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from math import isfinite

__all__ = ["Result", "Year", "YearResult", "estimate"]


@dataclass(frozen=True)
class Year:
    year: int
    incurred: float  # reported incurred: paid plus case, no IBNR
    reported: float  # reported claims, open and closed
    loss_ldf: float  # reported incurred to ultimate, at this year's age
    count_ldf: float  # reported claims to ultimate, at this year's age


@dataclass(frozen=True)
class YearResult:
    year: int
    ultimate_claims: float
    severity: float
    ultimate_loss: float
    ldf_ultimate: float  # incurred x loss LDF, for comparison


@dataclass(frozen=True)
class Result:
    years: tuple[YearResult, ...]
    ultimate_loss: float
    ldf_ultimate: float
    severity: float  # used for development, at the latest accident year's level
    own_severity: float | None  # None when no claims are reported
    own_weight: float
    warnings: tuple[str, ...]


def estimate(
    years: Sequence[Year],
    outside_severity: float | None = None,
    *,
    severity_trend: float = 0.0,
    credibility: float = 100.0,
) -> Result:
    """Estimate one account's years together.

    outside_severity: average ultimate cost per claim for the latest accident year.
    severity_trend: annual change in severity, such as 0.05, used to restate it by year.
    credibility: higher values rely more on the outside estimate.
    """
    if not years:
        raise ValueError("Enter at least one accident year")
    if len({y.year for y in years}) != len(years):
        raise ValueError("Each accident year must appear once")
    for y in years:
        if not all(map(isfinite, (y.incurred, y.reported, y.loss_ldf, y.count_ldf))):
            raise ValueError(f"{y.year}: every value must be a number")
        if y.incurred < 0 or y.reported < 0:
            raise ValueError(f"{y.year}: incurred and reported claims cannot be negative")
        if y.loss_ldf <= 0 or y.count_ldf <= 0:
            raise ValueError(f"{y.year}: LDFs must be above zero")
        if y.incurred > 0 and y.reported == 0:
            raise ValueError(f"{y.year}: incurred needs at least one reported claim")
    if outside_severity is not None and not (isfinite(outside_severity) and outside_severity > 0):
        raise ValueError("Outside severity must be above zero")
    if not (isfinite(severity_trend) and severity_trend > -1):
        raise ValueError("Severity trend must be above -100%")
    if not (isfinite(credibility) and credibility > 0):
        raise ValueError("Credibility must be above zero")

    latest = max(y.year for y in years)
    level = {y.year: (1 + severity_trend) ** (y.year - latest) for y in years}
    claims = {y.year: y.reported * y.count_ldf for y in years}
    developed = {y.year: claims[y.year] / y.loss_ldf for y in years}
    d = sum(developed.values())
    own = None
    if d > 0:
        own = sum(y.incurred for y in years) / sum(developed[k] * level[k] for k in level)

    if own is None:
        weight, severity = 0.0, outside_severity or 0.0
    elif outside_severity is None:
        weight, severity = 1.0, own
    else:
        weight = d / (d + credibility)
        severity = weight * own + (1 - weight) * outside_severity

    rows = []
    for y in years:
        n, s = claims[y.year], severity * level[y.year]
        loss = y.incurred + n * s * (1 - 1 / y.loss_ldf)
        rows.append(YearResult(y.year, n, s, max(0.0, loss), y.incurred * y.loss_ldf))

    warnings = []
    if outside_severity is None and len(years) == 1:
        warnings.append(
            "One year with no outside severity gives the LDF answer. Add a severity or more years."
        )
    empty = [str(y.year) for y in years if y.reported == 0]
    if empty:
        warnings.append(
            f"No reported claims in {', '.join(empty)}: the ultimate is zero there. "
            "Use an exposure-based estimate for late-reported claims."
        )
    return Result(
        years=tuple(rows),
        ultimate_loss=sum(r.ultimate_loss for r in rows),
        ldf_ultimate=sum(r.ldf_ultimate for r in rows),
        severity=severity,
        own_severity=own,
        own_weight=weight,
        warnings=tuple(warnings),
    )


if __name__ == "__main__":
    # Sample figures. Replace them with your account and your industry LDFs.
    account = [
        Year(2022, incurred=310_000, reported=14, loss_ldf=1.03, count_ldf=1.005),
        Year(2023, incurred=265_000, reported=12, loss_ldf=1.06, count_ldf=1.01),
        Year(2024, incurred=290_000, reported=13, loss_ldf=1.11, count_ldf=1.02),
        Year(2025, incurred=180_000, reported=11, loss_ldf=1.25, count_ldf=1.05),
        Year(2026, incurred=120_000, reported=10, loss_ldf=1.60, count_ldf=1.18),
    ]
    result = estimate(account, outside_severity=25_000, severity_trend=0.03)
    print(f"{'Year':<6}{'Claims':>9}{'Ultimate':>13}{'LDF alone':>13}")
    for row in result.years:
        print(
            f"{row.year:<6}{row.ultimate_claims:>9.1f}"
            f"{row.ultimate_loss:>13,.0f}{row.ldf_ultimate:>13,.0f}"
        )
    print(f"{'Total':<15}{result.ultimate_loss:>13,.0f}{result.ldf_ultimate:>13,.0f}")
    print(f"Severity used: {result.severity:,.0f} ({result.own_weight:.0%} from the account)")
    for warning in result.warnings:
        print("Note:", warning)
