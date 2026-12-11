from dataclasses import dataclass

import numpy as np
import pandas as pd

OPEN_RATIO_EDGES = (0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, np.inf)
ZERO_REPORTED = "no reported claims"


@dataclass(frozen=True)
class Statistic:
    value: float
    se: float

    def z(self) -> float:
        return self.value / self.se if self.se > 0 else np.copysign(np.inf, self.value)


def with_errors(table: pd.DataFrame) -> pd.DataFrame:
    out = table.copy()
    out["error"] = (out["estimate"] - out["truth"]) / out["expected"]
    return out


def _book_means(table: pd.DataFrame, value: str) -> pd.DataFrame:
    return (
        table.groupby(["run", "band", "book", "estimator"], observed=True)[value]
        .mean()
        .unstack("estimator")
    )


def _ratio_influence(table: pd.DataFrame, x: str, y: str) -> tuple[pd.Series, pd.DataFrame]:
    squared = table.assign(squared=table["error"] ** 2)
    means = _book_means(squared[squared["estimator"].isin([x, y])], "squared")
    cell = means.groupby(level=["run", "band"]).mean()
    joined = means.join(cell, rsuffix="_cell")
    influence = (joined[x] - joined[f"{x}_cell"]) / joined[f"{x}_cell"] - (
        joined[y] - joined[f"{y}_cell"]
    ) / joined[f"{y}_cell"]
    return np.log(cell[x] / cell[y]), influence.rename("influence").to_frame()


def cell_scores(table: pd.DataFrame, estimator: str, baseline: str) -> pd.DataFrame:
    score, influence = _ratio_influence(table, estimator, baseline)
    grouped = influence.groupby(level=["run", "band"])["influence"]
    se = np.sqrt(grouped.var(ddof=1) / grouped.count())
    return pd.DataFrame({"score": score, "se": se})


def primary_difference(table: pd.DataFrame, estimator: str, baseline: str) -> Statistic:
    score, influence = _ratio_influence(table, estimator, baseline)
    n_cells = len(score)
    per_book = influence.groupby(level=["run", "book"])["influence"].sum() / n_cells
    by_run = per_book.groupby(level="run")
    variance = (by_run.var(ddof=1) / by_run.count()).sum()
    return Statistic(float(score.mean()), float(np.sqrt(variance)))


def mean_signed_error(table: pd.DataFrame, estimator: str) -> Statistic:
    rows = table[table["estimator"] == estimator]
    totals = rows.groupby(["run", "book"])["error"].agg(["sum", "count"])
    n = totals["count"].sum()
    mean = totals["sum"].sum() / n
    residual = totals["sum"] - mean * totals["count"]
    books = len(totals)
    variance = books / (books - 1) * (residual**2).sum() / n**2
    return Statistic(float(mean), float(np.sqrt(variance)))


def open_ratio_strata(table: pd.DataFrame) -> pd.Series:
    labels = [
        f"{lo:g} to {hi:g}" if np.isfinite(hi) else f"{lo:g} and above"
        for lo, hi in zip(OPEN_RATIO_EDGES[:-1], OPEN_RATIO_EDGES[1:], strict=True)
    ]
    strata = pd.cut(table["open_ratio"], OPEN_RATIO_EDGES, labels=labels, right=False)
    return strata.cat.add_categories([ZERO_REPORTED]).where(table["reported"] > 0, ZERO_REPORTED)


def _slope_terms(table: pd.DataFrame, estimator: str):
    rows = table[(table["estimator"] == estimator) & (table["reported"] > 0)].copy()
    rows["stratum"] = open_ratio_strata(rows)
    rows["position"] = rows.groupby("stratum", observed=True)["open_ratio"].transform("mean")
    centred = rows["position"] - rows["position"].mean()
    rows["num"] = centred * (rows["error"] - rows["error"].mean())
    rows["den"] = centred**2
    per_book = rows.groupby(["run", "book"])[["num", "den"]].sum()
    slope = per_book["num"].sum() / per_book["den"].sum()
    return slope, per_book


def slope(table: pd.DataFrame, estimator: str) -> Statistic:
    value, per_book = _slope_terms(table, estimator)
    books = len(per_book)
    residual = per_book["num"] - value * per_book["den"]
    variance = books / (books - 1) * (residual**2).sum() / per_book["den"].sum() ** 2
    return Statistic(float(value), float(np.sqrt(variance)))


def slope_magnitude_difference(table: pd.DataFrame, estimator: str, reference: str) -> Statistic:
    s_x, books_x = _slope_terms(table, estimator)
    s_y, books_y = _slope_terms(table, reference)
    den = books_x["den"].sum()
    influence = (
        np.sign(s_x) * (books_x["num"] - s_x * books_x["den"])
        - np.sign(s_y) * (books_y["num"] - s_y * books_y["den"])
    ) / den
    books = len(influence)
    variance = books / (books - 1) * (influence**2).sum()
    return Statistic(float(abs(s_x) - abs(s_y)), float(np.sqrt(variance)))


def strata_table(table: pd.DataFrame, estimator: str) -> pd.DataFrame:
    rows = table[table["estimator"] == estimator].copy()
    rows["stratum"] = open_ratio_strata(rows)
    return rows.groupby("stratum", observed=True).agg(
        accounts=("error", "size"),
        open_ratio=("open_ratio", "mean"),
        mean_error=("error", "mean"),
        rmse=("error", lambda e: float(np.sqrt(np.mean(e**2)))),
    )
