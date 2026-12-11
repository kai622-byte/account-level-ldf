import dataclasses
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import optimize

from ldf.features.paper import Column, write_tables
from ldf.features.realbook.books import PRIMARY, Fitted, fit, load
from ldf.features.simulator import (
    CELL_BANDS,
    POST_PROTOCOL,
    SCENARIOS,
    Scenario,
    simulate_book,
)
from ldf.features.snapshots import measure_claim_parameters, snapshot
from ldf.features.study import (
    WITH_EXPOSURE,
    WITHOUT_EXPOSURE,
    mean_signed_error,
    primary_difference,
    read_accounts,
    slope,
)
from ldf.shared import estimator_gloss, estimator_label

BASE = "S0"
FITTED = "R1"
SCORED_AGES = (12, 24, 36, 48, 60)
SHARE_TOLERANCE = 0.03
FACTOR_EXCESS_TOLERANCE = 0.10
FIT_SEED = 20261211
CHECK_SEED = 20261212
FIT_SCALE = 6.0
CHECK_SCALE = 20.0
LATE_AGE_WEIGHT = 0.5
ROUNDS = 2
EVALUATIONS = 4000
BOUNDS = {
    "report_slow_share": (0.05, 0.95),
    "report_slow_median": (0.2, 6.0),
    "report_slow_sigma": (0.3, 2.5),
    "settlement_fast_share": (0.02, 0.95),
    "settlement_fast_size_weight": (0.0, 0.98),
    "settlement_median": (0.3, 8.0),
    "settlement_sigma": (0.2, 2.0),
    "without_payment_settlement_median": (0.005, 3.0),
    "without_payment_settlement_sigma": (0.2, 2.0),
    "initial_adequacy": (0.001, 0.9),
    "adequacy_power": (0.3, 6.0),
    "adequacy_size_slope": (0.0, 2.5),
}
START = {
    "report_slow_share": 0.58,
    "report_slow_median": 1.3,
    "report_slow_sigma": 1.25,
    "settlement_fast_share": 0.35,
    "settlement_fast_size_weight": 0.8,
    "settlement_median": 2.0,
    "settlement_sigma": 0.9,
    "without_payment_settlement_median": 0.25,
    "without_payment_settlement_sigma": 0.8,
    "initial_adequacy": 0.08,
    "adequacy_power": 1.6,
    "adequacy_size_slope": 1.0,
}


@dataclass(frozen=True)
class Targets:
    ages: np.ndarray
    reported_share: np.ndarray
    open_share: np.ndarray
    factor: np.ndarray
    without_payment_share: float

    @classmethod
    def from_book(cls, fitted: Fitted) -> Targets:
        calibration = fitted.calibration
        real = fitted.real
        reported = real.measures["reported"][:, -1]
        outstanding = real.measures["outstanding"][:, -1]
        with_payment = real.measures["closed_with_payment"][:, -1]
        mature = ~np.isnan(reported)
        without = reported[mature] - outstanding[mature] - with_payment[mature]
        return cls(
            ages=np.asarray(calibration.ages),
            reported_share=calibration.development.reported_share,
            open_share=calibration.open_share,
            factor=calibration.development.to_ultimate,
            without_payment_share=float(without.sum() / reported[mature].sum()),
        )


@dataclass(frozen=True)
class Measured:
    ages: np.ndarray
    reported_share: np.ndarray
    open_share: np.ndarray
    factor: np.ndarray
    claims: int


def _to_unit(name: str, value: float) -> float:
    low, high = BOUNDS[name]
    share = (value - low) / (high - low)
    return float(np.log(share / (1 - share)))


def _from_unit(name: str, unit: float) -> float:
    low, high = BOUNDS[name]
    return float(low + (high - low) / (1 + np.exp(-unit)))


def scenario_with(values: dict[str, float], without_payment_share: float) -> Scenario:
    return dataclasses.replace(
        SCENARIOS[BASE],
        name=FITTED,
        family=FITTED,
        role=POST_PROTOCOL,
        strength="",
        without_payment_share=without_payment_share,
        **values,
    )


def measure(scenario: Scenario, seed: int, scale: float, ages: np.ndarray) -> Measured:
    book = simulate_book(scenario, seed, exposure_scale=scale)
    parameters = measure_claim_parameters(snapshot(book.events, ages), book.claims)
    return Measured(
        ages=np.asarray(ages),
        reported_share=parameters.reported_share,
        open_share=parameters.open_share,
        factor=parameters.incurred_factor,
        claims=parameters.claim_count,
    )


