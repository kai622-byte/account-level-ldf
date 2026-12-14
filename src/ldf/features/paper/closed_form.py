from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from ldf.features.paper.render import Column, write_tables
from ldf.features.simulator import SCENARIOS, simulate_book
from ldf.features.snapshots import snapshot
from ldf.features.study import WITHOUT_EXPOSURE, read_accounts
from ldf.shared import estimator_gloss

THEORY_RUN = "T0"
BASELINE_RUN = "S0"
AGES = np.array([12, 24, 36, 48, 60])
MOMENT_SEED = 20261213
ACCOUNT_SEED = 20261214
MOMENT_BATCHES = 10
MOMENT_SCALE = 12.0
TEST_ACCOUNTS = 20_000
TEST_CHUNKS = 3
CLAIMS_PER_YEAR = 10.0
BOOK_FACTOR = "book-factor"
ORACLE = "oracle-status-book"
QUANTITIES = ("difference", "status", "book", "cross")
STORED_BANDS = (2.0, 5.0, 10.0, 25.0)
WEIGHT_RUNS = ("S0", "S2-low", "S2-high")
WEIGHT_BANDS = (2.0, 5.0, 10.0, 25.0, 50.0, 100.0, 250.0)
STATUS = "status"
BOOTSTRAPS = 400
BOOTSTRAP_SEED = 20261215


@dataclass(frozen=True)
class Moments:
    ages: np.ndarray
    severity: float
    reported_share: np.ndarray
    open_share: np.ndarray
    factor: np.ndarray
    open_incurred: np.ndarray
    closed_incurred: np.ndarray
    open_development: np.ndarray
    closed_development: np.ndarray
    unreported_severity: np.ndarray
    open_incurred_variance: np.ndarray
    closed_incurred_variance: np.ndarray
    open_development_variance: np.ndarray
    closed_development_variance: np.ndarray
    unreported_second_moment: np.ndarray
    open_covariance: np.ndarray
    closed_covariance: np.ndarray

    @property
    def kappa(self) -> np.ndarray:
        return (self.open_development - self.closed_development) * self.severity - (
            self.factor - 1
        ) * (self.open_incurred - self.closed_incurred)

    @property
    def unreported_load(self) -> np.ndarray:
        share = self.reported_share
        return self.unreported_severity * self.severity * (1 - share) / share

    @property
    def incurred_term(self) -> np.ndarray:
        o = self.open_share
        return (self.factor - 1) ** 2 * (
            o * self.open_incurred_variance + (1 - o) * self.closed_incurred_variance
        )

    @property
    def open_share_term(self) -> np.ndarray:
        o = self.open_share
        return self.kappa**2 * o * (1 - o)

    @property
    def count_term(self) -> np.ndarray:
        return self.unreported_load**2

    @property
    def difference(self) -> np.ndarray:
        return self.incurred_term + self.open_share_term + self.count_term

    @property
    def status(self) -> np.ndarray:
        o, share = self.open_share, self.reported_share
        return (
            o * self.open_development_variance
            + (1 - o) * self.closed_development_variance
            + (1 - share) / share * self.unreported_second_moment
        )

    @property
    def cross(self) -> np.ndarray:
        o = self.open_share
        return (self.factor - 1) * (o * self.open_covariance + (1 - o) * self.closed_covariance)

    @property
    def book(self) -> np.ndarray:
        return self.status + self.difference - 2 * self.cross

    @property
    def weight(self) -> np.ndarray:
        return 1 - self.cross / self.difference


def _class_sums(values: np.ndarray, member: np.ndarray, age_index: np.ndarray, n_ages: int):
    return np.bincount(age_index, weights=values * member, minlength=n_ages)


