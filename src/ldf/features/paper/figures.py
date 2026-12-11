from pathlib import Path

import numpy as np
import pandas as pd

from ldf.features.paper.render import Column, markdown_table
from ldf.features.simulator import CELL_BANDS, SCENARIOS
from ldf.features.study import (
    RUN_ORDER,
    WITH_EXPOSURE,
    WITHOUT_EXPOSURE,
    primary_difference,
    read_accounts,
    strata_table,
)
from ldf.shared import estimator_gloss, estimator_label

BASELINE_RUN = "S0"
BASELINE = "book-factor"
SELECTED = "status"
STRATA_ESTIMATORS = ("book-factor", "known-count", "status")
INK = "#191919"
MUTED = "#666666"
RULE = "#c8c8c8"
GRID = "#ececec"
SERIES = {
    "book-factor": {"color": "#257de0", "marker": "s", "linestyle": (0, (5, 2))},
    "known-count": {"color": "#f47230", "marker": "^", "linestyle": (0, (1.5, 1.5))},
    "status": {"color": "#00b894", "marker": "o", "linestyle": "solid"},
}
STYLE = {
    "font.family": "serif",
    "font.serif": ["STIXGeneral", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "font.size": 9,
    "axes.labelsize": 9,
    "axes.titlesize": 9,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "legend.fontsize": 8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": RULE,
    "axes.labelcolor": MUTED,
    "axes.titlecolor": INK,
    "axes.linewidth": 0.8,
    "axes.axisbelow": True,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "grid.color": GRID,
    "grid.linewidth": 0.8,
    "lines.linewidth": 1.6,
    "lines.markersize": 5,
    "pdf.fonttype": 42,
}


def pyplot():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    return plt


def save_figure(fig, path: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, bbox_inches="tight", pad_inches=0.02, metadata={"CreationDate": None})
    pyplot().close(fig)


def _series(ax, x, y, name: str, **kwargs) -> None:
    ax.plot(
        x,
        y,
        label=estimator_label(name),
        markeredgecolor="white",
        markeredgewidth=0.6,
        **SERIES[name],
        **kwargs,
    )


def strata_data(results: Path) -> dict[str, pd.DataFrame]:
    table = read_accounts(
        Path(results),
        BASELINE_RUN,
        filters=[
            ("half", "=", "reporting"),
            ("mode", "=", WITHOUT_EXPOSURE),
            ("band", "<=", max(CELL_BANDS)),
            ("estimator", "in", list(STRATA_ESTIMATORS)),
        ],
    )
    return {name: strata_table(table, name) for name in STRATA_ESTIMATORS}


def strata_figure(strata: dict[str, pd.DataFrame], path: Path) -> None:
    plt = pyplot()
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(5.6, 3.2))
        ax.axhline(0, color=MUTED, linewidth=0.8)
        ax.grid(axis="y")
        for name, table in strata.items():
            x = table["open_ratio"].to_numpy()
            y = 100 * table["mean_error"].to_numpy()
            _series(ax, x, y, name)
            ax.annotate(
                estimator_label(name),
                (x[-1], y[-1]),
                xytext=(7, 0),
                textcoords="offset points",
                va="center",
                fontsize=8,
                color=INK,
            )
        ax.set_xlabel("Account open count over the open count the portfolio's open share implies")
        ax.set_ylabel("Mean error, % of expected ultimate")
        ax.set_xlim(0, 3.05)
        save_figure(fig, path)


def scores_data(results: Path, runs=RUN_ORDER) -> pd.DataFrame:
    rows = []
    for run in runs:
        table = read_accounts(
            Path(results),
            run,
            filters=[
                ("half", "=", "reporting"),
                ("mode", "=", WITH_EXPOSURE),
                ("band", "<=", max(CELL_BANDS)),
                ("estimator", "in", [SELECTED, BASELINE]),
            ],
        )
        score = primary_difference(table, SELECTED, BASELINE)
        rows.append((run, SCENARIOS[run].role, score.value, score.se))
    return pd.DataFrame(rows, columns=["run", "role", "score", "se"])


