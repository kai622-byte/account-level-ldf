"""Run with .venv/bin/python tools/check_portable.py to audit the standalone scorer."""

from dataclasses import replace
from math import isclose, isnan

import numpy as np

from ldf import account_level_ldf as model
from ldf.features.development import calibrate
from ldf.features.estimators import estimate
from ldf.features.simulator import SCENARIOS
from ldf.features.study import MONEY_UNIT, POST_PROTOCOL_RUNS, RUN_ORDER, book_seed, observe
from ldf.features.study.runner import SCORED_YEARS


def profile_from(book, **assumptions):
    def observed(triangle, i):
        row = triangle.values[i]
        return tuple(row[~np.isnan(row)].tolist())

    years = tuple(
        model.PortfolioYear(
            int(year),
            observed(book.incurred, i),
            observed(book.reported_counts, i),
            observed(book.open_counts, i),
            float(book.exposure[i]),
        )
        for i, year in enumerate(book.origins)
    )
    return model.calibrate(tuple(book.ages.tolist()), years, **assumptions)


def check(actual, expected, maxima, case):
    for field, value in expected.items():
        got = getattr(actual, field)
        if isnan(value):
            assert field.endswith("_factor") and got is None, (case, field, got)
            continue
        assert got is not None and isclose(got, value, rel_tol=1e-12, abs_tol=1e-12), (
            case,
            field,
            got,
            value,
        )
        maxima[field] = max(maxima.get(field, 0), abs(got - value))


def audit(rows, cal, profile, name, maxima):
    status = estimate("status", cal, rows)
    benchmark = estimate("book-factor", cal, rows)
    reference = {
        "ultimate_loss": status.loss,
        "ultimate_count": status.count,
        "portfolio_loss": benchmark.loss,
        "loss_factor": status.loss_factor,
        "count_factor": status.count_factor,
        "open_development": status.open_development,
        "incurred_development": status.incurred_development,
        "closed_development": status.closed_development,
        "unreported": status.unreported,
        "unreported_count": status.unreported_count,
    }
    accounts = np.unique(rows.account)
    for account in accounts:
        indices = np.flatnonzero(rows.account == account)
        case = (name, int(account), "with exposure" if rows.exposure is not None else "pooled")
        assert len(indices) == SCORED_YEARS, case
        history = [
            model.AccountYear(
                int(rows.origin[i]),
                int(rows.age[i]),
                float(rows.incurred[i]),
                float(rows.reported[i]),
                float(rows.open[i]),
                None if rows.exposure is None else float(rows.exposure[i]),
            )
            for i in indices
        ]
        result = model.estimate(profile, history)
        for i, row in zip(indices, result.rows, strict=True):
            expected = {key: values[i] for key, values in reference.items()}
            check(row, expected, maxima, (*case, rows.origin[i]))
            assert row.floored == status.floored[i], (case, rows.origin[i])

        loss, count = status.loss[indices].sum(), status.count[indices].sum()
        incurred, reported = rows.incurred[indices].sum(), rows.reported[indices].sum()
        totals = {
            "ultimate_loss": loss,
            "ultimate_count": count,
            "portfolio_loss": benchmark.loss[indices].sum(),
            "loss_factor": loss / incurred if incurred > 0 else np.nan,
            "count_factor": count / reported if reported > 0 else np.nan,
        }
        check(result.totals, totals, maxima, (*case, "totals"))
    return len(accounts)


def main():
    runs = RUN_ORDER + POST_PROTOCOL_RUNS
    cases, shifted_cases = 0, 0
    maxima, shifted_maxima = {}, {}
    for name in runs:
        observation, _ = observe(SCENARIOS[name], book_seed(name, 0))
        cal = calibrate(observation.book, sparse_method="same_age")
        profile = profile_from(observation.book)
        for rows in (observation.rows, replace(observation.rows, exposure=None)):
            cases += audit(rows, cal, profile, name, maxima)
            # Hold the data fixed and vary just the lookup month. This checks
            # implementation agreement, not actual loss outcomes at those ages.
            shifted = replace(rows, age=rows.age + 5)
            shifted_cases += audit(shifted, cal, profile, name, shifted_maxima)

    print(f"{len(runs)} scenarios, with and without exposure")
    report("Original ages", cases, maxima)
    report("Ages shifted five months", shifted_cases, shifted_maxima)


def report(label, cases, maxima):
    dollars = max(v for k, v in maxima.items() if not k.endswith(("_count", "_factor")))
    counts = max(v for k, v in maxima.items() if k.endswith("_count"))
    factors = max(v for k, v in maxima.items() if k.endswith("_factor"))
    print(f"{label} — {cases:,} cases, {cases * SCORED_YEARS:,} years")
    print(
        f"Max absolute differences: ${dollars * MONEY_UNIT:.3g}, {counts:.3g} claims, "
        f"{factors:.3g} factor units"
    )


if __name__ == "__main__":
    main()
