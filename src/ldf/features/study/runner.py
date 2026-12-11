import dataclasses
import hashlib
import json
import os
import subprocess
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.interpolate import RegularGridInterpolator

from ldf.features.development import calibrate
from ldf.features.estimators import (
    AccountTruth,
    CeilingInputs,
    EstimatorSettings,
    estimate,
    estimate_many,
)
from ldf.features.simulator import SCENARIOS, Scenario, simulate_book
from ldf.features.snapshots import (
    ClaimParameters,
    account_histories,
    account_truth,
    book_triangles,
    snapshot,
)
from ldf.features.snapshots import calibrate as measure_parameters
from ldf.shared import AccountRows, BookTriangles

MASTER_SEED = 20261210
RUN_ORDER = (
    "S0",
    "S14",
    "S13",
    "S1-low",
    "S1-high",
    "S2-low",
    "S2-high",
    "S7-low",
    "S7-high",
    "S8-low",
    "S8-high",
    "S3a-low",
    "S3a-high",
    "S3b-low",
    "S3b-high",
    "S11-low",
    "S11-high",
    "S4",
    "S5",
    "S6",
    "S12",
    "S9",
    "S10",
    "S15",
    "S0-spread-low",
    "S0-spread-high",
    "S0-exposure-error",
)
WITHOUT_EXPOSURE = "without exposure"
WITH_EXPOSURE = "with exposure"
MODES = (WITHOUT_EXPOSURE, WITH_EXPOSURE)
SCORED_YEARS = 5
TUNED_BANDS = (2.0, 5.0, 10.0, 25.0)
SEVERITY_CREDIBILITY_GRID = (10.0, 30.0, 100.0, 300.0, 1000.0, 1e6)
REGRESSION_YEARS_GRID = (3, 4, 5, 6, 7, 8, 10)
TUNING_BOOKS = 200
RESERVE_BANDS = 50
CREDIBILITY_VARIANTS = (1.0, 3.0, 30.0, 100.0)
CANDIDATES = ("status", "status-severity", "status-regression")
SHARED_BENCHMARKS = (
    "book-factor",
    "known-count",
    "open-ratio",
    "open-dollar",
    "blend-0.25",
    "blend-0.5",
    "blend-0.75",
)
EXPOSURE_BENCHMARKS = ("theisen-hybrid", "bornhuetter-ferguson", "benktander", "cape-cod")
CEILINGS = ("oracle-status-book", "oracle-status-account", "oracle-case")
TRUE_SPLIT = "status at true r and c"
RELATIVITY_FIELDS = ("severity", "speed", "closure_lag", "deficiency")
PARAMETER_FIELDS = (
    "reported_share",
    "open_development",
    "closed_development",
    "unreported_severity",
)


def benchmarks(mode: str) -> tuple[str, ...]:
    return SHARED_BENCHMARKS + (EXPOSURE_BENCHMARKS if mode == WITH_EXPOSURE else ())


def run_index(name: str) -> int:
    return RUN_ORDER.index(name) + 1


def book_seed(name: str, book: int, master_seed: int = MASTER_SEED) -> np.random.SeedSequence:
    return np.random.SeedSequence(master_seed, spawn_key=(run_index(name), 0, book))


def calibration_seed(name: str, master_seed: int = MASTER_SEED) -> np.random.SeedSequence:
    return np.random.SeedSequence(master_seed, spawn_key=(run_index(name), 1))


@dataclass(frozen=True)
class Observation:
    book: BookTriangles
    rows: AccountRows
    band: np.ndarray
    true_expected_count: np.ndarray
    relativities: dict[str, np.ndarray]
    open_claim_row: np.ndarray
    open_claim_incurred: np.ndarray


@dataclass(frozen=True)
class Truth:
    ultimate_loss: np.ndarray
    ultimate_count: np.ndarray
    expected_loss: np.ndarray
    expected_count: np.ndarray


@dataclass(frozen=True)
class Tuned:
    run: str
    parameters: ClaimParameters
    grid: dict[str, np.ndarray]
    grid_parameters: tuple[ClaimParameters, ...]
    severity_credibility: dict[str, float]
    regression_minimum_years: dict[str, int]
    tuning: dict

    @property
    def tail_incurred(self) -> float:
        return self.parameters.incurred_tail

    @property
    def tail_count(self) -> float:
        return self.parameters.count_tail

    def settings(self, mode: str, credibility: float = 10.0) -> EstimatorSettings:
        return EstimatorSettings(
            credibility=credibility,
            severity_credibility=self.severity_credibility[mode],
            regression_minimum_years=self.regression_minimum_years[mode],
        )