def scores_figure(scores: pd.DataFrame, path: Path) -> None:
    plt = pyplot()
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(5.6, 0.19 * len(scores) + 0.9))
        y = np.arange(len(scores))[::-1]
        ax.axvline(0, color=MUTED, linewidth=0.8)
        ax.grid(axis="x")
        ax.errorbar(
            scores["score"],
            y,
            xerr=3 * scores["se"],
            fmt="o",
            color=SERIES[SELECTED]["color"],
            markeredgecolor="white",
            markeredgewidth=0.6,
            elinewidth=1.4,
            markersize=5,
        )
        roles = scores["role"].to_numpy()
        for boundary in np.flatnonzero(roles[1:] != roles[:-1]):
            ax.axhline(y[boundary] - 0.5, color=RULE, linewidth=0.8)
        ax.set_yticks(y)
        ax.set_yticklabels(scores["run"], color=INK)
        ax.set_ylim(-0.7, len(scores) - 0.3)
        ax.tick_params(axis="y", length=0)
        for role in dict.fromkeys(roles):
            top = y[np.flatnonzero(roles == role)[0]]
            ax.annotate(
                role,
                (1.0, top),
                xycoords=("axes fraction", "data"),
                xytext=(-2, 0),
                textcoords="offset points",
                ha="right",
                va="center",
                fontsize=8,
                color=MUTED,
            )
        ax.set_xlabel(
            f"Log of mean squared error, {SELECTED} over {estimator_label(BASELINE)} "
            f"(below zero favours {SELECTED})"
        )
        save_figure(fig, path)


def drivers_figure(by_incurred, by_open, estimators, path: Path) -> None:
    panels = (
        (by_incurred, "Incurred per reported claim, account over portfolio"),
        (by_open, "Open count, account over portfolio-implied"),
    )
    plt = pyplot()
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(2, 2, figsize=(6.5, 4.4), sharex="col", sharey="row")
        for column, (table, label) in enumerate(panels):
            bins = table[table["bin"] != "all"]
            x = np.arange(len(bins))
            top, bottom = axes[0, column], axes[1, column]
            _series(top, x, bins["book_ldf"], BASELINE)
            _series(top, x, bins["adjusted_ldf"], SELECTED)
            bottom.axhline(0, color=MUTED, linewidth=0.8)
            for name in estimators:
                _series(bottom, x, 100 * bins[f"error_{name}"], name)
            for ax in (top, bottom):
                ax.grid(axis="y")
            bottom.set_xticks(x)
            bottom.set_xticklabels([b.replace(" to ", "\u2013") for b in bins["bin"]])
            bottom.tick_params(axis="x", labelsize=7)
            bottom.set_xlabel(label)
        axes[0, 0].set_ylabel("Median five-year LDF")
        axes[1, 0].set_ylabel("Aggregate error, % of realized ultimate")
        axes[1, 1].legend(frameon=False, loc="upper right")
        fig.tight_layout()
        save_figure(fig, path)


def write_figures(results: Path, out: Path) -> dict:
    out = Path(out)
    scores = scores_data(results)
    strata = strata_data(results)
    figures = [out / "figures" / "open-ratio-strata.pdf", out / "figures" / "scores-by-run.pdf"]
    strata_figure(strata, figures[0])
    scores_figure(scores, figures[1])
    joined = pd.concat(
        [
            strata[STRATA_ESTIMATORS[0]][["accounts", "open_ratio"]],
            *[strata[name]["mean_error"].rename(name) for name in STRATA_ESTIMATORS],
        ],
        axis=1,
    )
    joined.insert(0, "stratum", [str(label) for label in joined.index])
    text = [
        "# Data behind the study figures",
        "",
        "Generated by `uv run ldf-paper figures` from the study's stored results; the same "
        "numbers appear in sections 5 and 7 of the simulation findings.",
        "",
        "## Mean error by open-ratio stratum",
        "",
        f"Scenario {BASELINE_RUN}, reporting half, without exposure, bands 2 to 25: mean error "
        "in percent of expected ultimate.",
        "",
        markdown_table(
            joined,
            [
                Column("stratum", "Open-ratio stratum"),
                Column("accounts", "Accounts", 0),
                Column("open_ratio", "Mean open ratio", 2),
                *[Column(name, estimator_label(name), 1, 100, True) for name in STRATA_ESTIMATORS],
            ],
        ),
        "",
        "## Scores by run",
        "",
        f"Log of mean squared error of `{SELECTED}` over that of "
        f"{estimator_gloss(BASELINE)}, reporting half, with "
        "exposure, bands 2 to 25, with its standard error.",
        "",
        markdown_table(
            scores,
            [
                Column("run", "Run"),
                Column("role", "Role"),
                Column("score", "Score (se)", 3, signed=True, error="se"),
            ],
        ),
        "",
    ]
    tables = out / "tables"
    tables.mkdir(parents=True, exist_ok=True)
    (tables / "figure-data.md").write_text("\n".join(text))
    return {"figures": [str(f) for f in figures], "tables": str(tables / "figure-data.md")}
