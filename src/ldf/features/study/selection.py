from dataclasses import dataclass, field

import pandas as pd

from ldf.features.simulator import CELL_BANDS
from ldf.features.study.scoring import (
    Statistic,
    mean_signed_error,
    primary_difference,
    slope_magnitude_difference,
)

CANDIDATES = ("status", "status-severity", "status-regression")
TIE_ORDER = CANDIDATES
BASELINE = "book-factor"
SLOPE_REFERENCE = "known-count"
BIAS_LIMIT = 0.02
SIGNIFICANCE = 3.0
TIE_MARGIN = 0.02


@dataclass
class CandidateCheck:
    name: str
    primary: Statistic
    bias: Statistic
    against_benchmarks: dict[str, Statistic]
    slope_baseline: Statistic
    slope_other_runs: dict[str, Statistic]
    failures: list[str] = field(default_factory=list)

    @property
    def qualifies(self) -> bool:
        return not self.failures


@dataclass
class SelectionOutcome:
    mode: str
    checks: dict[str, CandidateCheck]
    benchmark_primary: dict[str, Statistic]
    qualifiers: list[str]
    tie_set: list[str]
    applied: str
    adjustment_qualified: bool
    beats_book_factor: bool


def selection_rows(table: pd.DataFrame, mode: str, runs) -> pd.DataFrame:
    return table[
        (table["half"] == "selection")
        & (table["mode"] == mode)
        & table["run"].isin(list(runs))
        & table["band"].isin(CELL_BANDS)
    ]


def _check(rows, name, benchmarks, baseline_run, other_runs) -> CandidateCheck:
    baseline_rows = rows[rows["run"] == baseline_run]
    check = CandidateCheck(
        name=name,
        primary=primary_difference(rows, name, BASELINE),
        bias=mean_signed_error(baseline_rows, name),
        against_benchmarks={b: primary_difference(rows, name, b) for b in benchmarks},
        slope_baseline=slope_magnitude_difference(baseline_rows, name, SLOPE_REFERENCE),
        slope_other_runs={
            run: slope_magnitude_difference(rows[rows["run"] == run], name, SLOPE_REFERENCE)
            for run in other_runs
        },
    )
    if abs(check.bias.value) > BIAS_LIMIT:
        check.failures.append(
            f"mean signed error {check.bias.value:+.2%} in {baseline_run} exceeds {BIAS_LIMIT:.0%}"
        )
    for benchmark, diff in check.against_benchmarks.items():
        if not diff.value < -SIGNIFICANCE * diff.se:
            check.failures.append(
                f"does not beat {benchmark} by more than {SIGNIFICANCE:g} standard errors "
                f"({diff.value:+.4f}, se {diff.se:.4f})"
            )
    if not check.slope_baseline.value < -SIGNIFICANCE * check.slope_baseline.se:
        check.failures.append(
            f"open-share slope not smaller in magnitude than {SLOPE_REFERENCE}'s in "
            f"{baseline_run} by more than {SIGNIFICANCE:g} standard errors"
        )
    for run, diff in check.slope_other_runs.items():
        if diff.value > SIGNIFICANCE * diff.se:
            check.failures.append(
                f"open-share slope larger in magnitude than {SLOPE_REFERENCE}'s in {run} by "
                f"more than {SIGNIFICANCE:g} standard errors"
            )
    return check


def select(
    table: pd.DataFrame,
    mode: str,
    qualifying_runs,
    baseline_run: str,
    benchmarks,
    candidates=CANDIDATES,
) -> SelectionOutcome:
    rows = selection_rows(table, mode, qualifying_runs)
    other_runs = [run for run in qualifying_runs if run != baseline_run]
    checks = {name: _check(rows, name, benchmarks, baseline_run, other_runs) for name in candidates}
    benchmark_primary = {
        name: (
            Statistic(0.0, 0.0) if name == BASELINE else primary_difference(rows, name, BASELINE)
        )
        for name in benchmarks
    }
    qualifiers = [name for name, check in checks.items() if check.qualifies]
    if qualifiers:
        best = min(checks[name].primary.value for name in qualifiers)
        tie_set = [name for name in qualifiers if checks[name].primary.value <= best + TIE_MARGIN]
        applied = next(name for name in TIE_ORDER if name in tie_set)
        return SelectionOutcome(
            mode, checks, benchmark_primary, qualifiers, tie_set, applied, True, True
        )
    applied = min(benchmark_primary, key=lambda name: benchmark_primary[name].value)
    best = benchmark_primary[applied]
    beats = applied != BASELINE and best.value < -SIGNIFICANCE * best.se
    if not beats:
        applied = BASELINE
    return SelectionOutcome(mode, checks, benchmark_primary, [], [], applied, False, beats)
