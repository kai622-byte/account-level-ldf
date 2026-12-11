from pathlib import Path

import numpy as np
import pandas as pd

from ldf.features.paper import INK, MUTED, STYLE, pyplot, save_figure
from ldf.features.realbook.books import CARRIERS, NAMES, Fitted

BOOK_STYLE = {
    "travelers": {"color": "#257de0", "marker": "s", "linestyle": "solid"},
    "st_paul": {"color": "#f47230", "marker": "^", "linestyle": "solid"},
    "hartford": {"color": "#00b894", "marker": "o", "linestyle": "solid"},
}
REFERENCE_STYLE = {"color": MUTED, "marker": "", "linestyle": (0, (4, 2))}
REFERENCE_NAME = "Simulated baseline S0"
PANELS = (
    ("reported_share", "Share of ultimate counts reported", False),
    ("open_share", "Open share of reported counts", False),
    ("excess", "Case-incurred factor to ultimate, less one", True),
)


def _line(ax, x, y, label, style) -> None:
    ax.plot(x, y, label=label, markeredgecolor="white", markeredgewidth=0.6, **style)


def patterns_figure(fitted: dict[str, Fitted], baseline: pd.DataFrame, path: Path) -> None:
    plt = pyplot()
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(1, 3, figsize=(6.5, 2.7))
        for ax, (measure, title, log) in zip(axes, PANELS, strict=True):
            for carrier in CARRIERS:
                cal = fitted[carrier].calibration
                values = {
                    "reported_share": cal.development.reported_share,
                    "open_share": cal.open_share,
                    "excess": cal.development.to_ultimate - 1,
                }[measure]
                _line(ax, cal.ages, values, NAMES[carrier], BOOK_STYLE[carrier])
            reference = (
                baseline["factor"] - 1 if measure == "excess" else baseline[measure]
            ).to_numpy()
            _line(ax, baseline["age"], reference, REFERENCE_NAME, REFERENCE_STYLE)
            ax.set_title(title, loc="left")
            ax.set_xticks(np.arange(12, 121, 24))
            ax.set_xlabel("Age, months")
            ax.grid(axis="y")
            if log:
                ax.set_yscale("log")
        handles, labels = axes[0].get_legend_handles_labels()
        fig.legend(
            handles,
            labels,
            loc="lower center",
            ncol=4,
            frameon=False,
            bbox_to_anchor=(0.5, -0.02),
            labelcolor=INK,
        )
        fig.tight_layout(rect=(0, 0.07, 1, 1))
        save_figure(fig, path)


def open_share_figure(shares: pd.DataFrame, age: int, path: Path) -> None:
    plt = pyplot()
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(5.2, 2.9))
        years = shares["year"].astype(int).to_numpy()
        for carrier in CARRIERS:
            values = 100 * shares[carrier].to_numpy()
            known = ~np.isnan(values)
            _line(ax, years[known], values[known], NAMES[carrier], BOOK_STYLE[carrier])
        ax.set_xticks(years)
        ax.set_xlabel("Accident year")
        ax.set_ylabel(f"Open share at {age} months, %")
        ax.grid(axis="y")
        ax.legend(frameon=False, loc="upper left", labelcolor=INK)
        save_figure(fig, path)
