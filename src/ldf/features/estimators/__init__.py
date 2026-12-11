from ldf.features.development import Calibration
from ldf.features.estimators.benchmarks import (
    benktander,
    blend,
    book_factor,
    bornhuetter_ferguson,
    cape_cod,
    open_dollar,
    open_ratio,
    theisen_hybrid,
)
from ldf.features.estimators.counts import UnreportedCounts, unreported_counts
from ldf.features.estimators.interface import (
    Context,
    Estimate,
    EstimatorInputError,
    EstimatorSettings,
    EstimatorSpec,
)
from ldf.features.estimators.status import (
    RegressionParameters,
    fit_regression,
    known_count,
    status,
    status_regression,
    status_severity,
)
from ldf.shared import AccountRows

BLEND_WEIGHTS = (0.25, 0.5, 0.75)

_SPECS = [
    EstimatorSpec("status", "candidate", status),
    EstimatorSpec("status-severity", "candidate", status_severity),
    EstimatorSpec("status-regression", "candidate", status_regression),
    EstimatorSpec("book-factor", "benchmark", book_factor),
    EstimatorSpec("known-count", "benchmark", known_count),
    EstimatorSpec("open-ratio", "benchmark", open_ratio),
    EstimatorSpec("open-dollar", "benchmark", open_dollar),
    *[EstimatorSpec(f"blend-{w:g}", "benchmark", blend(w)) for w in BLEND_WEIGHTS],
    EstimatorSpec("theisen-hybrid", "benchmark", theisen_hybrid, needs_exposure=True),
    EstimatorSpec("bornhuetter-ferguson", "benchmark", bornhuetter_ferguson, needs_exposure=True),
    EstimatorSpec("benktander", "benchmark", benktander, needs_exposure=True),
    EstimatorSpec("cape-cod", "benchmark", cape_cod, needs_exposure=True),
]

ESTIMATORS: dict[str, EstimatorSpec] = {spec.name: spec for spec in _SPECS}


def estimate_many(
    names,
    calibration: Calibration,
    rows: AccountRows,
    settings: EstimatorSettings | None = None,
    claim_parameters=None,
) -> dict[str, Estimate]:
    context = Context(calibration, rows, settings or EstimatorSettings(), claim_parameters)
    return {name: ESTIMATORS[name].function(context) for name in names}


def estimate(
    name: str,
    calibration: Calibration,
    rows: AccountRows,
    settings: EstimatorSettings | None = None,
    claim_parameters=None,
) -> Estimate:
    return estimate_many([name], calibration, rows, settings, claim_parameters)[name]


__all__ = [
    "BLEND_WEIGHTS",
    "ESTIMATORS",
    "Estimate",
    "EstimatorInputError",
    "EstimatorSettings",
    "EstimatorSpec",
    "RegressionParameters",
    "UnreportedCounts",
    "estimate",
    "estimate_many",
    "fit_regression",
    "unreported_counts",
]