def class_moments(snapshots: pd.DataFrame, claims: pd.DataFrame) -> Moments:
    order = np.argsort(claims["claim"].to_numpy())
    ultimate_by_claim = claims["ultimate"].to_numpy()[order]
    position = np.searchsorted(claims["claim"].to_numpy()[order], snapshots["claim"].to_numpy())
    ultimate = ultimate_by_claim[position]
    ages = np.unique(snapshots["age"].to_numpy())
    age_index = np.searchsorted(ages, snapshots["age"].to_numpy())
    incurred = snapshots["incurred"].to_numpy()
    is_open = (snapshots["status"] == "open").to_numpy().astype(float)
    is_closed = (snapshots["status"] == "closed").to_numpy().astype(float)
    is_unreported = 1.0 - is_open - is_closed
    development = ultimate - incurred
    n = len(ages)

    def moments(member):
        count = np.bincount(age_index, weights=member, minlength=n)
        mean_i = _class_sums(incurred, member, age_index, n) / count
        mean_d = _class_sums(development, member, age_index, n) / count
        var_i = _class_sums(incurred**2, member, age_index, n) / count - mean_i**2
        var_d = _class_sums(development**2, member, age_index, n) / count - mean_d**2
        cov = _class_sums(incurred * development, member, age_index, n) / count - mean_i * mean_d
        return count, mean_i, mean_d, var_i, var_d, cov

    n_open, s_open, d_open, v_open, vd_open, cov_open = moments(is_open)
    n_closed, s_closed, d_closed, v_closed, vd_closed, cov_closed = moments(is_closed)
    n_unreported = np.bincount(age_index, weights=is_unreported, minlength=n)
    total = len(claims)
    severity = float(claims["ultimate"].mean())
    with np.errstate(invalid="ignore", divide="ignore"):
        unreported_mean = _class_sums(ultimate, is_unreported, age_index, n) / n_unreported
        unreported_second = _class_sums(ultimate**2, is_unreported, age_index, n) / n_unreported
    reported_incurred = n_open * s_open + n_closed * s_closed
    return Moments(
        ages=ages,
        severity=severity,
        reported_share=(n_open + n_closed) / total,
        open_share=n_open / (n_open + n_closed),
        factor=total * severity / reported_incurred,
        open_incurred=s_open,
        closed_incurred=s_closed,
        open_development=d_open / severity,
        closed_development=d_closed / severity,
        unreported_severity=np.nan_to_num(unreported_mean) / severity,
        open_incurred_variance=v_open,
        closed_incurred_variance=v_closed,
        open_development_variance=vd_open,
        closed_development_variance=vd_closed,
        unreported_second_moment=np.nan_to_num(unreported_second),
        open_covariance=cov_open,
        closed_covariance=cov_closed,
    )


def batch_moments(run: str, batches: int = MOMENT_BATCHES, scale: float = MOMENT_SCALE):
    seeds = np.random.SeedSequence([MOMENT_SEED, *run.encode()]).spawn(batches)
    return [_batch(run, seed, scale) for seed in seeds]


def _batch(run: str, seed, scale: float) -> Moments:
    book = simulate_book(SCENARIOS[run], seed, exposure_scale=scale)
    return class_moments(snapshot(book.events, AGES), book.claims)


def pooled(batches: list[Moments]) -> Moments:
    fields = [f for f in Moments.__dataclass_fields__ if f != "ages"]
    values = {f: np.mean([getattr(b, f) for b in batches], axis=0) for f in fields}
    values["severity"] = float(values["severity"])
    return Moments(ages=batches[0].ages, **values)


def predicted(batches: list[Moments], expected_reported: np.ndarray) -> pd.DataFrame:
    centre = pooled(batches)
    rows = {"age": centre.ages}
    names = QUANTITIES + ("incurred_term", "open_share_term", "count_term", "weight")
    for name in names:
        scale = 1.0 if name == "weight" else expected_reported / centre.severity**2
        each = np.array([getattr(b, name) for b in batches])
        rows[name] = getattr(centre, name) * scale
        rows[f"{name}_se"] = each.std(axis=0, ddof=1) / np.sqrt(len(batches)) * scale
    return pd.DataFrame(rows)


def account_years(
    run: str, moments: Moments, accounts: int = TEST_ACCOUNTS, chunks: int = TEST_CHUNKS
) -> pd.DataFrame:
    seeds = np.random.SeedSequence([ACCOUNT_SEED, *run.encode()]).spawn(chunks)
    return pd.concat([_chunk(run, moments, accounts, seed) for seed in seeds], ignore_index=True)


