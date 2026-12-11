import numpy as np
import pandas as pd
import pytest

from ldf.features.study.scoring import with_errors
from ldf.features.study.selection import select

BENCHMARKS = ["book-factor", "known-count", "open-ratio"]
QUALIFYING = ["S0", "S1-low"]


def _synthetic(spec, runs=QUALIFYING, books=60, accounts=40, seed=0, overrides=None):
    rng = np.random.default_rng(seed)
    rows = []
    for run in runs:
        for book in range(books):
            for band in (2, 5, 10, 25):
                x = rng.uniform(0.0, 2.0, accounts)
                common = rng.normal(0.0, 1.0, accounts)
                for name, (bias, sd, slope) in spec.items():
                    bias, sd, slope = (overrides or {}).get((run, name), (bias, sd, slope))
                    error = common + bias + slope * (x - 1.0) + rng.normal(0.0, sd, accounts)
                    for account in range(accounts):
                        rows.append(
                            (
                                run,
                                book,
                                "selection" if book % 2 == 0 else "reporting",
                                band,
                                account,
                                "without exposure",
                                name,
                                1.0 + error[account],
                                1.0,
                                1.0,
                                x[account],
                                4.0,
                            )
                        )
    table = pd.DataFrame(
        rows,
        columns=[
            "run",
            "book",
            "half",
            "band",
            "account",
            "mode",
            "estimator",
            "estimate",
            "truth",
            "expected",
            "open_ratio",
            "reported",
        ],
    )
    return with_errors(table)


BASE = {
    "book-factor": (0.0, 0.6, 0.3),
    "known-count": (0.0, 0.6, 0.5),
    "open-ratio": (0.0, 0.9, -0.2),
    "status": (0.0, 0.2, 0.0),
    "status-severity": (0.0, 0.35, 0.0),
    "status-regression": (0.0, 0.5, 0.05),
}


def _select(table):
    return select(table, "without exposure", QUALIFYING, "S0", BENCHMARKS)


def test_rule_picks_the_candidate_with_the_lowest_primary_metric():
    outcome = _select(_synthetic(BASE))
    assert outcome.adjustment_qualified
    assert outcome.applied == "status"
    assert outcome.checks["status"].qualifies
    assert outcome.checks["status"].primary.value < outcome.checks["status-severity"].primary.value


def test_tie_set_is_resolved_by_the_stated_order():
    spec = dict(BASE, **{"status-severity": (0.0, 0.15, 0.0)})
    outcome = _select(_synthetic(spec))
    sev, stat = outcome.checks["status-severity"].primary, outcome.checks["status"].primary
    assert sev.value < stat.value <= sev.value + 0.02
    assert outcome.tie_set[:2] == ["status", "status-severity"]
    assert outcome.applied == "status"


def test_biased_candidates_fail_and_the_best_benchmark_is_applied():
    spec = dict(BASE)
    for name in ("status", "status-severity", "status-regression"):
        spec[name] = (0.08, 0.2, 0.0)
    spec["known-count"] = (0.0, 0.3, 0.5)
    outcome = _select(_synthetic(spec))
    assert not outcome.adjustment_qualified
    assert outcome.applied == "known-count"
    assert outcome.beats_book_factor
    assert any("mean signed error" in f for f in outcome.checks["status"].failures)


def test_nothing_beats_book_factor_is_reported():
    spec = {name: (0.0, 0.6, 0.3) if name == "book-factor" else (0.0, 0.9, 0.3) for name in BASE}
    outcome = _select(_synthetic(spec))
    assert not outcome.adjustment_qualified
    assert outcome.applied == "book-factor"
    assert not outcome.beats_book_factor


@pytest.mark.parametrize("extra, qualifies", [(0.02, True), (0.6, False)])
def test_slope_larger_than_known_count_elsewhere_fails_only_beyond_three_standard_errors(
    extra, qualifies
):
    overrides = {("S1-low", "status"): (0.0, 0.2, 0.5 + extra)}
    outcome = _select(_synthetic(BASE, overrides=overrides))
    diff = outcome.checks["status"].slope_other_runs["S1-low"]
    assert diff.value > 0
    assert outcome.checks["status"].qualifies is qualifies


def test_selection_reads_only_the_selection_half():
    table = _synthetic(BASE)
    scrambled = table.copy()
    reporting = scrambled["half"] == "reporting"
    scrambled.loc[reporting, "error"] = (
        scrambled.loc[reporting, "error"].sample(frac=1.0, random_state=1).to_numpy() * 5.0
    )
    a, b = _select(table), _select(scrambled)
    assert a.applied == b.applied
    assert a.checks["status"].primary == b.checks["status"].primary


def test_without_a_qualifier_the_lowest_benchmark_applies_even_when_not_significant():
    spec = {name: (0.0, 0.9, 0.3) for name in BASE}
    spec["book-factor"] = (0.0, 0.6, 0.3)
    for name in ("status", "status-severity", "status-regression"):
        spec[name] = (0.08, 0.2, 0.0)
    spec["known-count"] = (0.0, 0.58, 0.3)
    outcome = _select(_synthetic(spec))
    best = outcome.benchmark_primary["known-count"]
    assert best.value < 0 and not best.value < -3 * best.se
    assert min(outcome.benchmark_primary, key=lambda n: outcome.benchmark_primary[n].value) == (
        "known-count"
    )
    assert outcome.applied == "known-count"
    assert not outcome.adjustment_qualified
    assert not outcome.beats_book_factor
