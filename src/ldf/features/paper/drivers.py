import dataclasses
import json
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from ldf.features.development import calibrate
from ldf.features.estimators import EstimatorSettings, estimate_many
from ldf.features.paper.figures import drivers_figure
from ldf.features.paper.render import Column, write_tables
from ldf.features.simulator import SCENARIOS
from ldf.features.study import WITHOUT_EXPOSURE, book_seed, observe, read_accounts
from ldf.shared import estimator_gloss, estimator_label

RUN = "S0"
BOOK_FACTOR = "book-factor"
KNOWN_COUNT = "known-count"
STATUS = "status"
ESTIMATORS = (BOOK_FACTOR, KNOWN_COUNT, STATUS)
PARTS = ("incurred_per_claim", "open_share", "unreported")
FACTS = ("incurred", "reported", "open", "implied_open", "truth", "expected")
POOLED_BANDS = (5.0, 10.0, 25.0)
INCURRED_EDGES = (0.0, 0.5, 0.75, 1.0, 1.5, 2.5, np.inf)
OPEN_RATIO_EDGES = (0.0, 0.5, 0.75, 1.0, 1.25, 1.5, np.inf)
TOLERANCE = 1e-9


class StoredResultsError(ValueError):
    pass


def book_accounts(
    book: int, tail_incurred: float, tail_count: float, master_seed: int, run: str = RUN
) -> pd.DataFrame:
    observation, truth = observe(SCENARIOS[run], book_seed(run, book, master_seed))
    calibration = calibrate(observation.book, tail_incurred=tail_incurred, tail_count=tail_count)
    rows = dataclasses.replace(observation.rows, exposure=None)
    results = estimate_many(ESTIMATORS, calibration, rows, EstimatorSettings())
    i = np.searchsorted(calibration.origins, rows.origin)
    k = np.searchsorted(calibration.ages, rows.age)
    triangles = observation.book
    book_per_claim = triangles.incurred.values[i, k] / triangles.reported_counts.values[i, k]
    book_count_cost = (
        calibration.late_relativity[k]
        * calibration.development.severity[i]
        * results[BOOK_FACTOR].unreported_count
    )
    years = pd.DataFrame(
        {
            "account": rows.account,
            "band": observation.band,
            "incurred": rows.incurred,
            "reported": rows.reported,
            "open": rows.open,
            "implied_open": calibration.open_share[k] * rows.reported,
            "book_incurred": rows.reported * book_per_claim,
            **{name: results[name].loss for name in ESTIMATORS},
            "unreported_part": results[STATUS].unreported - book_count_cost,
            "truth": truth.ultimate_loss,
            "expected": truth.expected_loss,
        }
    )
    accounts = years.groupby(["account", "band"], as_index=False).sum()
    accounts.insert(0, "book", book)
    return accounts


def _books(job) -> pd.DataFrame:
    books, tail_incurred, tail_count, master_seed = job
    return pd.concat(
        [book_accounts(b, tail_incurred, tail_count, master_seed) for b in books],
        ignore_index=True,
    )


def recompute(
    books: int,
    tail_incurred: float,
    tail_count: float,
    master_seed: int,
    workers: int | None = None,
    chunk: int = 10,
) -> pd.DataFrame:
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    jobs = [
        (range(s, min(s + chunk, books)), tail_incurred, tail_count, master_seed)
        for s in range(0, books, chunk)
    ]
    if workers == 1:
        parts = [_books(job) for job in jobs]
    else:
        with ProcessPoolExecutor(workers) as pool:
            parts = list(pool.map(_books, jobs))
    return pd.concat(parts, ignore_index=True)


def difference_from_stored(accounts: pd.DataFrame, stored: pd.DataFrame) -> float:
    keys = ["book", "account"]
    stored = stored.assign(estimator=stored["estimator"].astype(str))
    wide = stored.pivot(index=keys, columns="estimator", values="estimate")
    facts = stored[stored["estimator"] == STATUS].set_index(keys)[list(FACTS)]
    theirs = wide.join(facts).sort_index()
    mine = accounts.set_index(keys)[[*ESTIMATORS, *FACTS]].sort_index()
    if not mine.index.equals(theirs.index):
        raise StoredResultsError(
            f"the stored {RUN} results hold {len(theirs)} accounts and the recomputation "
            f"{len(mine)}; they do not cover the same portfolios"
        )
    theirs = theirs[mine.columns]
    scale = np.maximum(1.0, theirs.abs().to_numpy())
    worst = float(np.max(np.abs(mine.to_numpy() - theirs.to_numpy()) / scale))
    if not worst <= TOLERANCE:
        raise StoredResultsError(
            f"the stored {RUN} results differ from their recomputation by {worst:.3g} "
            "relative; rerun the study before the decomposition"
        )
    return worst