def _chunk(run: str, moments: Moments, accounts: int, seed) -> pd.DataFrame:
    scenario = SCENARIOS[run]
    sim = simulate_book(scenario, seed, expected_claims=np.full(accounts, CLAIMS_PER_YEAR))
    snaps = snapshot(sim.events, AGES)
    cell = snaps["account"].to_numpy() * scenario.n_years + snaps["origin"].to_numpy()
    n_cells = accounts * scenario.n_years
    is_open = (snaps["status"] == "open").to_numpy()
    is_closed = (snaps["status"] == "closed").to_numpy()
    claim_cell = (
        sim.claims["account"].to_numpy() * scenario.n_years + sim.claims["origin"].to_numpy()
    )
    ultimate = np.bincount(claim_cell, weights=sim.claims["ultimate"].to_numpy(), minlength=n_cells)
    frames = []
    for k, age in enumerate(moments.ages):
        rows = snaps["age"].to_numpy() == age
        incurred = np.bincount(
            cell[rows], weights=snaps["incurred"].to_numpy()[rows], minlength=n_cells
        )
        opened = np.bincount(cell[rows], weights=is_open[rows], minlength=n_cells)
        closed = np.bincount(cell[rows], weights=is_closed[rows], minlength=n_cells)
        s = moments.severity
        status = incurred + s * (
            moments.open_development[k] * opened
            + moments.closed_development[k] * closed
            + moments.unreported_severity[k] * CLAIMS_PER_YEAR * (1 - moments.reported_share[k])
        )
        book = moments.factor[k] * incurred
        frames.append(
            pd.DataFrame(
                {
                    "age": age,
                    "difference": (book - status) ** 2 / s**2,
                    "status": (status - ultimate) ** 2 / s**2,
                    "book": (book - ultimate) ** 2 / s**2,
                    "cross": (book - status) * (ultimate - status) / s**2,
                }
            )
        )
    return pd.concat(frames, ignore_index=True)


def simulated(cells: pd.DataFrame) -> pd.DataFrame:
    grouped = cells.groupby("age")
    table = grouped[list(QUANTITIES)].mean().reset_index()
    errors = grouped[list(QUANTITIES)].sem()
    for name in QUANTITIES:
        table[f"{name}_se"] = errors[name].to_numpy()
    table["account_years"] = grouped.size().to_numpy()
    return table


def comparison(run: str) -> tuple[pd.DataFrame, Moments]:
    batches = batch_moments(run)
    centre = pooled(batches)
    expected_reported = CLAIMS_PER_YEAR * centre.reported_share
    theory = predicted(batches, expected_reported)
    sample = simulated(account_years(run, centre))
    table = theory.merge(sample, on="age", suffixes=("_predicted", "_simulated"))
    for name in QUANTITIES:
        gap = table[f"{name}_simulated"] - table[f"{name}_predicted"]
        error = np.hypot(table[f"{name}_se_simulated"], table[f"{name}_se_predicted"])
        table[f"{name}_z"] = gap / error
    table["gain_predicted"] = 1 - table["status_predicted"] / table["book_predicted"]
    table["gain_simulated"] = 1 - table["status_simulated"] / table["book_simulated"]
    table["gain_if_uncorrelated"] = 1 - table["status_predicted"] / (
        table["status_predicted"] + table["difference_predicted"]
    )
    table.insert(0, "run", run)
    return table, centre


def stored_comparison(results: Path, moments: Moments, run: str = BASELINE_RUN) -> pd.DataFrame:
    table = read_accounts(
        Path(results),
        run,
        filters=[("mode", "=", WITHOUT_EXPOSURE), ("estimator", "in", [BOOK_FACTOR, ORACLE])],
        columns=["run", "book", "account", "band", "estimator", "estimate", "truth", "expected"],
    )
    wide = table.pivot_table(
        index=["book", "account", "band"],
        columns="estimator",
        values=["estimate", "truth", "expected"],
        observed=True,
    )
    expected = wide[("expected", BOOK_FACTOR)]
    truth = wide[("truth", BOOK_FACTOR)]
    book = wide[("estimate", BOOK_FACTOR)]
    oracle = wide[("estimate", ORACLE)]
    cells = pd.DataFrame(
        {
            "sq_difference": ((book - oracle) / expected) ** 2,
            "sq_status": ((oracle - truth) / expected) ** 2,
            "sq_book": ((book - truth) / expected) ** 2,
        }
    ).reset_index()
    names = ("difference", "status", "book")
    per_book = cells.groupby(["band", "book"], observed=True)[[f"sq_{n}" for n in names]].mean()
    stored = per_book.groupby("band", observed=True).agg(["mean", "sem"])
    rows = []
    years = len(moments.ages)
    for band in STORED_BANDS:
        scale = band * moments.reported_share / moments.severity**2 / (years * band) ** 2
        row = {"band": band}
        for name in names:
            row[f"{name}_predicted"] = float(np.sum(getattr(moments, name) * scale))
            row[f"{name}_stored"] = float(stored.loc[band, (f"sq_{name}", "mean")])
            row[f"{name}_se"] = float(stored.loc[band, (f"sq_{name}", "sem")])
        row["gain_predicted"] = 1 - row["status_predicted"] / row["book_predicted"]
        row["gain_stored"] = 1 - row["status_stored"] / row["book_stored"]
        rows.append(row)
    return pd.DataFrame(rows)