def residuals(measured: Measured, targets: Targets) -> np.ndarray:
    weight = np.where(np.isin(targets.ages, SCORED_AGES), 1.0, LATE_AGE_WEIGHT)
    reported = (measured.reported_share - targets.reported_share) / SHARE_TOLERANCE
    opened = (measured.open_share - targets.open_share) / SHARE_TOLERANCE
    excess = (measured.factor - 1) / (targets.factor - 1) - 1
    return np.concatenate([weight * reported, weight * opened, weight * excess / 0.10])


def fit_scenario(
    targets: Targets,
    seed: int = FIT_SEED,
    scale: float = FIT_SCALE,
    max_evaluations: int = EVALUATIONS,
    rounds: int = ROUNDS,
    start: dict[str, float] | None = None,
) -> tuple[Scenario, dict]:
    names = list(BOUNDS)
    values = dict(start or START)
    history: list[float] = []

    def objective(unit: np.ndarray) -> float:
        trial = {name: _from_unit(name, u) for name, u in zip(names, unit, strict=True)}
        scenario = scenario_with(trial, targets.without_payment_share)
        loss = float(np.sum(residuals(measure(scenario, seed, scale, targets.ages), targets) ** 2))
        history.append(loss)
        return loss

    losses = []
    for _ in range(rounds):
        result = optimize.minimize(
            objective,
            np.array([_to_unit(name, values[name]) for name in names]),
            method="Nelder-Mead",
            options={"maxfev": max_evaluations, "xatol": 1e-3, "fatol": 1e-4, "adaptive": True},
        )
        values = {name: _from_unit(name, u) for name, u in zip(names, result.x, strict=True)}
        losses.append(float(result.fun))
    scenario = scenario_with(values, targets.without_payment_share)
    return scenario, {
        "evaluations": len(history),
        "start_loss": history[0],
        "loss_by_round": losses,
        "loss": losses[-1],
        "values": values,
    }


def within_tolerance(measured: Measured, targets: Targets) -> dict[str, np.ndarray]:
    return {
        "reported_share": np.abs(measured.reported_share - targets.reported_share)
        <= SHARE_TOLERANCE,
        "open_share": np.abs(measured.open_share - targets.open_share) <= SHARE_TOLERANCE,
        "factor": np.abs((measured.factor - 1) / (targets.factor - 1) - 1)
        <= FACTOR_EXCESS_TOLERANCE,
    }


def write_fit(path: Path, scenario: Scenario, targets: Targets, diagnostics: dict) -> None:
    record = {
        "scenario": FITTED,
        "base": BASE,
        "fit_seed": FIT_SEED,
        "fit_scale": FIT_SCALE,
        "target_ages": targets.ages.tolist(),
        "target_reported_share": targets.reported_share.tolist(),
        "target_open_share": targets.open_share.tolist(),
        "target_factor": targets.factor.tolist(),
        "without_payment_share": targets.without_payment_share,
        "parameters": {name: getattr(scenario, name) for name in BOUNDS},
        "diagnostics": {k: v for k, v in diagnostics.items() if k != "values"},
    }
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2) + "\n")


SCORED = ("status", "known-count", "open-dollar", "blend-0.25", "blend-0.5", "blend-0.75")
SLOPED = ("book-factor", "known-count", "status")
BLEND_WEIGHTS = {"book-factor": 0.0, "blend-0.25": 0.25, "blend-0.5": 0.5, "blend-0.75": 0.75}
BASELINE = "book-factor"
STATUS = "status"
KNOWN_COUNT = "known-count"
CLOSEST_BLEND = "blend-0.75"
BAND_ESTIMATORS = ("book-factor", "known-count", "blend-0.75", "status", "oracle-case")
SUBSETS = (
    ("all portfolios", None),
    ("even portfolios", "selection"),
    ("odd portfolios", "reporting"),
)
ADDENDUM_DATE = "11 December 2026"