def observe(scenario: Scenario, seed) -> tuple[Observation, Truth]:
    sim = simulate_book(scenario, seed)
    snaps = snapshot(sim.events)
    book = book_triangles(snaps, sim.accounts, valuation_time=scenario.valuation_time)
    histories = account_histories(snaps, sim.accounts, valuation_time=scenario.valuation_time)
    latest = histories.latest()
    truth = account_truth(sim.claims, sim.accounts, scenario.mean_severity)
    scored = latest.origin > histories.origins[-1] - SCORED_YEARS
    rows = AccountRows(
        account=latest.account[scored],
        origin=latest.origin[scored],
        age=latest.age[scored],
        incurred=latest.incurred[scored],
        reported=latest.reported[scored],
        open=latest.open[scored],
        exposure=latest.exposure[scored],
    )
    accounts = sim.accounts.set_index(["account", "origin"]).sort_index()
    origin_index = rows.origin - histories.origins[0]
    keys = pd.MultiIndex.from_arrays([rows.account, origin_index])
    per_row = accounts.loc[keys]
    expected_count = per_row["expected_claims"].to_numpy(dtype=float)

    at_valuation = snaps[
        (snaps["status"] == "open")
        & (snaps["age"] == np.round(12 * (scenario.valuation_time - snaps["origin"])))
    ]
    row_position = pd.Series(np.arange(len(rows.account)), index=keys)
    claim_keys = pd.MultiIndex.from_arrays(
        [at_valuation["account"].to_numpy(), at_valuation["origin"].to_numpy()]
    )
    matched = claim_keys.isin(keys)
    observation = Observation(
        book=book,
        rows=rows,
        band=per_row["expected_claims"].to_numpy(dtype=float),
        true_expected_count=expected_count * per_row["frequency"].to_numpy(dtype=float),
        relativities={f: per_row[f].to_numpy(dtype=float) for f in RELATIVITY_FIELDS},
        open_claim_row=row_position.loc[claim_keys[matched]].to_numpy(),
        open_claim_incurred=at_valuation["incurred"].to_numpy()[matched],
    )
    truth_keys = pd.MultiIndex.from_arrays([truth.account, truth.origin])
    truth_position = pd.Series(np.arange(len(truth.account)), index=truth_keys)
    position = truth_position.loc[pd.MultiIndex.from_arrays([rows.account, rows.origin])].to_numpy()
    return observation, Truth(
        ultimate_loss=truth.ultimate_loss[position],
        ultimate_count=truth.ultimate_count[position],
        expected_loss=truth.expected_ultimate[position],
        expected_count=expected_count,
    )


def _without_exposure(rows: AccountRows) -> AccountRows:
    return dataclasses.replace(rows, exposure=None)


def _grid_axes(grid: dict[str, np.ndarray]) -> list[str]:
    return [f for f in RELATIVITY_FIELDS if len(np.unique(grid[f])) > 1]


def _account_truth(tuned: Tuned, observation: Observation) -> AccountTruth:
    ages = tuned.parameters.ages
    row_age = np.minimum(observation.rows.age, ages[-1])
    k = np.searchsorted(ages, row_age)
    axes = _grid_axes(tuned.grid)
    fields = ("severity",) + PARAMETER_FIELDS

    def table(params: ClaimParameters, name: str) -> np.ndarray:
        if name == "severity":
            return np.full(len(ages), params.severity)
        values = np.asarray(getattr(params, name), dtype=float)
        fallback = np.asarray(getattr(tuned.parameters, name), dtype=float)
        return np.where(np.isnan(values), fallback, values)

    if not axes:
        point = tuned.grid_parameters[0]
        return AccountTruth(**{name: table(point, name)[k] for name in fields})
    axis_values = [np.unique(tuned.grid[a]) for a in axes]
    shape = tuple(len(v) for v in axis_values)
    position = tuple(
        np.searchsorted(values, tuned.grid[a]) for a, values in zip(axes, axis_values, strict=True)
    )
    query = np.column_stack(
        [
            np.clip(observation.relativities[a], values[0], values[-1])
            for a, values in zip(axes, axis_values, strict=True)
        ]
    )
    result = {}
    for name in fields:
        grid_values = np.empty(shape + (len(ages),))
        for g, params in enumerate(tuned.grid_parameters):
            grid_values[tuple(p[g] for p in position)] = table(params, name)
        interpolator = RegularGridInterpolator(axis_values, grid_values, method="linear")
        result[name] = interpolator(query)[np.arange(len(k)), k]
    return AccountTruth(**result)