def predicted_weight(moments: Moments, band: float, severity_variance: float) -> float:
    n = band * moments.reported_share
    o = moments.open_share
    excess = moments.factor - 1
    second = o * (moments.open_incurred_variance + moments.open_incurred**2) + (1 - o) * (
        moments.closed_incurred_variance + moments.closed_incurred**2
    )
    mean = o * moments.open_incurred + (1 - o) * moments.closed_incurred
    known = (
        excess
        * moments.severity
        * (
            moments.open_development * o * moments.open_incurred
            + moments.closed_development * (1 - o) * moments.closed_incurred
        )
    )
    numerator = np.sum(
        n
        * (
            moments.difference
            - moments.cross
            + severity_variance * (excess**2 * second - known - moments.cross)
        )
    )
    denominator = np.sum(n * moments.difference) + severity_variance * (
        np.sum(n * excess**2 * second) + np.sum(n * excess * mean) ** 2
    )
    return float(numerator / denominator)


def stored_weight(results: Path, run: str) -> pd.DataFrame:
    table = read_accounts(
        Path(results),
        run,
        filters=[("mode", "=", WITHOUT_EXPOSURE), ("estimator", "in", [BOOK_FACTOR, STATUS])],
        columns=["run", "book", "account", "band", "estimator", "estimate", "truth", "expected"],
    )
    wide = table.pivot_table(
        index=["book", "account", "band"], columns="estimator", values="error", observed=True
    ).reset_index()
    gap = wide[STATUS] - wide[BOOK_FACTOR]
    wide = wide.assign(numerator=-wide[BOOK_FACTOR] * gap, denominator=gap**2)
    sums = wide.groupby(["band", "book"], observed=True)[["numerator", "denominator"]].sum()
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    rows = []
    for band in WEIGHT_BANDS:
        part = sums.loc[band].to_numpy()
        draws = rng.integers(0, len(part), size=(BOOTSTRAPS, len(part)))
        resampled = part[draws].sum(axis=1)
        rows.append(
            {
                "run": run,
                "band": band,
                "stored": part[:, 0].sum() / part[:, 1].sum(),
                "stored_se": float(np.std(resampled[:, 0] / resampled[:, 1], ddof=1)),
            }
        )
    return pd.DataFrame(rows)


def weight_comparison(results: Path, moments: Moments) -> pd.DataFrame:
    frames = []
    for run in WEIGHT_RUNS:
        variance = SCENARIOS[run].severity_cv ** 2
        frame = stored_weight(results, run)
        frame["predicted"] = [predicted_weight(moments, band, variance) for band in frame["band"]]
        frame.insert(1, "severity_cv", SCENARIOS[run].severity_cv)
        frames.append(frame)
    return pd.concat(frames, ignore_index=True)


WEIGHT_COLUMNS = [
    Column("run", "Run"),
    Column("severity_cv", "Severity CV", 2),
    Column("band", "Band", 0),
    Column("predicted", "Closed form", 2),
    Column("stored", "Stored", 2, error="stored_se"),
]


def parameter_table(moments: Moments) -> pd.DataFrame:
    s = moments.severity
    return pd.DataFrame(
        {
            "age": moments.ages.astype(str),
            "reported_share": moments.reported_share,
            "open_share": moments.open_share,
            "factor": moments.factor,
            "kappa": moments.kappa / s,
            "sd_open": np.sqrt(moments.open_incurred_variance) / s,
            "sd_closed": np.sqrt(moments.closed_incurred_variance) / s,
            "sd_development": np.sqrt(moments.open_development_variance) / s,
            "correlation": moments.open_covariance
            / np.sqrt(moments.open_incurred_variance * moments.open_development_variance),
        }
    )