def target_table(targets: Targets, measured: Measured) -> pd.DataFrame:
    inside = within_tolerance(measured, targets)
    return pd.DataFrame(
        {
            "age": [str(a) for a in targets.ages],
            "share_target": targets.reported_share,
            "share_fitted": measured.reported_share,
            "share_ok": np.where(inside["reported_share"], "yes", "no"),
            "open_target": targets.open_share,
            "open_fitted": measured.open_share,
            "open_ok": np.where(inside["open_share"], "yes", "no"),
            "factor_target": targets.factor,
            "factor_fitted": measured.factor,
            "factor_gap": (measured.factor - 1) / (targets.factor - 1) - 1,
            "factor_ok": np.where(inside["factor"], "yes", "no"),
        }
    )


def _accounts(results: Path, run: str, mode: str, half: str | None) -> pd.DataFrame:
    filters = [("mode", "=", mode), ("band", "<=", max(CELL_BANDS))]
    if half is not None:
        filters.append(("half", "=", half))
    return read_accounts(Path(results), run, filters=filters)


def score_row(results: Path, run: str, label: str, mode: str, half: str | None) -> dict:
    table = _accounts(results, run, mode, half)
    row = {"run": run, "books": label}
    scores = {}
    for name in SCORED:
        score = primary_difference(table, name, BASELINE)
        row[name], row[f"{name}_se"] = score.value, score.se
        scores[name] = score.value
    against = primary_difference(table, STATUS, KNOWN_COUNT)
    row["against_known"], row["against_known_se"] = against.value, against.se
    blend = primary_difference(table, STATUS, CLOSEST_BLEND)
    row["against_blend"], row["against_blend_se"] = blend.value, blend.se
    for name in SLOPED:
        fitted = slope(table, name)
        row[f"slope_{name}"], row[f"slope_{name}_se"] = fitted.value, fitted.se
    bias = mean_signed_error(table, STATUS)
    row["bias"], row["bias_se"] = bias.value, bias.se
    candidates = {0.0: 0.0, 1.0: scores[STATUS]} | {
        weight: scores[name] for name, weight in BLEND_WEIGHTS.items() if name != BASELINE
    }
    row["best_weight"] = min(candidates, key=candidates.get)
    return row


def band_table(results: Path, run: str, mode: str) -> pd.DataFrame:
    table = read_accounts(Path(results), run, filters=[("mode", "=", mode)])
    rows = []
    for name in BAND_ESTIMATORS:
        part = table[table["estimator"] == name]
        per_book = (
            part.assign(squared=part["error"] ** 2)
            .groupby(["band", "book"], observed=True)["squared"]
            .mean()
        )
        mse = per_book.groupby("band", observed=True).agg(["mean", "sem"])
        row = {"estimator": estimator_label(name)}
        for band, values in mse.iterrows():
            rmse = float(np.sqrt(values["mean"]))
            row[f"band_{band:g}"] = rmse
            row[f"band_{band:g}_se"] = float(values["sem"] / (2 * rmse))
        rows.append(row)
    return pd.DataFrame(rows)


def development_table(results: Path, run: str, real: Fitted) -> pd.DataFrame:
    manifest = json.loads((Path(results) / run / "manifest.json").read_text())
    parameters = manifest["claim_parameters"]
    calibration = pd.read_parquet(Path(results) / run / "calibration.parquet")
    by_age = calibration.groupby("age")["d"].agg(["mean", "std"])
    ages = [int(a) for a in real.calibration.ages if int(a) in SCORED_AGES]
    index = [list(parameters["ages"]).index(a) for a in ages]
    real_index = [int(np.searchsorted(real.calibration.ages, a)) for a in ages]
    return pd.DataFrame(
        {
            "age": [str(a) for a in ages],
            "real": real.calibration.open_development[real_index],
            "claim_level": np.asarray(parameters["open_development"])[index],
            "calibrated": by_age.loc[ages, "mean"].to_numpy(),
            "calibrated_sd": by_age.loc[ages, "std"].to_numpy(),
            "late": np.asarray(parameters["unreported_severity"])[index],
            "open_incurred": np.asarray(parameters["open_incurred"])[index],
            "closed_incurred": np.asarray(parameters["closed_incurred"])[index],
        }
    )