def ceiling_inputs(tuned: Tuned, observation: Observation) -> CeilingInputs:
    params = tuned.parameters
    return CeilingInputs(
        ages=params.ages,
        severity=params.severity,
        reported_share=params.reported_share,
        open_development=np.nan_to_num(params.open_development),
        closed_development=np.nan_to_num(params.closed_development),
        unreported_severity=np.nan_to_num(params.unreported_severity, nan=1.0),
        reserve_band_incurred=params.reserve_band_incurred * params.severity,
        reserve_band_ultimate=params.reserve_band_ultimate * params.severity,
        expected_count=observation.true_expected_count,
        account=_account_truth(tuned, observation),
        open_claim_row=observation.open_claim_row,
        open_claim_incurred=observation.open_claim_incurred,
    )


def _true_split_calibration(tuned: Tuned, book: BookTriangles):
    params = tuned.parameters
    ages = np.asarray(book.ages)
    index = np.searchsorted(params.ages, ages)
    closed = np.nan_to_num(params.closed_development[index])
    late = np.nan_to_num(params.unreported_severity[index], nan=1.0)
    try:
        return calibrate(
            book,
            tail_incurred=tuned.tail_incurred,
            tail_count=tuned.tail_count,
            closed_load=closed,
            late_relativity=late,
        )
    except ValueError:
        return None


def estimate_observation(tuned: Tuned, observation: Observation):
    cal = calibrate(
        observation.book, tail_incurred=tuned.tail_incurred, tail_count=tuned.tail_count
    )
    ceiling = ceiling_inputs(tuned, observation)
    true_split = _true_split_calibration(tuned, observation.book)
    frames = []
    for mode in MODES:
        rows = observation.rows if mode == WITH_EXPOSURE else _without_exposure(observation.rows)
        settings = tuned.settings(mode)
        names = CANDIDATES + benchmarks(mode) + CEILINGS
        results = estimate_many(names, cal, rows, settings, ceiling)
        if mode == WITH_EXPOSURE:
            for k in CREDIBILITY_VARIANTS:
                results[f"status at K = {k:g}"] = estimate(
                    "status", cal, rows, tuned.settings(mode, credibility=k)
                )
        if true_split is not None:
            results[TRUE_SPLIT] = estimate("status", true_split, rows, settings)
        for name, result in results.items():
            frames.append(
                pd.DataFrame(
                    {
                        "row": np.arange(len(rows.account)),
                        "mode": mode,
                        "estimator": name,
                        "estimate": result.loss,
                        "estimate_count": result.count,
                    }
                )
            )
    diagnostics = pd.DataFrame(
        {
            "age": cal.ages,
            "d": cal.open_development,
            "reported_share": cal.development.reported_share,
            "factor": cal.development.to_ultimate,
            "support": cal.support,
            "pooled": cal.pooled,
            "open_share": cal.open_share,
            "d_true_split": np.nan if true_split is None else true_split.open_development,
        }
    )
    estimates = pd.concat(frames, ignore_index=True)
    age_index = np.searchsorted(cal.ages, np.minimum(observation.rows.age, cal.ages[-1]))
    implied_open = cal.open_share[age_index] * observation.rows.reported
    return estimates, diagnostics, implied_open