SD = "Standard deviation per claim, units of S"
PARAMETER_COLUMNS = [
    Column("run", "Run"),
    Column("age", "Age"),
    Column("reported_share", "F", 3),
    Column("open_share", "Open share", 3),
    Column("factor", "f", 3),
    Column("kappa", "kappa / S", 3),
    Column("sd_open", "Open incurred", 2, group=SD),
    Column("sd_closed", "Closed incurred", 2, group=SD),
    Column("sd_development", "Open development", 2, group=SD),
    Column("correlation", "Correlation, open", 3, signed=True),
]
CHECK_COLUMNS = [
    Column("run", "Run"),
    Column("age", "Age"),
    *[
        Column(
            f"{name}_{source}",
            label,
            2,
            group=group,
            error=f"{name}_se_{source}",
        )
        for name, group in (
            ("difference", "Squared difference"),
            ("status", "Status MSE"),
            ("book", "Portfolio-factor MSE"),
        )
        for source, label in (("predicted", "Closed form"), ("simulated", "Simulated"))
    ],
]
SHARES = "Share of squared difference, %"
GAINS = "Gain over the portfolio factor, %"
TERM_COLUMNS = [
    Column("run", "Run"),
    Column("age", "Age"),
    Column("incurred_share", "Incurred", 1, 100, group=SHARES),
    Column("open_share_share", "Open share", 1, 100, group=SHARES),
    Column("count_share", "Count", 1, 100, group=SHARES),
    Column("cross_predicted", "Covariance", 3, signed=True, error="cross_se_predicted"),
    Column("gain_if_uncorrelated", "No cov.", 1, 100, group=GAINS),
    Column("gain_predicted", "Formula", 1, 100, group=GAINS),
    Column("gain_simulated", "Simulated", 1, 100, group=GAINS),
    Column("weight", "Weight", 2, error="weight_se"),
]
STORED_COLUMNS = [
    Column("band", "Band", 0),
    *[
        Column(f"{name}_{source}", label, 0, 1e4, group=group, error=error)
        for name, group in (
            ("difference", "Squared difference"),
            ("status", "Status MSE"),
            ("book", "Portfolio-factor MSE"),
        )
        for source, label, error in (
            ("predicted", "Closed form", ""),
            ("stored", "Stored", f"{name}_se"),
        )
    ],
    Column("gain_predicted", "Closed form", 0, 100, group="Gain, %"),
    Column("gain_stored", "Stored", 0, 100, group="Gain, %"),
]


def five_year(moments: Moments, batches: list[Moments]) -> dict[str, float]:
    def ratio(m: Moments) -> tuple[float, float]:
        weights = m.reported_share
        difference = float(np.sum(weights * m.difference))
        cross = float(np.sum(weights * m.cross))
        status = float(np.sum(weights * m.status))
        return 1 - cross / difference, difference / status

    weight, relative = ratio(moments)
    each = np.array([ratio(b) for b in batches])
    spread = each.std(axis=0, ddof=1) / np.sqrt(len(batches))
    return {
        "weight": weight,
        "weight_se": float(spread[0]),
        "difference_over_status": relative,
        "difference_over_status_se": float(spread[1]),
    }