TARGET_COLUMNS = [
    Column("age", "Age"),
    Column("share_target", "Real", 3, group="Reported, F"),
    Column("share_fitted", "Fitted", 3, group="Reported, F"),
    Column("share_ok", "Within", group="Reported, F"),
    Column("open_target", "Real", 3, group="Open share"),
    Column("open_fitted", "Fitted", 3, group="Open share"),
    Column("open_ok", "Within", group="Open share"),
    Column("factor_target", "Real", 3, group="To ultimate, f"),
    Column("factor_fitted", "Fitted", 3, group="To ultimate, f"),
    Column("factor_gap", "Excess gap, %", 1, 100, True, group="To ultimate, f"),
    Column("factor_ok", "Within", group="To ultimate, f"),
]
SCORE_COLUMNS = [
    Column("run", "Run"),
    Column("books", "Portfolios"),
    *[Column(name, name, 3, signed=True, error=f"{name}_se") for name in SCORED],
]
PAIRED = "status against"
SLOPES = "Slope on open ratio, %"
SLOPE_COLUMNS = [
    Column("run", "Run"),
    Column("books", "Portfolios"),
    Column("against_known", KNOWN_COUNT, 3, signed=True, group=PAIRED, error="against_known_se"),
    Column("against_blend", CLOSEST_BLEND, 3, signed=True, group=PAIRED, error="against_blend_se"),
    *[
        Column(
            f"slope_{name}",
            estimator_label(name),
            1,
            100,
            True,
            group=SLOPES,
            error=f"slope_{name}_se",
        )
        for name in SLOPED
    ],
    Column("bias", "Mean error of status, %", 2, 100, True, error="bias_se"),
    Column("best_weight", "Best weight", 2),
]
PER_OPEN = "Development per open claim, d"
PER_CLAIM = "Incurred per claim, units of S"
DEVELOPMENT_COLUMNS = [
    Column("age", "Age"),
    Column("real", "Real portfolio, calibrated", 2, group=PER_OPEN),
    Column("claim_level", "R1, claim level", 2, group=PER_OPEN),
    Column("calibrated", "R1, calibrated (sd)", 2, group=PER_OPEN, error="calibrated_sd"),
    Column("late", "Late-report relativity r", 2),
    Column("open_incurred", "Open", 2, group=PER_CLAIM),
    Column("closed_incurred", "Closed", 2, group=PER_CLAIM),
]


def band_columns(table: pd.DataFrame) -> list[Column]:
    bands = sorted(
        (c for c in table.columns if c.startswith("band_") and not c.endswith("_se")),
        key=lambda c: float(c.split("_")[1]),
    )
    return [Column("estimator", "Estimator")] + [
        Column(c, c.split("_")[1], 1, 100, error=f"{c}_se") for c in bands
    ]