def score(observation: Observation, truth: Truth, estimates: pd.DataFrame, implied_open):
    rows = observation.rows
    row = estimates["row"].to_numpy()
    year = estimates.assign(
        account=rows.account[row],
        band=observation.band[row],
        age=rows.age[row],
        reported=rows.reported[row],
        open=rows.open[row],
        implied_open=np.asarray(implied_open)[row],
        incurred=rows.incurred[row],
        truth=truth.ultimate_loss[row],
        truth_count=truth.ultimate_count[row],
        expected=truth.expected_loss[row],
        expected_count=truth.expected_count[row],
    )
    year["error"] = (year["estimate"] - year["truth"]) / year["expected"]
    year["count_error"] = (year["estimate_count"] - year["truth_count"]) / year["expected_count"]
    sums = [
        "estimate",
        "truth",
        "expected",
        "estimate_count",
        "truth_count",
        "expected_count",
        "reported",
        "open",
        "implied_open",
        "incurred",
    ]
    accounts = year.groupby(["account", "band", "mode", "estimator"], as_index=False)[sums].sum()
    accounts["open_ratio"] = np.divide(
        accounts["open"].to_numpy(),
        accounts["implied_open"].to_numpy(),
        out=np.full(len(accounts), np.nan),
        where=accounts["implied_open"].to_numpy() > 0,
    )
    years = year.assign(squared=year["error"] ** 2, count_squared=year["count_error"] ** 2)
    years = years.groupby(["band", "age", "mode", "estimator"], as_index=False).agg(
        accounts=("error", "size"),
        error_sum=("error", "sum"),
        squared_sum=("squared", "sum"),
        count_error_sum=("count_error", "sum"),
        count_squared_sum=("count_squared", "sum"),
    )
    return accounts, years


def score_book(name: str, tuned: Tuned, book: int, master_seed: int = MASTER_SEED):
    scenario = SCENARIOS[name]
    observation, truth = observe(scenario, book_seed(name, book, master_seed))
    estimates, diagnostics, implied_open = estimate_observation(tuned, observation)
    accounts, years = score(observation, truth, estimates, implied_open)
    for frame in (accounts, years, diagnostics):
        frame.insert(0, "book", book)
        frame.insert(0, "run", name)
    accounts.insert(2, "half", "selection" if book % 2 == 0 else "reporting")
    return accounts, years, diagnostics


def _tuning_errors(tuned: Tuned, observation: Observation, truth: Truth) -> list[dict]:
    cal = calibrate(
        observation.book, tail_incurred=tuned.tail_incurred, tail_count=tuned.tail_count
    )
    in_cells = np.isin(observation.band, TUNED_BANDS)
    account = observation.rows.account
    records = []
    for mode in MODES:
        rows = observation.rows if mode == WITH_EXPOSURE else _without_exposure(observation.rows)
        variants = [
            ("severity", k, EstimatorSettings(severity_credibility=k))
            for k in SEVERITY_CREDIBILITY_GRID
        ]
        variants += [
            ("regression", m, EstimatorSettings(regression_minimum_years=m))
            for m in REGRESSION_YEARS_GRID
        ]
        for kind, value, settings in variants:
            name = "status-severity" if kind == "severity" else "status-regression"
            loss = estimate(name, cal, rows, settings).loss
            frame = (
                pd.DataFrame(
                    {
                        "account": account,
                        "estimate": loss,
                        "truth": truth.ultimate_loss,
                        "expected": truth.expected_loss,
                    }
                )[in_cells]
                .groupby("account")
                .sum()
            )
            error = (frame["estimate"] - frame["truth"]) / frame["expected"]
            records.append(
                {
                    "mode": mode,
                    "kind": kind,
                    "value": value,
                    "squared": float((error**2).sum()),
                    "accounts": len(error),
                }
            )
    return records


def _tuning_book(args):
    name, parameters_tuned, t, master_seed = args
    scenario = SCENARIOS[name]
    seed = np.random.SeedSequence(master_seed, spawn_key=(run_index(name), 1, 1, t))
    observation, truth = observe(scenario, seed)
    return _tuning_errors(parameters_tuned, observation, truth)


def calibration_run(
    name: str,
    master_seed: int = MASTER_SEED,
    tuning_books: int = TUNING_BOOKS,
    pool: ProcessPoolExecutor | None = None,
) -> Tuned:
    scenario = SCENARIOS[name]
    parameters_seed = np.random.SeedSequence(master_seed, spawn_key=(run_index(name), 1, 0))
    measured = measure_parameters(scenario, parameters_seed, reserve_bands=RESERVE_BANDS)
    grid = {f: np.asarray(getattr(measured.grid, f), dtype=float) for f in RELATIVITY_FIELDS}
    untuned = Tuned(
        run=name,
        parameters=measured.book,
        grid=grid,
        grid_parameters=measured.grid_parameters,
        severity_credibility={m: 100.0 for m in MODES},
        regression_minimum_years={m: 5 for m in MODES},
        tuning={},
    )
    jobs = [(name, untuned, t, master_seed) for t in range(tuning_books)]
    records = [
        r
        for batch in (pool.map(_tuning_book, jobs) if pool else map(_tuning_book, jobs))
        for r in batch
    ]
    table = pd.DataFrame(records).groupby(["mode", "kind", "value"])[["squared", "accounts"]].sum()
    table["mse"] = table["squared"] / table["accounts"]
    chosen_severity = {}
    chosen_regression = {}
    for mode in MODES:
        sev = table.loc[(mode, "severity")]["mse"]
        reg = table.loc[(mode, "regression")]["mse"]
        chosen_severity[mode] = float(sev.idxmin())
        chosen_regression[mode] = int(reg.idxmin())
    tuning = {
        f"{mode} | {kind} | {value:g}": float(mse)
        for (mode, kind, value), mse in table["mse"].items()
    }
    return dataclasses.replace(
        untuned,
        severity_credibility=chosen_severity,
        regression_minimum_years=chosen_regression,
        tuning=tuning,
    )