def write_closed_form(results: Path, out: Path) -> dict:
    out = Path(out)
    tables = out / "tables"
    checks, parameters, summaries = [], [], {}
    stored = weights = None
    for run in (THEORY_RUN, BASELINE_RUN):
        batches = batch_moments(run)
        centre = pooled(batches)
        table, _ = comparison(run)
        table["age"] = table["age"].astype(str)
        total = table["difference_predicted"]
        scale = CLAIMS_PER_YEAR * centre.reported_share / centre.severity**2
        table["incurred_share"] = centre.incurred_term * scale / total
        table["open_share_share"] = centre.open_share_term * scale / total
        table["count_share"] = centre.count_term * scale / total
        checks.append(table)
        frame = parameter_table(centre)
        frame.insert(0, "run", run)
        parameters.append(frame)
        summaries[run] = five_year(centre, batches)
        if run == BASELINE_RUN:
            stored = stored_comparison(results, centre)
            weights = weight_comparison(results, centre)
    check = pd.concat(checks, ignore_index=True)
    parameter = pd.concat(parameters, ignore_index=True)
    largest = {
        run: float(
            check.loc[check["run"] == run, [f"{q}_z" for q in ("difference", "status", "book")]]
            .abs()
            .to_numpy()
            .max()
        )
        for run in (THEORY_RUN, BASELINE_RUN)
    }
    sections = {
        "parameters": write_tables(tables, "closed-form-parameters", parameter, PARAMETER_COLUMNS),
        "check": write_tables(tables, "closed-form-check", check, CHECK_COLUMNS),
        "terms": write_tables(tables, "closed-form-terms", check, TERM_COLUMNS),
        "stored": write_tables(tables, "closed-form-stored", stored, STORED_COLUMNS),
        "weights": write_tables(tables, "closed-form-weights", weights, WEIGHT_COLUMNS),
    }
    account_years = int(check["account_years"].iloc[0])
    claims = MOMENT_BATCHES * MOMENT_SCALE * 16750
    text = [
        "# The gain in closed form, checked numerically",
        "",
        "Generated by `uv run ldf-paper closed-form`. The formulas are step 7 of "
        "`docs/research/adjustment-proof.md`. These checks were written after the study's "
        "protocol and take no part in the selection.",
        "",
        f"- Class moments are measured on {MOMENT_BATCHES} simulated portfolios of each scenario "
        f"(about {claims:,.0f} claims in all), separate from the test accounts. A standard "
        "error after a closed-form value is the sample standard deviation of the batch "
        "estimates divided by the square root of the number of batches.",
        f"- Test accounts: {account_years:,} account-years of {CLAIMS_PER_YEAR:g} expected "
        "claims at each age, both estimators with the true parameters and the true expected "
        "unreported count. Amounts are in units of S squared.",
        "- T0 satisfies A1 to A3. S0 satisfies A1 and A2 and breaks "
        "A3: development scales with current incurred.",
        "- Claim sizes are heavy-tailed, so means of squared errors are skewed and their "
        "standard errors are themselves noisy.",
        "",
        "## Parameters by age",
        "",
        sections["parameters"],
        "",
        "## Closed form against simulation, one account-year",
        "",
        "Squared difference is the expected squared difference between the portfolio-factor and "
        "status estimates, (7.1). Status MSE is (7.2). Portfolio-factor MSE is (7.4), which "
        "includes the covariance term.",
        "",
        sections["check"],
        "",
        f"The largest gaps were {largest[THEORY_RUN]:.1f} approximate standard errors under T0 and "
        f"{largest[BASELINE_RUN]:.1f} under S0. Combining errors in quadrature ignores "
        "dependence from shared estimated parameters.",
        "",
        "## The three terms, the covariance term and the weight",
        "",
        "The shares are those of the incurred-per-claim, open-share and reported-count terms "
        "of (7.1). The covariance term is (f - 1) times the class-weighted covariance of "
        "current incurred and remaining development, per account-year. The gain is one minus "
        "status MSE over portfolio-factor MSE. The 'no cov.' column sets the covariance term to "
        "zero as under A3. The 'formula' column uses one minus (7.2) divided by (7.4). "
        "The weight is the unrestricted best weight of "
        "Theorem 8 for one account-year.",
        "",
        sections["terms"],
        "",
        "Five accident years at 12 to 60 months, level "
        "exposure: best weight on the status estimate "
        + "; ".join(
            f"{run} {s['weight']:.3f} ({s['weight_se']:.3f})" for run, s in summaries.items()
        )
        + ". Squared difference over status MSE: "
        + "; ".join(
            f"{run} {s['difference_over_status']:.3f} ({s['difference_over_status_se']:.3f})"
            for run, s in summaries.items()
        )
        + ".",
        "",
        "## Closed form against the stored study results, S0",
        "",
        "Five-year totals of the study's stored S0 results (all 1,000 portfolios), "
        f"{estimator_gloss(BOOK_FACTOR)} against "
        f"{estimator_gloss(ORACLE)}, squared errors over the account's "
        "expected ultimate, times 10,000. The closed form uses the true parameters; the stored "
        "portfolio factor uses each portfolio's own chain-ladder "
        "factors, so the stored values include the error of "
        "estimating the portfolio factor, which the closed form does not treat.",
        "",
        sections["stored"],
        "",
        "## The best weight against the stored study results",
        "",
        "The weight on the status estimate that minimizes the mean squared error of the "
        "five-year total, by band. Closed form: (8.4) with the S0 class moments, the true "
        "parameters and the scenario's account severity coefficient of variation (S0 has "
        "none). Stored: the least-squares weight between the stored `portfolio-factor` and "
        "`status` estimates, both with each "
        "portfolio's estimated parameters, all 1,000 portfolios, "
        f"with a standard error from {BOOTSTRAPS} resamples of whole portfolios.",
        "",
        sections["weights"],
        "",
    ]
    (tables / "closed-form.md").write_text("\n".join(text))
    return {
        "tables": str(tables / "closed-form.md"),
        "check": check,
        "stored": stored,
        "weights": weights,
        "summaries": summaries,
        "largest": largest,
    }