def write_fitted_report(results: Path, study: Path, data: Path, out: Path) -> dict:
    out = Path(out)
    tables = out / "paper" / "tables"
    real = fit(load(data)[PRIMARY])
    targets = Targets.from_book(real)
    record = json.loads((out / "research" / "real-book" / "fitted-scenario.json").read_text())
    stored = {name: getattr(SCENARIOS[FITTED], name) for name in BOUNDS}
    if stored != record["parameters"]:
        raise ValueError("scenario R1 in the registry differs from fitted-scenario.json")
    measured = measure(SCENARIOS[FITTED], CHECK_SEED, CHECK_SCALE, targets.ages)
    target = target_table(targets, measured)
    rows = [score_row(results, FITTED, label, WITH_EXPOSURE, half) for label, half in SUBSETS] + [
        score_row(study, BASE, label, WITH_EXPOSURE, half) for label, half in SUBSETS
    ]
    scores = pd.DataFrame(rows)
    bands = band_table(results, FITTED, WITHOUT_EXPOSURE)
    development = development_table(results, FITTED, real)
    sections = {
        "target": write_tables(tables, "fitted-targets", target, TARGET_COLUMNS),
        "scores": write_tables(tables, "fitted-scores", scores, SCORE_COLUMNS),
        "slopes": write_tables(tables, "fitted-slopes", scores, SLOPE_COLUMNS),
        "bands": write_tables(tables, "fitted-bands", bands, band_columns(bands)),
        "development": write_tables(tables, "fitted-development", development, DEVELOPMENT_COLUMNS),
    }
    scored = target[target["age"].isin([str(a) for a in SCORED_AGES])]
    misses_scored = int((scored[["share_ok", "open_ok", "factor_ok"]] == "no").to_numpy().sum())
    misses_all = int((target[["share_ok", "open_ok", "factor_ok"]] == "no").to_numpy().sum())
    manifest = json.loads((Path(results) / FITTED / "manifest.json").read_text())
    parameters = "; ".join(f"`{name}` {value:.4g}" for name, value in stored.items())
    text = [
        "# A simulated scenario fitted to the real portfolio",
        "",
        "Generated by `uv run ldf-realbook fitted-report`.",
        "",
        f"**Added after the protocol ({ADDENDUM_DATE}).** Scenario R1 was built after the "
        "study's protocol was fixed and after its results were seen. It takes no part in the "
        "selection, is not a qualifying, stress or sensitivity run, and changes no stored "
        "result. Its portfolios draw their seeds from a run index of its own.",
        "",
        "**What it is.** The baseline simulator with twelve parameters refitted so that the "
        "reporting pattern, the open share and the case-incurred factors by age match the "
        "Travelers Indemnity triangle at its decay tails. The share of claims closed without "
        f"payment is set to the triangle's, {targets.without_payment_share:.3f} (closed "
        "without loss payment over reported, accident years at 120 months). The portfolio keeps "
        "the study's 80 accounts and 1,675 expected claims a year, so it matches the real "
        "portfolio's patterns and not its size.",
        "",
        "**What it is not.** The fit matches three portfolio-level curves. It does not show that "
        "real claims behave as the simulator's claims do: many claim processes give the same "
        "three curves. The real counts are not on the basis of the real amounts "
        "(`reconciliation.md`), and the simulator's are.",
        "",
        "## Fit",
        "",
        f"Nelder-Mead in two rounds from a stated start, {record['diagnostics']['evaluations']:,} "
        f"evaluations on one portfolio of about 100,000 claims (seed {FIT_SEED}); loss "
        f"{record['diagnostics']['start_loss']:.0f} at the start and "
        f"{record['diagnostics']['loss']:.2f} at the end. Fitted values: {parameters}.",
        "",
        "The fit drives the opening adequacy to its lower bound: a claim of median size opens "
        "at 0.1% of its ultimate. Within this simulator the real factors at 12 months are "
        "reached only with case estimates that start near zero.",
        "",
        f"Tolerances, set before the fit and the same as the baseline's: {SHARE_TOLERANCE} on "
        f"each share and {FACTOR_EXCESS_TOLERANCE:.0%} on each factor's excess over one. "
        f"Measured on a separate portfolio of {measured.claims:,} claims (seed {CHECK_SEED}):",
        "",
        sections["target"],
        "",
        f"At the scored ages, 12 to 60 months, {misses_scored} of 15 targets are outside "
        f"tolerance. Over all ten ages {misses_all} of 30 are.",
        "",
        "Development per open claim was not a target. The claim-level value in R1 and the "
        "value the calibration returns on R1's portfolios, against the real portfolio's:",
        "",
        sections["development"],
        "",
        "## Scores",
        "",
        f"The study's scoring on {manifest['books']:,} portfolios of R1 (incurred tail "
        f"{manifest['tail_incurred']:.4f}, count tail {manifest['tail_count']:.5f} from its "
        "calibration portfolio), with exposure, accounts of 2 to 25 expected claims a year: the "
        "mean over the four bands of the log of mean squared error relative to "
        f"{estimator_gloss(BASELINE)}, standard errors over portfolios. S0 is recomputed from "
        "the study's stored results by the same code. Even and odd portfolios are the study's "
        "selection and reporting halves; for R1 the split has no role "
        "and shows the spread between independent halves.",
        "",
        sections["scores"],
        "",
        "Paired differences of `status` against `known-count` and against the 75% blend, the "
        "slope of signed error on the open ratio, the mean signed error of `status`, and "
        "the weight on `status` with the lowest score among 0, 0.25, 0.5, 0.75 and 1:",
        "",
        sections["slopes"],
        "",
        "Root mean squared error of the five-year ultimate in percent of expected ultimate, "
        "R1, all portfolios, without exposure, by band of expected claims a year:",
        "",
        sections["bands"],
        "",
    ]
    path = out / "research" / "real-book" / "fitted-scenario.md"
    path.write_text("\n".join(text))
    return {
        "path": str(path),
        "target": target,
        "scores": scores,
        "bands": bands,
        "development": development,
        "misses_scored": misses_scored,
        "misses_all": misses_all,
    }