def dollar_parts(accounts: pd.DataFrame) -> pd.DataFrame:
    unreported = accounts["unreported_part"]
    return pd.DataFrame(
        {
            "total": accounts[STATUS] - accounts[BOOK_FACTOR],
            "incurred_per_claim": accounts[KNOWN_COUNT] - accounts[BOOK_FACTOR] - unreported,
            "open_share": accounts[STATUS] - accounts[KNOWN_COUNT],
            "unreported": unreported,
        }
    )


def relative_parts(accounts: pd.DataFrame, denominator: str) -> pd.DataFrame:
    positive = accounts[accounts[denominator] > 0]
    return dollar_parts(positive).div(positive[denominator], axis=0)


def variance_shares(parts: pd.DataFrame) -> pd.Series:
    total = parts["total"]
    return parts[list(PARTS)].apply(lambda part: part.cov(total)) / total.var()


def band_table(accounts: pd.DataFrame, denominator: str = BOOK_FACTOR) -> pd.DataFrame:
    rows = []
    for band, group in accounts.groupby("band"):
        parts = relative_parts(group, denominator)
        row = {"band": band, "accounts": len(parts), "excluded": len(group) - len(parts)}
        row |= {f"median_{name}": value for name, value in parts.abs().median().items()}
        row |= {f"share_{name}": value for name, value in variance_shares(parts).items()}
        rows.append(row)
    return pd.DataFrame(rows)


def aggregate_error(group: pd.DataFrame, estimator: str) -> tuple[float, float]:
    per_book = group.groupby("book")[[estimator, "truth"]].sum()
    truth = per_book["truth"].sum()
    ratio = per_book[estimator].sum() / truth
    books = len(per_book)
    if books < 2:
        return ratio - 1, np.nan
    influence = (per_book[estimator] - ratio * per_book["truth"]) / truth
    return ratio - 1, float(np.sqrt(books / (books - 1) * (influence**2).sum()))


def _bin_labels(edges) -> list[str]:
    labels = [f"{lo:g} to {hi:g}" for lo, hi in zip(edges[:-1], edges[1:], strict=True)]
    labels[0] = f"under {edges[1]:g}"
    labels[-1] = f"{edges[-2]:g} and over"
    return labels


def with_ratios(accounts: pd.DataFrame, bands=POOLED_BANDS) -> pd.DataFrame:
    rows = accounts[accounts["band"].isin(bands) & (accounts["incurred"] > 0)].copy()
    rows["relative_incurred"] = rows["incurred"] / rows["book_incurred"]
    rows["open_ratio"] = rows["open"] / rows["implied_open"]
    return rows


def bin_table(accounts: pd.DataFrame, by: str, edges, bands=POOLED_BANDS) -> pd.DataFrame:
    rows = with_ratios(accounts, bands)
    rows["bin"] = pd.cut(rows[by], edges, right=False, labels=_bin_labels(edges))
    groups = [(str(label), group) for label, group in rows.groupby("bin", observed=True)]
    table = []
    for label, group in [*groups, ("all", rows)]:
        row = {
            "bin": label,
            "accounts": len(group),
            "share": len(group) / len(rows),
            "book_ldf": (group[BOOK_FACTOR] / group["incurred"]).median(),
            "adjusted_ldf": (group[STATUS] / group["incurred"]).median(),
        }
        for name in ESTIMATORS:
            row[f"error_{name}"], row[f"se_{name}"] = aggregate_error(group, name)
        table.append(row)
    return pd.DataFrame(table)


def _band_columns() -> list[Column]:
    median = "Median absolute deviation, %"
    share = "Share of variance, %"
    return [
        Column("band", "Band", 0),
        Column("accounts", "Accounts", 0),
        Column("median_total", "Total", 1, 100, group=median),
        Column("median_incurred_per_claim", "Incurred per claim", 1, 100, group=median),
        Column("median_open_share", "Open share", 1, 100, group=median),
        Column("median_unreported", "Unreported", 1, 100, group=median),
        Column("share_incurred_per_claim", "Incurred per claim", 0, 100, group=share),
        Column("share_open_share", "Open share", 0, 100, group=share),
        Column("share_unreported", "Unreported", 0, 100, group=share),
    ]


def _bin_columns(title: str) -> list[Column]:
    error = "Aggregate error, % (se)"
    ldf = "Median five-year LDF"
    return [
        Column("bin", title),
        Column("share", "Accounts, %", 1, 100),
        Column("book_ldf", "Portfolio", 3, group=ldf),
        Column("adjusted_ldf", "Adjusted", 3, group=ldf),
        Column(
            f"error_{BOOK_FACTOR}",
            estimator_label(BOOK_FACTOR),
            1,
            100,
            True,
            error,
            f"se_{BOOK_FACTOR}",
        ),
        Column(f"error_{KNOWN_COUNT}", KNOWN_COUNT, 1, 100, True, error, f"se_{KNOWN_COUNT}"),
        Column(f"error_{STATUS}", STATUS, 1, 100, True, error, f"se_{STATUS}"),
    ]


