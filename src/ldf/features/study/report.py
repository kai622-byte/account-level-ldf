import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from ldf.features.simulator import SCENARIOS
from ldf.features.study.runner import (
    CANDIDATES,
    MODES,
    RUN_ORDER,
    TRUE_SPLIT,
    WITH_EXPOSURE,
    WITHOUT_EXPOSURE,
    benchmarks,
)
from ldf.features.study.scoring import (
    Statistic,
    mean_signed_error,
    primary_difference,
    slope,
    strata_table,
    with_errors,
)
from ldf.features.study.selection import (
    BASELINE,
    CELL_BANDS,
    SIGNIFICANCE,
    SLOPE_REFERENCE,
    SelectionOutcome,
    select,
)

QUALIFYING = tuple(r for r in RUN_ORDER if SCENARIOS[r].role == "qualifying")
STRESS = tuple(r for r in RUN_ORDER if SCENARIOS[r].role == "stress")
SENSITIVITY = tuple(r for r in RUN_ORDER if SCENARIOS[r].role == "sensitivity")
BASELINE_RUN = "S0"
SUMMARY_ESTIMATORS = (
    "book-factor",
    "known-count",
    "open-ratio",
    "open-dollar",
    "blend-0.75",
    "status",
    "status-severity",
    "status-regression",
    "oracle-status-book",
    "oracle-status-account",
    "oracle-case",
)
BLENDS = (("book-factor", 0.0), ("blend-0.25", 0.25), ("blend-0.5", 0.5), ("blend-0.75", 0.75))
CREDIBILITY_NAMES = (
    "status at K = 1",
    "status at K = 3",
    "status",
    "status at K = 30",
    "status at K = 100",
)
COLUMNS = [
    "run",
    "book",
    "half",
    "band",
    "mode",
    "estimator",
    "estimate",
    "truth",
    "expected",
    "estimate_count",
    "truth_count",
    "expected_count",
    "open_ratio",
    "reported",
]


