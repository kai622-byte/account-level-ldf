import numpy as np
import pandas as pd

from ldf.features.paper.figures import drivers_figure, scores_figure, strata_figure

ESTIMATORS = ("book-factor", "known-count", "status")


def _bins(labels) -> pd.DataFrame:
    n = len(labels)
    table = pd.DataFrame(
        {"bin": labels, "book_ldf": np.linspace(1.15, 1.17, n), "adjusted_ldf": 1.2 - 0.02 * n}
    )
    for step, name in enumerate(ESTIMATORS):
        table[f"error_{name}"] = np.linspace(-0.05, 0.05, n) * (step - 1)
    return table


def test_each_figure_is_written_as_a_pdf(tmp_path):
    strata = {
        name: pd.DataFrame({"open_ratio": [0.2, 0.9, 1.6], "mean_error": [0.04, 0.0, -0.03]})
        for name in ESTIMATORS
    }
    scores = pd.DataFrame(
        {
            "run": ["S0", "S14", "S5"],
            "role": ["qualifying", "qualifying", "stress"],
            "score": [-0.25, -0.35, 0.06],
            "se": [0.11, 0.03, 0.005],
        }
    )
    strata_figure(strata, tmp_path / "figures" / "strata.pdf")
    scores_figure(scores, tmp_path / "figures" / "scores.pdf")
    drivers_figure(
        _bins(["under 0.5", "0.5 to 1", "1 and over", "all"]),
        _bins(["under 1", "1 and over", "all"]),
        ESTIMATORS,
        tmp_path / "figures" / "drivers.pdf",
    )
    for name in ("strata", "scores", "drivers"):
        assert (tmp_path / "figures" / f"{name}.pdf").read_bytes().startswith(b"%PDF")