def write_drivers(results: Path, out: Path, workers: int | None = None) -> dict:
    results, out = Path(results), Path(out)
    manifest = json.loads((results / RUN / "manifest.json").read_text())
    accounts = recompute(
        manifest["books"],
        manifest["tail_incurred"],
        manifest["tail_count"],
        manifest["master_seed"],
        workers,
    )
    stored = read_accounts(
        results,
        RUN,
        filters=[("mode", "=", WITHOUT_EXPOSURE), ("estimator", "in", list(ESTIMATORS))],
        columns=["book", "account", "estimator", "estimate", *FACTS],
    )
    difference = difference_from_stored(accounts, stored)
    to_book = band_table(accounts, BOOK_FACTOR)
    to_expected = band_table(accounts, "expected")
    by_incurred = bin_table(accounts, "relative_incurred", INCURRED_EDGES)
    by_open = bin_table(accounts, "open_ratio", OPEN_RATIO_EDGES)
    tables = out / "tables"
    sections = {
        "to_book": write_tables(tables, "drivers-by-band", to_book, _band_columns()),
        "to_expected": write_tables(
            tables, "drivers-by-band-expected", to_expected, _band_columns()
        ),
        "by_incurred": write_tables(
            tables, "drivers-by-incurred", by_incurred, _bin_columns("Relative incurred")
        ),
        "by_open": write_tables(
            tables, "drivers-by-open-ratio", by_open, _bin_columns("Open ratio")
        ),
    }
    figure = out / "figures" / "drivers.pdf"
    drivers_figure(by_incurred, by_open, ESTIMATORS, figure)
    left_out = to_book[to_book["excluded"] > 0]
    excluded = (
        f"{int(left_out['excluded'].sum())} accounts with no reported incurred, in band "
        f"{', '.join(f'{b:g}' for b in left_out['band'])}, have a portfolio-factor estimate of "
        "zero and are left out of the ratios to it."
        if len(left_out)
        else "Every account has a positive portfolio-factor estimate."
    )
    bands = ", ".join(f"{b:g}" for b in POOLED_BANDS)
    pooled = f"{int(by_incurred['accounts'].iloc[-1]):,} accounts"
    text = [
        "# Drivers of the deviation between the adjusted and the portfolio LDF",
        "",
        "Generated by `uv run ldf-paper drivers`; every number below regenerates from the "
        "study's stored baseline results and seeds.",
        "",
        f"- Scenario {RUN}, without exposure, all {manifest['books']} replicate portfolios "
        f"({len(accounts)} accounts), five latest accident years combined. Study commit "
        f"`{manifest['commit'][:12]}`, master seed {manifest['master_seed']}.",
        "- Each account's five rows were rebuilt from the study's seeds so that every part is "
        "exact by accident year. The rebuilt five-year estimates, realized ultimates and counts "
        f"agree with `{RUN}/accounts.parquet` to a relative difference of {difference:.1e}; the "
        "command stops if they do not.",
        f"- With BF, KC and ST the five-year estimates of {estimator_gloss(BOOK_FACTOR)}, "
        "`known-count` and "
        "`status`: total = ST - BF; open share = ST - KC; unreported = the sum over years of "
        "r S (M - n (1 - F) / F), the not-yet-reported cost of `status` less the portfolio count "
        "factor's unreported count at the same severity; incurred per claim = KC - BF - "
        "unreported, which is the sum over years of S n (d "
        "o_port + r (1 - F) / F) - (f - 1) I when c = 0.",
        f"- {excluded}",
        "",
        "## By size band, relative to the portfolio-factor estimate",
        "",
        "Each part as a percent of the account's five-year portfolio-factor estimate, that is, of "
        "the portfolio LDF applied to its reported incurred.",
        "",
        sections["to_book"],
        "",
        "A share is the covariance of the part with the total over the variance of the total; "
        "the three shares sum to 100%. A few accounts with almost no reported incurred can "
        "carry most of the variance of a ratio to the portfolio-factor estimate, as in the "
        "smallest band, where the shares are then not "
        "informative; the next table has no such denominators.",
        "",
        "## By size band, relative to the expected ultimate",
        "",
        "The same parts over the account's expected ultimate at portfolio rates, the study's error "
        "denominator, which has no small values. No account is left out.",
        "",
        sections["to_expected"],
        "",
        f"## By incurred per reported claim, bands {bands} pooled ({pooled})",
        "",
        "Relative incurred is the account's reported incurred over what its reported counts "
        "would carry at the portfolio's incurred per reported claim in the same accident year and "
        "age. The aggregate error is the summed estimate over the summed realized ultimate, "
        "less one, with a standard error over replicate portfolios.",
        "",
        sections["by_incurred"],
        "",
        f"## By open ratio, bands {bands} pooled ({pooled})",
        "",
        "The open ratio is the account's open count over the open count the portfolio's open share "
        "implies for its reported counts, both summed over its five years.",
        "",
        sections["by_open"],
        "",
    ]
    (tables / "drivers.md").write_text("\n".join(text))
    return {
        "accounts": len(accounts),
        "difference_from_stored": difference,
        "tables": str(tables / "drivers.md"),
        "figure": str(figure),
    }