def _score_chunk(args):
    name, tuned, books, master_seed = args
    parts = [score_book(name, tuned, b, master_seed) for b in books]
    return tuple(pd.concat(frames, ignore_index=True) for frames in zip(*parts, strict=True))


def _commit() -> str:
    root = Path(__file__).resolve().parents[4]
    try:
        head = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        dirty = subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except OSError, subprocess.CalledProcessError:
        return "unknown"
    return head + ("-dirty" if dirty else "")


def parameter_document() -> Path:
    return Path(__file__).resolve().parents[4] / "docs" / "research" / "simulation-parameters.md"


def _document_hash() -> str:
    path = parameter_document()
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else "missing"


def _json_ready(value):
    if isinstance(value, dict):
        return {str(k): _json_ready(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_ready(v) for v in value]
    if isinstance(value, np.generic):
        return value.item()
    return value


def run(
    name: str,
    books: int,
    out: Path,
    master_seed: int = MASTER_SEED,
    workers: int | None = None,
    chunk: int = 10,
    tuning_books: int = TUNING_BOOKS,
) -> dict:
    out = Path(out) / name
    out.mkdir(parents=True, exist_ok=True)
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    started = time.perf_counter()
    with ProcessPoolExecutor(workers) as pool:
        tuned = calibration_run(name, master_seed, tuning_books, pool)
        calibrated = time.perf_counter()
        jobs = [
            (name, tuned, list(range(s, min(s + chunk, books))), master_seed)
            for s in range(0, books, chunk)
        ]
        parts = list(pool.map(_score_chunk, jobs))
    finished = time.perf_counter()
    accounts, years, diagnostics = (
        pd.concat(frames, ignore_index=True) for frames in zip(*parts, strict=True)
    )
    accounts.to_parquet(out / "accounts.parquet", index=False)
    years.to_parquet(out / "years.parquet", index=False)
    diagnostics.to_parquet(out / "calibration.parquet", index=False)
    manifest = {
        "run": name,
        "run_index": run_index(name),
        "books": books,
        "master_seed": master_seed,
        "commit": _commit(),
        "parameter_document_sha256": _document_hash(),
        "scenario": dataclasses.asdict(SCENARIOS[name]),
        "tail_incurred": tuned.tail_incurred,
        "tail_count": tuned.tail_count,
        "severity_credibility": tuned.severity_credibility,
        "regression_minimum_years": tuned.regression_minimum_years,
        "tuning_books": tuning_books,
        "tuning_mse": tuned.tuning,
        "claim_parameters": {
            f.name: np.asarray(getattr(tuned.parameters, f.name)).tolist()
            for f in dataclasses.fields(tuned.parameters)
        },
        "workers": workers,
        "calibration_seconds": calibrated - started,
        "scoring_seconds": finished - calibrated,
        "seconds_per_book": (finished - calibrated) * workers / max(books, 1),
    }
    (out / "manifest.json").write_text(json.dumps(_json_ready(manifest), indent=2))
    return manifest


def load(results: Path, runs=None) -> dict[str, pd.DataFrame]:
    results = Path(results)
    names = [p.name for p in sorted(results.iterdir()) if (p / "manifest.json").exists()]
    names = [n for n in RUN_ORDER if n in names and (runs is None or n in runs)]
    tables = {}
    for kind in ("accounts", "years", "calibration"):
        tables[kind] = pd.concat(
            [pd.read_parquet(results / n / f"{kind}.parquet") for n in names], ignore_index=True
        )
    tables["manifests"] = {
        n: json.loads((results / n / "manifest.json").read_text()) for n in names
    }
    return tables