def bias_rmse(table: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    return table.groupby(by, observed=True)["error"].agg(
        bias="mean", rmse=lambda e: float(np.sqrt(np.mean(np.square(e)))), accounts="size"
    )


def read_accounts(results: Path, run: str, filters=None, columns=COLUMNS) -> pd.DataFrame:
    table = pq.read_table(results / run / "accounts.parquet", columns=columns, filters=filters)
    return with_errors(table.to_pandas(strings_to_categorical=True))


def _band_statistics(table: pd.DataFrame, value: str) -> pd.DataFrame:
    rows = []
    keys = ["mode", "estimator", "band"]
    for key, group in table.groupby(keys, observed=True):
        per_book = group.groupby("book")[value].agg(["sum", "count"])
        squared = group.assign(sq=group[value] ** 2).groupby("book")["sq"].sum()
        n = per_book["count"].sum()
        mean = per_book["sum"].sum() / n
        books = len(per_book)
        bias_se = (
            np.sqrt(books / (books - 1) * ((per_book["sum"] - mean * per_book["count"]) ** 2).sum())
            / n
        )
        mse_book = squared / per_book["count"]
        mse = mse_book.mean()
        rmse = np.sqrt(mse)
        rmse_se = mse_book.std(ddof=1) / np.sqrt(books) / (2 * rmse) if rmse > 0 else 0.0
        rows.append((*key, mean, bias_se, rmse, rmse_se, n))
    return pd.DataFrame(rows, columns=keys + ["bias", "bias_se", "rmse", "rmse_se", "accounts"])


@dataclass
class RunSummary:
    run: str
    manifest: dict
    five_year: pd.DataFrame
    pooled_small: pd.DataFrame
    against_known: pd.DataFrame
    slopes: pd.DataFrame
    counts: pd.DataFrame
    strata: dict
    years: pd.DataFrame
    calibration: pd.DataFrame


def summarize_run(results: Path, run: str) -> RunSummary:
    manifest = json.loads((results / run / "manifest.json").read_text())
    table = read_accounts(results, run, filters=[("half", "=", "reporting")])
    table["count_error"] = (table["estimate_count"] - table["truth_count"]) / table[
        "expected_count"
    ]
    five_year = _band_statistics(table, "error")
    small = table[table["band"].isin(CELL_BANDS)]
    pooled, known, slopes = [], [], []
    for mode in MODES:
        rows = small[small["mode"] == mode]
        names = [str(n) for n in rows["estimator"].unique()]
        for name in names:
            if name == BASELINE:
                stat = Statistic(0.0, 0.0)
            else:
                stat = primary_difference(rows, name, BASELINE)
            pooled.append((mode, name, stat.value, stat.se))
            if name != SLOPE_REFERENCE:
                k = primary_difference(rows, name, SLOPE_REFERENCE)
                known.append((mode, name, k.value, k.se))
            s = slope(rows, name)
            slopes.append((mode, name, s.value, s.se))
    count_rows = [
        ("book count factor", WITHOUT_EXPOSURE, BASELINE),
        ("pooled count", WITHOUT_EXPOSURE, "status"),
        ("exposure count", WITH_EXPOSURE, "bornhuetter-ferguson"),
        ("credibility count (K = 10)", WITH_EXPOSURE, "status"),
    ]
    counts = []
    for label, mode, name in count_rows:
        rows = table[(table["mode"] == mode) & (table["estimator"] == name)]
        stats = _band_statistics(rows.assign(error=rows["count_error"]), "error")
        stats.insert(0, "count", label)
        counts.append(stats)
    strata = {}
    if run == BASELINE_RUN:
        for name in ("book-factor", "known-count", "status"):
            strata[name] = strata_table(small[small["mode"] == WITHOUT_EXPOSURE], name)
    years = pd.read_parquet(results / run / "years.parquet")
    years = years[years["book"] % 2 == 1]
    years = years.groupby(["band", "age", "mode", "estimator"], observed=True)[
        ["accounts", "error_sum", "squared_sum", "count_error_sum", "count_squared_sum"]
    ].sum()
    years["bias"] = years["error_sum"] / years["accounts"]
    years["rmse"] = np.sqrt(years["squared_sum"] / years["accounts"])
    calibration = pd.read_parquet(results / run / "calibration.parquet")
    return RunSummary(
        run=run,
        manifest=manifest,
        five_year=five_year,
        pooled_small=pd.DataFrame(pooled, columns=["mode", "estimator", "score", "se"]),
        against_known=pd.DataFrame(known, columns=["mode", "estimator", "score", "se"]),
        slopes=pd.DataFrame(slopes, columns=["mode", "estimator", "slope", "se"]),
        counts=pd.concat(counts, ignore_index=True),
        strata=strata,
        years=years.reset_index(),
        calibration=calibration,
    )


def selection_outcomes(results: Path, half: str = "selection") -> dict[str, SelectionOutcome]:
    outcomes = {}
    for mode in MODES:
        names = list(CANDIDATES) + list(benchmarks(mode))
        filters = [
            ("half", "=", half),
            ("mode", "=", mode),
            ("band", "<=", max(CELL_BANDS)),
            ("estimator", "in", names),
        ]
        table = pd.concat(
            [read_accounts(results, run, filters=filters) for run in QUALIFYING], ignore_index=True
        )
        table["half"] = "selection"
        outcomes[mode] = select(table, mode, QUALIFYING, BASELINE_RUN, list(benchmarks(mode)))
    return outcomes


def kappa_by_age(parameters: dict) -> pd.DataFrame:
    ages = np.asarray(parameters["ages"])
    s = 1.0
    d = np.asarray(parameters["open_development"], dtype=float)
    c = np.asarray(parameters["closed_development"], dtype=float)
    f = np.asarray(parameters["incurred_factor"], dtype=float)
    so = np.asarray(parameters["open_incurred"], dtype=float)
    sc = np.asarray(parameters["closed_incurred"], dtype=float)
    kappa = (d - c) * s - (f - 1) * (so - sc)
    return pd.DataFrame({"age": ages, "sO": so, "sC": sc, "d": d, "c": c, "f": f, "kappa": kappa})


def p9_limit(parameters: dict) -> np.ndarray:
    d = np.asarray(parameters["open_development"], dtype=float)
    c = np.asarray(parameters["closed_development"], dtype=float)
    r = np.asarray(parameters["unreported_severity"], dtype=float)
    share = np.asarray(parameters["reported_share"], dtype=float)
    open_share = np.asarray(parameters["open_share"], dtype=float)
    return d + c * (1 - open_share) / open_share + (r - 1) * (1 - share) / (share * open_share)


def best_blend(summary: RunSummary, mode: str) -> tuple[float, pd.DataFrame]:
    pooled = summary.pooled_small[summary.pooled_small["mode"] == mode].set_index("estimator")
    weights = list(BLENDS) + [("status", 1.0)]
    table = pd.DataFrame(
        [(w, name, pooled.loc[name, "score"], pooled.loc[name, "se"]) for name, w in weights],
        columns=["weight", "estimator", "score", "se"],
    )
    return float(table.loc[table["score"].idxmin(), "weight"]), table


def stress_rows(summaries: dict[str, RunSummary], winner: dict[str, str]) -> pd.DataFrame:
    rows = []
    for run in STRESS + SENSITIVITY:
        summary = summaries[run]
        for mode in MODES:
            name = winner[mode]
            pooled = summary.pooled_small
            known = summary.against_known
            vs_book = pooled[(pooled["mode"] == mode) & (pooled["estimator"] == name)].iloc[0]
            vs_known = known[(known["mode"] == mode) & (known["estimator"] == name)].iloc[0]
            weight, _ = best_blend(summary, mode)
            rows.append(
                (
                    run,
                    SCENARIOS[run].role,
                    mode,
                    name,
                    vs_book["score"],
                    vs_book["se"],
                    vs_known["score"],
                    vs_known["se"],
                    weight,
                    vs_book["score"] > SIGNIFICANCE * vs_book["se"],
                )
            )
    return pd.DataFrame(
        rows,
        columns=[
            "run",
            "role",
            "mode",
            "estimator",
            "vs_book",
            "vs_book_se",
            "vs_known",
            "vs_known_se",
            "best_blend_weight",
            "limitation",
        ],
    )


def summarize(results: Path) -> dict:
    results = Path(results)
    summaries = {run: summarize_run(results, run) for run in RUN_ORDER}
    outcomes = selection_outcomes(results)
    reporting = selection_outcomes(results, half="reporting")
    winner = {mode: outcomes[mode].applied for mode in MODES}
    return {
        "summaries": summaries,
        "outcomes": outcomes,
        "reporting": reporting,
        "winner": winner,
        "stress": stress_rows(summaries, winner),
    }


def true_split_comparison(results: Path, run: str) -> pd.DataFrame:
    rows = []
    for mode in MODES:
        table = read_accounts(
            results,
            run,
            filters=[
                ("half", "=", "reporting"),
                ("mode", "=", mode),
                ("band", "<=", max(CELL_BANDS)),
                ("estimator", "in", ["status", TRUE_SPLIT]),
            ],
        )
        books = table.loc[table["estimator"] == TRUE_SPLIT, "book"].unique()
        paired = table[table["book"].isin(books)]
        if len(books) < 3:
            rows.append((run, mode, len(books), np.nan, np.nan, np.nan, np.nan))
            continue
        diff = primary_difference(paired, TRUE_SPLIT, "status")
        bias_default = mean_signed_error(paired, "status").value
        bias_true = mean_signed_error(paired, TRUE_SPLIT).value
        rows.append((run, mode, len(books), diff.value, diff.se, bias_default, bias_true))
    return pd.DataFrame(
        rows, columns=["run", "mode", "books", "score", "se", "bias_default", "bias_true"]
    )


def _table(frame: pd.DataFrame) -> str:
    header = "| " + " | ".join(str(c) for c in frame.columns) + " |"
    rule = "|" + "|".join("---" for _ in frame.columns) + "|"
    body = ["| " + " | ".join(str(v) for v in row) + " |" for row in frame.itertuples(index=False)]
    return "\n".join([header, rule, *body])


def _pct(value: float, digits: int = 1) -> str:
    return f"{100 * value:+.{digits}f}%"


def _score(value: float, se: float) -> str:
    return f"{value:+.3f} ({se:.3f})"


def _pooled(summary: RunSummary, mode: str, name: str) -> pd.Series:
    table = summary.pooled_small
    return table[(table["mode"] == mode) & (table["estimator"] == name)].iloc[0]


def _figure_strata(summary: RunSummary, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colors = {"book-factor": "#257de0", "known-count": "#f47230", "status": "#00b894"}
    fig, ax = plt.subplots(figsize=(7.2, 4.2), dpi=150)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color("#c8c8c8")
    ax.axhline(0, color="#999999", linewidth=1)
    ax.grid(axis="y", color="#ececec", linewidth=0.8)
    ax.set_axisbelow(True)
    for name, color in colors.items():
        strata = summary.strata[name]
        x = strata["open_ratio"].to_numpy()
        y = 100 * strata["mean_error"].to_numpy()
        ax.plot(x, y, color=color, linewidth=2, marker="o", markersize=5, label=name)
        ax.annotate(
            name,
            (x[-1], y[-1]),
            xytext=(6, 0),
            textcoords="offset points",
            va="center",
            fontsize=9,
            color="#191919",
        )
    ax.set_xlabel(
        "Account open count over the open count the book's open share implies",
        fontsize=9,
        color="#666666",
    )
    ax.set_ylabel("Mean error, % of expected ultimate", fontsize=9, color="#666666")
    ax.tick_params(colors="#666666", labelsize=8)
    ax.set_title(
        "Baseline scenario: mean error by open-ratio stratum, accounts of 2 to 25 claims a year",
        fontsize=10,
        color="#191919",
        loc="left",
    )
    ax.legend(frameon=False, fontsize=8, loc="lower left")
    ax.set_xlim(0, 2.9)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def _figure_scores(summaries: dict[str, RunSummary], mode: str, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    runs = list(RUN_ORDER)
    scores = [_pooled(summaries[r], mode, "status") for r in runs]
    fig, ax = plt.subplots(figsize=(7.2, 7.0), dpi=150)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color("#c8c8c8")
    y = np.arange(len(runs))[::-1]
    values = np.array([s["score"] for s in scores])
    errors = np.array([3 * s["se"] for s in scores])
    ax.axvline(0, color="#999999", linewidth=1)
    ax.grid(axis="x", color="#ececec", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.errorbar(
        values,
        y,
        xerr=errors,
        fmt="o",
        color="#257de0",
        ecolor="#257de0",
        elinewidth=2,
        markersize=6,
        capsize=0,
    )
    ax.set_yticks(y)
    ax.set_yticklabels([f"{r} ({SCENARIOS[r].role})" for r in runs], fontsize=8, color="#191919")
    ax.set_xlabel(
        "Log of mean squared error relative to book-factor (below 0 is better), "
        "with 3 standard errors",
        fontsize=8,
        color="#666666",
    )
    ax.tick_params(axis="x", colors="#666666", labelsize=8)
    ax.set_title(
        f"status against book-factor, accounts of 2 to 25 claims a year, {mode}",
        fontsize=10,
        color="#191919",
        loc="left",
    )
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


KEY = ("book-factor", "known-count", "open-dollar", "blend-0.75", "status", "oracle-case")
TRUE_SPLIT_RUNS = ("S0", "S7-low", "S7-high", "S8-low", "S8-high")
COUNT_RUNS = ("S0", "S1-low", "S1-high", "S0-exposure-error")
CREDIBILITY_RUNS = ("S0", "S1-low", "S1-high")
CALIBRATION_RUNS = ("S0", "S7-high", "S8-high", "S3b-high", "S5")
AGES = (12, 24, 36, 48, 60)


def _selection_table(outcome: SelectionOutcome) -> str:
    rows = []
    for name, check in outcome.checks.items():
        worst_name, worst = max(
            check.against_benchmarks.items(),
            key=lambda item: item[1].value / max(item[1].se, 1e-12),
        )
        other_run, other = max(
            check.slope_other_runs.items(), key=lambda item: item[1].value / max(item[1].se, 1e-12)
        )
        rows.append(
            (
                f"`{name}`",
                _score(check.primary.value, check.primary.se),
                f"{_pct(check.bias.value, 2)} ({100 * check.bias.se:.2f}%)",
                f"`{worst_name}`: {_score(worst.value, worst.se)}",
                _score(check.slope_baseline.value, check.slope_baseline.se),
                f"{other_run}: {_score(other.value, other.se)}",
                "yes" if check.qualifies else "no: " + "; ".join(check.failures),
            )
        )
    return _table(
        pd.DataFrame(
            rows,
            columns=[
                "Candidate",
                "Primary metric (se)",
                "Mean signed error in S0 (se)",
                "Closest same-input benchmark: difference (se)",
                "Slope magnitude minus known-count's in S0 (se)",
                "Largest slope excess elsewhere (se)",
                "Qualifies",
            ],
        )
    )


def _benchmark_table(outcomes: dict[str, SelectionOutcome]) -> str:
    names = list(outcomes[WITH_EXPOSURE].benchmark_primary)
    rows = []
    for name in names:
        row = [f"`{name}`"]
        for mode in MODES:
            stat = outcomes[mode].benchmark_primary.get(name)
            row.append("not available" if stat is None else _score(stat.value, stat.se))
        rows.append(row)
    return _table(pd.DataFrame(rows, columns=["Benchmark", *[m.capitalize() for m in MODES]]))


def _band_table(summary: RunSummary, mode: str, names) -> str:
    table = summary.five_year
    table = table[(table["mode"] == mode) & table["estimator"].isin(names)]
    rows = []
    for name in names:
        mine = table[table["estimator"] == name].set_index("band")
        row = [f"`{name}`"]
        for band in sorted(mine.index):
            r = mine.loc[band]
            row.append(
                f"{_pct(r['bias'])} ({100 * r['bias_se']:.1f}) / "
                f"{100 * r['rmse']:.1f}% ({100 * r['rmse_se']:.1f})"
            )
        rows.append(row)
    bands = sorted(table["band"].unique())
    return _table(pd.DataFrame(rows, columns=["Estimator", *[f"{b:g}" for b in bands]]))


def _years_table(summary: RunSummary, mode: str, names) -> str:
    years = summary.years
    years = years[(years["mode"] == mode) & years["band"].isin(CELL_BANDS)]
    pooled = years.groupby(["estimator", "age"], observed=True)[
        ["accounts", "error_sum", "squared_sum"]
    ].sum()
    rows = []
    for name in names:
        row = [f"`{name}`"]
        for age in AGES:
            r = pooled.loc[(name, age)]
            bias = r["error_sum"] / r["accounts"]
            rmse = np.sqrt(r["squared_sum"] / r["accounts"])
            row.append(f"{_pct(bias)} / {100 * rmse:.0f}%")
        rows.append(row)
    return _table(pd.DataFrame(rows, columns=["Estimator", *[f"{a} months" for a in AGES]]))


def _scores_table(summaries, mode: str, names, runs=RUN_ORDER) -> str:
    rows = []
    for run in runs:
        row = [run, SCENARIOS[run].role]
        for name in names:
            r = _pooled(summaries[run], mode, name)
            row.append(_score(r["score"], r["se"]))
        rows.append(row)
    return _table(pd.DataFrame(rows, columns=["Run", "Role", *[f"`{n}`" for n in names]]))


def _slope_table(summaries, mode: str, names) -> str:
    rows = []
    for run in RUN_ORDER:
        slopes = summaries[run].slopes
        row = [run]
        for name in names:
            r = slopes[(slopes["mode"] == mode) & (slopes["estimator"] == name)].iloc[0]
            row.append(f"{100 * r['slope']:+.1f}% ({100 * r['se']:.1f}%)")
        rows.append(row)
    return _table(pd.DataFrame(rows, columns=["Run", *[f"`{n}`" for n in names]]))


def _strata_table(summary: RunSummary) -> str:
    names = ("book-factor", "known-count", "status")
    base = summary.strata[names[0]]
    rows = []
    for stratum in base.index:
        row = [str(stratum), int(base.loc[stratum, "accounts"])]
        ratio = base.loc[stratum, "open_ratio"]
        row.append("" if np.isnan(ratio) else f"{ratio:.2f}")
        for name in names:
            row.append(_pct(summary.strata[name].loc[stratum, "mean_error"]))
        rows.append(row)
    return _table(
        pd.DataFrame(
            rows,
            columns=[
                "Open-ratio stratum",
                "Accounts",
                "Mean open ratio",
                *[f"`{n}`" for n in names],
            ],
        )
    )


def _reducible_table(summaries, mode: str) -> str:
    rows = []
    for run in QUALIFYING:
        table = summaries[run].five_year
        table = table[(table["mode"] == mode) & table["band"].isin(CELL_BANDS)].set_index(
            ["estimator", "band"]
        )
        row = [run]
        for band in CELL_BANDS:
            base = table.loc[(BASELINE, band), "rmse"] ** 2
            parts = []
            for name in ("status", "oracle-status-book", "oracle-case"):
                share = 1 - table.loc[(name, band), "rmse"] ** 2 / base
                parts.append(f"{100 * share:.0f}")
            row.append(" / ".join(parts))
        rows.append(row)
    return _table(pd.DataFrame(rows, columns=["Run", *[f"Band {b:g}" for b in CELL_BANDS]]))


def _count_table(summaries) -> str:
    rows = []
    for run in COUNT_RUNS:
        counts = summaries[run].counts
        counts = counts[counts["band"].isin(CELL_BANDS)]
        for label in counts["count"].unique():
            mine = counts[counts["count"] == label].set_index("band")
            row = [run, label]
            for band in CELL_BANDS:
                r = mine.loc[band]
                row.append(f"{_pct(r['bias'])} / {100 * r['rmse']:.1f}%")
            rows.append(row)
    return _table(
        pd.DataFrame(rows, columns=["Run", "Count", *[f"Band {b:g}" for b in CELL_BANDS]])
    )


def _calibration_table(summaries) -> str:
    rows = []
    for run in CALIBRATION_RUNS:
        summary = summaries[run]
        params = summary.manifest["claim_parameters"]
        ages = np.asarray(params["ages"])
        limit = p9_limit(params)
        by_age = summary.calibration.groupby("age")
        for age in AGES:
            k = int(np.searchsorted(ages, age))
            d = by_age.get_group(age)["d"]
            share = by_age.get_group(age)["reported_share"]
            rows.append(
                (
                    run,
                    age,
                    f"{d.mean():.3f} ({d.std():.3f})",
                    f"{params['open_development'][k]:.3f}",
                    f"{limit[k]:.3f}",
                    f"{share.mean():.4f}",
                    f"{params['reported_share'][k]:.4f}",
                )
            )
    return _table(
        pd.DataFrame(
            rows,
            columns=[
                "Run",
                "Age",
                "Calibrated d: mean (sd over books)",
                "Claim-level d",
                "Limit at c = 0, r = 1",
                "Calibrated F",
                "Claim-level F",
            ],
        )
    )


def _kappa_table(summaries, runs=("S0", "S15")) -> str:
    rows = []
    for run in runs:
        kappa = kappa_by_age(summaries[run].manifest["claim_parameters"])
        for age in AGES:
            r = kappa[kappa["age"] == age].iloc[0]
            rows.append(
                (
                    run,
                    age,
                    f"{r['sO']:.3f}",
                    f"{r['sC']:.3f}",
                    f"{r['d']:.3f}",
                    f"{r['f']:.3f}",
                    f"{r['kappa']:+.3f}",
                    "positive" if r["kappa"] > 0 else "negative",
                )
            )
    return _table(
        pd.DataFrame(
            rows,
            columns=["Run", "Age", "sO", "sC", "d", "f", "(d - c)S - (f - 1)(sO - sC)", "Sign"],
        )
    )


def _stress_table(stress: pd.DataFrame, mode: str) -> str:
    rows = []
    for r in stress[stress["mode"] == mode].itertuples(index=False):
        rows.append(
            (
                r.run,
                r.role,
                _score(r.vs_book, r.vs_book_se),
                _score(r.vs_known, r.vs_known_se),
                f"{r.best_blend_weight:g}",
                "yes" if r.limitation else "no",
            )
        )
    return _table(
        pd.DataFrame(
            rows,
            columns=[
                "Run",
                "Role",
                "Against book-factor (se)",
                "Against known-count (se)",
                "Best blend weight",
                "Stated limitation",
            ],
        )
    )


def _true_split_table(results: Path) -> str:
    frame = pd.concat([true_split_comparison(results, r) for r in TRUE_SPLIT_RUNS])
    rows = [
        (
            r.run,
            r.mode,
            r.books,
            _score(r.score, r.se),
            _pct(r.bias_default, 2),
            _pct(r.bias_true, 2),
        )
        for r in frame.itertuples(index=False)
    ]
    return _table(
        pd.DataFrame(
            rows,
            columns=[
                "Run",
                "Mode",
                "Reporting books where the calibration accepted the true values",
                "True r and c against defaults (se)",
                "Bias at defaults",
                "Bias at true values",
            ],
        )
    )


def _tuned_table(summaries) -> str:
    rows = []
    for run in RUN_ORDER:
        m = summaries[run].manifest
        k_s = m["severity_credibility"]
        m_min = m["regression_minimum_years"]
        rows.append(
            (
                run,
                f"{m['tail_incurred']:.4f}",
                f"{m['tail_count']:.5f}",
                f"{k_s[WITHOUT_EXPOSURE]:g} / {k_s[WITH_EXPOSURE]:g}",
                f"{m_min[WITHOUT_EXPOSURE]} / {m_min[WITH_EXPOSURE]}",
            )
        )
    return _table(
        pd.DataFrame(
            rows,
            columns=[
                "Run",
                "Incurred tail",
                "Count tail",
                "Severity credibility K_s (without / with exposure)",
                "Regression minimum years (without / with)",
            ],
        )
    )


def concentration(results: Path, run: str = BASELINE_RUN, top: int = 5) -> pd.DataFrame:
    names = ["status", "blend-0.75", BASELINE]
    table = read_accounts(
        results,
        run,
        filters=[
            ("mode", "=", WITHOUT_EXPOSURE),
            ("band", "<=", max(CELL_BANDS)),
            ("estimator", "in", names),
        ],
        columns=[
            "book",
            "half",
            "account",
            "band",
            "mode",
            "estimator",
            "estimate",
            "truth",
            "expected",
        ],
    )
    table["squared"] = table["error"] ** 2
    rows = []
    for half in ("selection", "reporting"):
        wide = table[table["half"] == half].pivot_table(
            index=["book", "account"], columns="estimator", values="squared", observed=True
        )
        largest = wide.sort_values("status", ascending=False).head(top)
        rest = wide.drop(largest.index)
        rows.append(
            (
                half,
                largest["status"].sum() / wide["status"].sum(),
                wide["status"].sum() / wide["blend-0.75"].sum(),
                rest["status"].sum() / rest["blend-0.75"].sum(),
                wide["status"].sum() / wide[BASELINE].sum(),
                rest["status"].sum() / rest[BASELINE].sum(),
            )
        )
    return pd.DataFrame(
        rows,
        columns=["half", "top_share", "vs_blend", "vs_blend_rest", "vs_book", "vs_book_rest"],
    )


def _strength_paragraph(stress: pd.DataFrame) -> list[str]:
    stress = stress[stress["mode"] == WITH_EXPOSURE].set_index("run")
    lines = []
    for family, label in (
        ("S3a", "whole settlement speed differing by account"),
        ("S3b", "closure lag after development is complete"),
        ("S11", "case reserve adequacy differing by account"),
    ):
        parts = []
        for strength in ("low", "high"):
            r = stress.loc[f"{family}-{strength}"]
            book = (
                "beats"
                if r["vs_book"] < -SIGNIFICANCE * r["vs_book_se"]
                else (
                    "is worse than"
                    if r["vs_book"] > SIGNIFICANCE * r["vs_book_se"]
                    else "ties with"
                )
            )
            known = (
                "beats"
                if r["vs_known"] < -SIGNIFICANCE * r["vs_known_se"]
                else (
                    "is worse than"
                    if r["vs_known"] > SIGNIFICANCE * r["vs_known_se"]
                    else "ties with"
                )
            )
            parts.append(
                f"at the {strength} strength it {book} `book-factor` "
                f"({_score(r['vs_book'], r['vs_book_se'])}) and {known} `known-count` "
                f"({_score(r['vs_known'], r['vs_known_se'])})"
            )
        lines.append(f"- **{family}, {label}:** " + "; ".join(parts) + ".")
    return lines


def _relative(ratio: float) -> str:
    return f"{100 * (1 - ratio):.0f}% less" if ratio < 1 else f"{100 * (ratio - 1):.0f}% more"


def _closest(check) -> tuple[str, Statistic]:
    return max(check.against_benchmarks.items(), key=lambda item: item[1].value)


def _limitations(study: dict) -> list[str]:
    stress = study["stress"]
    stress = stress[stress["mode"] == WITH_EXPOSURE]
    items = []
    for r in stress[stress["limitation"]].itertuples(index=False):
        items.append(
            f"**{r.run}** ({_describe(r.run)}): `{r.estimator}` is worse than `book-factor` by "
            f"{r.vs_book:+.3f} in log mean squared error (se {r.vs_book_se:.3f}) for accounts of "
            "2 to 25 claims a year."
        )
    worse_known = stress[(stress["vs_known"] > SIGNIFICANCE * stress["vs_known_se"])]
    for r in worse_known.itertuples(index=False):
        items.append(
            f"**{r.run}** ({_describe(r.run)}): `{r.estimator}` still beats `book-factor` "
            f"({r.vs_book:+.3f}, se {r.vs_book_se:.3f}) but is worse than `known-count` by "
            f"{r.vs_known:+.3f} (se {r.vs_known_se:.3f}): the open-claim adjustment itself hurts "
            "here."
        )
    return items


DESCRIPTIONS = {
    "S3a-low": "accounts settle their whole claim process faster or slower than the book, moderate",
    "S3a-high": "accounts settle their whole claim process faster or slower than the book, strong",
    "S3b-low": "accounts close claims later than the book after development has finished, moderate",
    "S3b-high": "accounts close claims later than the book after development has finished, strong",
    "S11-low": "case reserve adequacy differs by account, moderate",
    "S11-high": "case reserve adequacy differs by account, strong",
    "S4": "case reserves deficient book-wide",
    "S5": "case reserves redundant book-wide, so development is negative",
    "S6": "case reserve adequacy shifting over calendar time",
    "S12": "closure rate shifting over calendar time",
    "S9": "one account holds 30% of the book and closes claims late",
    "S10": "fast reporting and settlement",
    "S15": "many claims closed without payment",
    "S0-spread-low": "baseline with less spread in development per open claim",
    "S0-spread-high": "baseline with more spread in development per open claim",
    "S0-exposure-error": "baseline with account exposure measured with error",
}


def _describe(run: str) -> str:
    return DESCRIPTIONS.get(run, SCENARIOS[run].role)


def write_findings(results: Path, pilot: Path, out: Path, figures: Path) -> None:
    results, pilot, out, figures = Path(results), Path(pilot), Path(out), Path(figures)
    study = summarize(results)
    pilot_summary = json.loads((Path(pilot) / "pilot.json").read_text())
    summaries = study["summaries"]
    outcomes = study["outcomes"]
    reporting = study["reporting"]
    figures.mkdir(parents=True, exist_ok=True)
    _figure_strata(summaries[BASELINE_RUN], figures / "open-ratio-strata.png")
    _figure_scores(summaries, WITH_EXPOSURE, figures / "status-against-book-factor.png")
    manifest = summaries[BASELINE_RUN].manifest
    books = manifest["books"]
    total_seconds = sum(
        s.manifest["scoring_seconds"] + s.manifest["calibration_seconds"]
        for s in summaries.values()
    )
    lines = ["# Simulation findings", ""]
    lines += [
        "Generated by `uv run ldf-study report` from the study's results folder; every number "
        "below regenerates from it. Methods are in [methodology.md](methodology.md), the "
        "simulator and the fixed protocol in [simulation-parameters.md](simulation-parameters.md). "
        "Results are conditional on the simulator: they say how the estimators behave on claims "
        "generated as described there, not on any real book.",
        "",
        "Throughout, a score is the log of an estimator's mean squared error over `book-factor`'s "
        "on the five latest accident years of an account combined, averaged over the cells "
        "(scenario and size band of 2 to 25 expected claims a year) it covers. A score of -0.36 "
        "means about 30% less mean squared error than the book factor. Standard errors (se) are "
        "over replicate-book means. Errors are in percent of the account's expected ultimate at "
        "book rates.",
        "",
        "## 1. Outcome",
        "",
    ]
    for mode in MODES:
        out_mode = outcomes[mode]
        check = out_mode.checks[out_mode.applied] if out_mode.adjustment_qualified else None
        if check is not None:
            lines.append(
                f"- **{mode.capitalize()}:** the calculator applies `{out_mode.applied}`. "
                f"Qualifiers: {', '.join(f'`{q}`' for q in out_mode.qualifiers)}; tie set "
                f"{', '.join(f'`{q}`' for q in out_mode.tie_set)}, resolved by the stated order. "
                f"Its primary metric on the selection half is "
                f"{_score(check.primary.value, check.primary.se)}, about "
                f"{100 * (1 - np.exp(check.primary.value)):.0f}% less mean squared error than "
                "`book-factor` on the qualifying cells."
            )
        else:
            lines.append(
                f"- **{mode.capitalize()}:** no open-claim adjustment qualified; the calculator "
                f"applies the benchmark `{out_mode.applied}`."
            )
    for mode in MODES:
        sel = outcomes[mode]
        rep = reporting[mode]
        if not sel.adjustment_qualified:
            continue
        name = sel.applied
        rep_check = rep.checks[name]
        closest, diff = _closest(rep_check)
        gap = sel.checks[name].primary.value - rep_check.primary.value
        gap_se = np.hypot(sel.checks[name].primary.se, rep_check.primary.se)
        verdict = (
            "holds on the reporting half"
            if rep.adjustment_qualified and rep.applied == name
            else "does not fully hold on the reporting half"
        )
        lines.append(
            f"- **Does the selection hold ({mode})?** It {verdict}. On the reporting half "
            f"`{name}` scores {_score(rep_check.primary.value, rep_check.primary.se)} against "
            f"`book-factor`, and its margin over the closest benchmark, `{closest}`, is "
            f"{_score(diff.value, diff.se)}"
            + (
                f", less than three standard errors, so the rule applied to the reporting half "
                f"would have qualified no candidate and fallen back to `{rep.applied}`."
                if not rep.adjustment_qualified
                else "."
            )
            + f" The two halves' primary metrics differ by {gap:+.3f} (combined se {gap_se:.3f}): "
            "with heavy-tailed claims the standard errors understate the spread between "
            "independent halves, which is why the study reports the halves separately."
        )
    limitations = _limitations(study)
    concentrated = concentration(results)
    reporting_row = concentrated[concentrated["half"] == "reporting"].iloc[0]
    limitations.append(
        "**One dominant open claim.** When an account's incurred is dominated by one large open "
        "claim and development scales with incurred (the baseline), development per open claim "
        "understates that claim's remaining development; the book factor, which scales with "
        "incurred, does better on such an account. In the baseline's reporting half the five "
        f"accounts with the largest `status` errors carry {100 * reporting_row['top_share']:.0f}% "
        "of its squared error."
    )
    limitations.append(
        "**How much of the adjustment to apply is not settled.** The full adjustment beat the "
        "75% blend on the selection half but not by three standard errors on the reporting half "
        "(section 1)."
    )
    lines += ["", "Stated limitations, carried into the calculator's output and guide:", ""]
    lines += [f"- {item}" for item in limitations]
    s0 = summaries[BASELINE_RUN]
    slope_of = s0.slopes[s0.slopes["mode"] == WITH_EXPOSURE].set_index("estimator")["slope"]
    five = s0.five_year[s0.five_year["mode"] == WITH_EXPOSURE].set_index(["estimator", "band"])
    shares = [
        1 - five.loc[("status", b), "rmse"] ** 2 / five.loc[(BASELINE, b), "rmse"] ** 2
        for b in CELL_BANDS
    ]
    k_spread = []
    for run in CREDIBILITY_RUNS:
        pooled = summaries[run].pooled_small
        values = pooled[
            pooled["estimator"].isin(CREDIBILITY_NAMES) & (pooled["mode"] == WITH_EXPOSURE)
        ]["score"]
        k_spread.append(values.max() - values.min())
    case_gain = []
    for run in QUALIFYING:
        five_run = summaries[run].five_year
        five_run = five_run[five_run["mode"] == WITH_EXPOSURE].set_index(["estimator", "band"])
        for b in CELL_BANDS:
            base = five_run.loc[(BASELINE, b), "rmse"] ** 2
            gain = (
                five_run.loc[("oracle-status-book", b), "rmse"] ** 2
                - five_run.loc[("oracle-case", b), "rmse"] ** 2
            ) / base
            case_gain.append((gain, run, b))
    case_values = np.array([g for g, _, _ in case_gain])
    top_cells = ", ".join(
        f"{run} band {b:g} ({100 * g:.0f})" for g, run, b in sorted(case_gain, reverse=True)[:3]
    )
    split = pd.concat([true_split_comparison(results, r) for r in TRUE_SPLIT_RUNS])
    split_best = float(-split["score"].min())
    zero_reported = int(
        sum(
            s0.strata[name].loc[s0.strata[name].index == "no reported claims", "accounts"].sum()
            for name in ("status",)
        )
    )
    lines += [
        "",
        "## Reading the results",
        "",
        "- **The adjustment removes the open-share bias, as P2 and P3 of the methodology note "
        "predict.** In the baseline the slope of mean error on the open ratio is "
        f"{100 * slope_of[BASELINE]:+.1f}% of expected ultimate per unit for `book-factor`, "
        f"{100 * slope_of['known-count']:+.1f}% for `known-count` and "
        f"{100 * slope_of['status']:+.1f}% for `status` "
        "(section 7). The book factor overstates accounts with few open claims and understates "
        "those with many; `status` is flat across strata.",
        "- **The gain grows with account size within the small bands.** In the baseline `status` "
        "removes "
        + ", ".join(f"{100 * v:.0f}%" for v in shares)
        + " of `book-factor`'s mean squared error in bands 2, 5, 10 and 25 (reporting half). "
        "In the smallest accounts most of the error is the randomness of claims yet to "
        "develop or be reported, which no estimator can remove; the ceilings remove little "
        "more there (section 8).",
        "- **Heavy tails dominate the scores.** "
        + " ".join(
            f"On the {r.half} half of the baseline the five accounts with the largest `status` "
            f"errors carry {100 * r.top_share:.0f}% of its squared error; without them `status` "
            f"has {_relative(r.vs_blend_rest)} mean squared error than `blend-0.75` "
            f"(over all accounts, {_relative(r.vs_blend)}) and {_relative(r.vs_book_rest)} than "
            "`book-factor`."
            for r in concentrated.itertuples(index=False)
        )
        + " This is why the two halves disagree about the blend.",
        "- **Exposure adds little to five-year totals.** Unreported claims are a small part of "
        "five accident years valued at 12 to 60 months. Across credibility constants of 1 to 100 "
        "the `status` score moves by at most "
        f"{max(k_spread):.3f} (section 11), and the with- and without-exposure outcomes coincide. "
        "Exposure matters more for ultimate counts: when account frequencies vary (S1-high), "
        "the exposure-only count is worse than the credibility count, which K = 10 protects "
        "(section 9).",
        "- **Case reserves would add a little.** Across the 44 qualifying cells `oracle-case` "
        "removes on average "
        f"{100 * case_values.mean():.1f} points more of `book-factor`'s mean squared error than "
        f"`oracle-status-book`; the largest gains, in points, are in {top_cells}. The fourth "
        "triangle of case outstanding dollars stays a follow-up, worth most where accounts differ "
        "in severity.",
        "- **The defaults c = 0 and r = 1 cost little in totals.** They bias the calibrated "
        "development per open claim as P9 of the methodology note predicts (section 10), but "
        "running at the true values improves the five-year score by at most "
        f"{split_best:.4f} in the runs tested (section 11).",
        f"- **Accounts with no reported claim.** {zero_reported} baseline accounts in bands 2 to "
        "25 had no reported claim over five years, because the smallest band expects about 9.6 "
        "reported claims; the zero-reported stratum is "
        + ("empty there." if zero_reported == 0 else "too small to read there.")
        + " Such accounts are priced by the unreported count alone; the calculator's tests "
        "cover them.",
        "",
        "Stress strengths:",
        "",
        *_strength_paragraph(study["stress"]),
    ]
    lines += [
        "",
        "## 2. What was run",
        "",
        f"- {len(RUN_ORDER)} scored runs of {books:,} replicate books each, master seed "
        f"{manifest['master_seed']}, at commit `{manifest['commit'][:12]}`, with parameter "
        f"document hash `{manifest['parameter_document_sha256'][:16]}`. Each run's manifest in "
        "the results folder records its scenario parameters, seed, commit and hash.",
        f"- Pilot: {pilot_summary['books']} books of S0. Standard error of the band-2 cell score "
        "difference between `status` and `known-count`: "
        + ", ".join(f"{v:.4f} {m}" for m, v in pilot_summary["standard_error"].items())
        + ". Scaled to 1,000 books: "
        + ", ".join(f"{v:.4f}" for v in pilot_summary["scaled_to_default_books"].values())
        + f", within the target of {pilot_summary['target']}, so the count stayed at "
        f"{pilot_summary['planned_books']:,}. Time per book: "
        f"{pilot_summary['seconds_per_book']:.3f} s of one core.",
        f"- The full suite took {total_seconds / 60:.0f} minutes on {manifest['workers']} worker "
        "processes, calibration runs included.",
        "- Tails and tuned settings per run (tuned on each run's own calibration books):",
        "",
        _tuned_table(summaries),
        "",
        "Where the tuned minimum is 10 accident years, no step regression of a ten-year "
        "triangle has enough years and `status-regression` equals `status` exactly.",
        "",
        "Disclosures. Before the protocol was committed, while the pipeline was debugged, "
        "estimator errors were viewed on the first 30 scored books of S0 and S14 and on 40 T0 "
        "books; the protocol section of the parameter document records this. The case-reserve "
        "ceiling was redefined during that debugging (its first form scored worse than the "
        "estimator it is meant to bound); the methodology note records the definition used. "
        "Nothing in the selection rule, the scenario roles or the thresholds changed after "
        "results were seen.",
        "",
        "## 3. The selection rule",
        "",
        "Selection half (even-numbered books), qualifying runs "
        + ", ".join(QUALIFYING)
        + ", bands 2 to 25.",
        "",
    ]
    for mode in MODES:
        lines += [f"**{mode.capitalize()}.**", "", _selection_table(outcomes[mode]), ""]
    lines += [
        "Benchmarks' primary metrics against `book-factor` (selection half):",
        "",
        _benchmark_table(outcomes),
        "",
        "## 4. The same rule on the reporting half",
        "",
    ]
    for mode in MODES:
        lines += [f"**{mode.capitalize()}.**", "", _selection_table(reporting[mode]), ""]
    lines += [_benchmark_table(reporting), ""]
    lines += [
        "## 5. Error by size band",
        "",
        "Baseline scenario, five-year totals, reporting half, without exposure: mean signed error "
        "/ root mean squared error by band of expected claims a year.",
        "",
        _band_table(summaries[BASELINE_RUN], WITHOUT_EXPOSURE, KEY),
        "",
        "Scores against `book-factor` by run (reporting half, with exposure, bands 2 to 25):",
        "",
        _scores_table(
            summaries,
            WITH_EXPOSURE,
            ("known-count", "blend-0.75", "status", "status-severity", "oracle-status-book"),
        ),
        "",
        "![status against book-factor by run](figures/status-against-book-factor.png)",
        "",
        "## 6. Single accident years by age",
        "",
        "Baseline scenario, reporting half, without exposure, bands 2 to 25 pooled: mean signed "
        "error / root mean squared error of one accident year's ultimate.",
        "",
        _years_table(summaries[BASELINE_RUN], WITHOUT_EXPOSURE, KEY),
        "",
        "## 7. The open-share slope",
        "",
        "Slope of mean signed error on the open-ratio stratum, in percent of expected ultimate "
        "per unit of open ratio (reporting half, with exposure, bands 2 to 25). An unbiased "
        "adjustment has slope zero.",
        "",
        _slope_table(
            summaries, WITH_EXPOSURE, ("book-factor", "known-count", "status", "status-severity")
        ),
        "",
        "Baseline strata (reporting half, without exposure). Accounts with no reported claim "
        "form their own stratum and are not in the slope.",
        "",
        _strata_table(summaries[BASELINE_RUN]),
        "",
        "![mean error by open-ratio stratum](figures/open-ratio-strata.png)",
        "",
        "## 8. What is left to gain: ceilings and reducible share",
        "",
        "Per qualifying cell, the share of `book-factor`'s mean squared error removed by `status`"
        " / `oracle-status-book` / `oracle-case`, in percent (reporting half, with exposure). "
        "`oracle-status-book` uses the true book-wide parameters; `oracle-case` also uses each "
        "open claim's case incurred, so its excess over `oracle-status-book` is what a case "
        "outstanding triangle could add.",
        "",
        _reducible_table(summaries, WITH_EXPOSURE),
        "",
        "## 9. Unreported counts",
        "",
        "Five-year ultimate counts, reporting half: mean signed error / root mean squared error "
        "in percent of the expected count. The book count factor is `n / F`; the exposure count "
        "is the Bornhuetter-Ferguson count; the credibility count uses K = 10; the pooled count "
        "is the no-exposure rule.",
        "",
        _count_table(summaries),
        "",
        "## 10. Calibration against claim-level values",
        "",
        "Calibrated development per open claim and reporting share (mean and spread over all "
        "books), against the claim-level values of each run's calibration book and the limit of "
        "the methodology's P9 at the defaults c = 0, r = 1.",
        "",
        _calibration_table(summaries),
        "",
        "## 11. The fixed assumptions r = 1, c = 0 and K = 10",
        "",
        "`status` calibrated at the true closed-claim load and late-report relativity by age, "
        "against the defaults, on the books where the calibration accepted the true values "
        "(paired, reporting half, bands 2 to 25). The calibration refuses a late-report "
        "relativity whose implied unreported share rises with age under the book's own "
        "reporting pattern, which the measured values often do at later ages.",
        "",
        _true_split_table(results),
        "",
        "Credibility constant (scores against `book-factor`, reporting half, with exposure):",
        "",
        _scores_table(
            summaries,
            WITH_EXPOSURE,
            (
                "status at K = 1",
                "status at K = 3",
                "status",
                "status at K = 30",
                "status at K = 100",
            ),
            CREDIBILITY_RUNS,
        ),
        "",
        "## 12. Stress scenarios and sensitivities",
        "",
        "Winner against `book-factor` and `known-count` (reporting half, with exposure, bands 2 "
        "to 25; negative favours the winner), and the blend weight on `status` with the lowest "
        "error among 0, 0.25, 0.5, 0.75 and 1.",
        "",
        _stress_table(study["stress"], WITH_EXPOSURE),
        "",
        "## 13. Sign of the book factor's bias coefficient",
        "",
        "From each run's claim-level parameters (units of S). Positive means the book factor "
        "overstates accounts with fewer open claims than the book and understates those with "
        "more.",
        "",
        _kappa_table(summaries),
        "",
    ]
    out.write_text("\n".join(lines))
