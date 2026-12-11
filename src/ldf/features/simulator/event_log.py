from dataclasses import dataclass, replace

import numpy as np
import pandas as pd
from scipy import stats

from ldf.features.simulator.scenario import (
    AccountRelativities,
    Scenario,
    default_expected_claims,
    draw_relativities,
)

EVENT_TYPES = ("report", "revision", "payment", "close", "reopen")
REPORT, REVISION, PAYMENT, CLOSE, REOPEN = range(len(EVENT_TYPES))
REVISION_COUNT = 4
_STREAMS = (
    "relativities",
    "exposure_error",
    "counts",
    "occurrence",
    "size",
    "without_payment",
    "report",
    "settlement",
    "revision",
    "additive",
    "closure_lag",
    "reopen",
)


@dataclass(frozen=True)
class SimulatedBook:
    scenario: Scenario
    events: pd.DataFrame
    claims: pd.DataFrame
    accounts: pd.DataFrame


@dataclass(frozen=True)
class _Reopenings:
    reopened: np.ndarray
    reopen_time: np.ndarray
    revision_time: np.ndarray
    reclose_time: np.ndarray
    extra: np.ndarray
    reserve: np.ndarray
    revised_reserve: np.ndarray


def _generators(seed: int | np.random.SeedSequence) -> dict[str, np.random.Generator]:
    sequence = seed if isinstance(seed, np.random.SeedSequence) else np.random.SeedSequence(seed)
    return {
        name: np.random.default_rng(child)
        for name, child in zip(_STREAMS, sequence.spawn(len(_STREAMS)), strict=True)
    }


def _sigma_for_cv(cv: float) -> float:
    return float(np.sqrt(np.log1p(cv**2)))


def _mean_one_lognormal(rng: np.random.Generator, sigma: float, size) -> np.ndarray:
    return np.exp(sigma * rng.standard_normal(size) - sigma**2 / 2)


def _accounts(
    scenario: Scenario,
    expected_claims: np.ndarray,
    relativities: AccountRelativities,
    rng: np.random.Generator,
) -> pd.DataFrame:
    n_accounts, n_years = len(expected_claims), scenario.n_years
    exposure = expected_claims / scenario.claim_frequency
    measured_exposure = exposure[:, None] * _mean_one_lognormal(
        rng, scenario.exposure_error_sd, (n_accounts, n_years)
    )

    def by_year(values: np.ndarray) -> np.ndarray:
        return np.repeat(values, n_years)

    return pd.DataFrame(
        {
            "account": by_year(np.arange(n_accounts)),
            "origin": np.tile(np.arange(n_years), n_accounts),
            "expected_claims": by_year(expected_claims),
            "frequency": by_year(relativities.frequency),
            "severity": by_year(relativities.severity),
            "speed": by_year(relativities.speed),
            "closure_lag": by_year(relativities.closure_lag),
            "deficiency": by_year(relativities.deficiency),
            "exposure": by_year(exposure),
            "measured_exposure": measured_exposure.ravel(),
        }
    )


def _report_delays(
    scenario: Scenario, rng: np.random.Generator, size_score: np.ndarray
) -> np.ndarray:
    n = len(size_score)
    slow = rng.random(n) < scenario.report_slow_share
    normal = rng.standard_normal(n)
    log_median = np.where(
        slow, np.log(scenario.report_slow_median), np.log(scenario.report_fast_median)
    )
    sigma = np.where(slow, scenario.report_slow_sigma, scenario.report_fast_sigma)
    return np.exp(log_median + sigma * normal + scenario.report_size_slope * size_score)


def _settlement_delays(
    scenario: Scenario,
    rng: np.random.Generator,
    size_score: np.ndarray,
    without_payment: np.ndarray,
    report: np.ndarray,
    speed: np.ndarray,
) -> np.ndarray:
    n = len(size_score)
    normal = rng.standard_normal(n)
    weight = scenario.settlement_fast_size_weight
    membership = weight * size_score + np.sqrt(1 - weight**2) * rng.standard_normal(n)
    fast = membership < stats.norm.ppf(scenario.settlement_fast_share)
    median = np.where(fast, scenario.settlement_fast_median, scenario.settlement_median)
    paid = median * np.exp(
        scenario.settlement_size_slope * size_score
        + scenario.settlement_sigma * normal
        - scenario.settlement_trend * (report - scenario.calendar_midpoint)
    )
    unpaid = scenario.without_payment_settlement_median * np.exp(
        scenario.without_payment_settlement_sigma * normal
    )
    return speed * np.where(without_payment, unpaid, paid)


def _adequacy(
    scenario: Scenario,
    deficiency: np.ndarray,
    size_score: np.ndarray,
    fraction: np.ndarray,
    time: np.ndarray,
) -> np.ndarray:
    median_odds = (1 - scenario.initial_adequacy) / scenario.initial_adequacy
    odds = (
        median_odds
        * deficiency
        * np.exp(
            -scenario.adequacy_size_slope * size_score
            - scenario.reserve_strengthening * (time - scenario.calendar_midpoint)
        )
    )
    start = 1 / (1 + odds)
    return 1 - (1 - start) * (1 - fraction) ** scenario.adequacy_power


def _case_path(
    scenario: Scenario,
    rng: np.random.Generator,
    case_size: np.ndarray,
    unpaid_reserve: np.ndarray,
    without_payment: np.ndarray,
    size_score: np.ndarray,
    deficiency: np.ndarray,
    report: np.ndarray,
    settlement_delay: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    n = len(case_size)
    fractions = np.sort(rng.random((n, REVISION_COUNT)), axis=1)
    major_noise = _mean_one_lognormal(rng, scenario.major_revision_sd, (n, REVISION_COUNT + 1))
    minor_noise = _mean_one_lognormal(rng, scenario.minor_revision_sd, (n, REVISION_COUNT))
    times = report[:, None] + fractions * settlement_delay[:, None]
    incurred = np.empty((n, REVISION_COUNT + 1))
    paid = np.zeros((n, REVISION_COUNT + 1))
    opening = _adequacy(scenario, deficiency, size_score, np.zeros(n), report)
    incurred[:, 0] = np.where(
        without_payment, unpaid_reserve, case_size * opening * major_noise[:, 0]
    )
    for k in range(1, REVISION_COUNT + 1):
        if k % 2:
            raw = incurred[:, k - 1] * minor_noise[:, k - 1]
        else:
            adequacy = _adequacy(
                scenario, deficiency, size_score, fractions[:, k - 1], times[:, k - 1]
            )
            raw = case_size * adequacy * major_noise[:, k]
        target_paid = np.minimum(case_size * scenario.payment_share * fractions[:, k - 1], raw)
        paid[:, k] = np.maximum(paid[:, k - 1], target_paid)
        incurred[:, k] = np.maximum(raw, paid[:, k - 1])
    return times, incurred, paid


def _reopenings(
    scenario: Scenario,
    rng: np.random.Generator,
    without_payment: np.ndarray,
    first_close: np.ndarray,
    speed: np.ndarray,
    severity_rel: np.ndarray,
) -> _Reopenings:
    n = len(first_close)
    reopened = (rng.random(n) < scenario.reopen_probability) & ~without_payment
    reopen_time = first_close + speed * rng.exponential(scenario.reopen_delay_mean, n)
    duration = speed * rng.exponential(scenario.reopen_duration_mean, n)
    fraction = rng.random(n)
    extra = (
        scenario.reopen_severity
        * scenario.mean_severity
        * severity_rel
        * _mean_one_lognormal(rng, _sigma_for_cv(scenario.reopen_cv), n)
    )
    noise = _mean_one_lognormal(rng, scenario.major_revision_sd, (n, 2))
    adequacy = scenario.reopen_adequacy
    return _Reopenings(
        reopened=reopened,
        reopen_time=reopen_time,
        revision_time=reopen_time + fraction * duration,
        reclose_time=reopen_time + duration,
        extra=extra,
        reserve=extra * adequacy * noise[:, 0],
        revised_reserve=extra * (adequacy + (1 - adequacy) * fraction) * noise[:, 1],
    )


def simulate_book(
    scenario: Scenario,
    seed: int | np.random.SeedSequence,
    *,
    exposure_scale: float = 1.0,
    expected_claims: np.ndarray | None = None,
    relativities: AccountRelativities | None = None,
) -> SimulatedBook:
    rng = _generators(seed)
    default_composition = expected_claims is None
    if default_composition:
        expected_claims = default_expected_claims(scenario)
    expected_claims = exposure_scale * np.asarray(expected_claims, dtype=float)
    if relativities is None:
        relativities = draw_relativities(scenario, len(expected_claims), rng["relativities"])
        if default_composition and scenario.large_account_share > 0:
            lags = relativities.closure_lag.copy()
            lags[-1] = scenario.large_account_closure_lag
            relativities = replace(relativities, closure_lag=lags)
    accounts = _accounts(scenario, expected_claims, relativities, rng["exposure_error"])

    counts = rng["counts"].poisson(
        np.repeat(expected_claims * relativities.frequency, scenario.n_years)
    )
    n = int(counts.sum())
    account = np.repeat(accounts["account"].to_numpy(), counts)
    origin = np.repeat(accounts["origin"].to_numpy(), counts)
    occurrence = origin + rng["occurrence"].random(n)
    severity_rel = relativities.severity[account]
    speed = relativities.speed[account]

    sigma = _sigma_for_cv(scenario.size_cv)
    size_normal = rng["size"].standard_normal(n)
    without_payment = rng["without_payment"].random(n) < scenario.without_payment_share
    paid_mean = scenario.mean_severity / (1 - scenario.without_payment_share)
    before_reopen_mean = paid_mean - (
        scenario.reopen_probability * scenario.reopen_severity * scenario.mean_severity
    )
    case_size = np.where(
        without_payment,
        0.0,
        (1 - scenario.additive_share)
        * before_reopen_mean
        * severity_rel
        * np.exp(sigma * size_normal - sigma**2 / 2),
    )
    size_score = size_normal
    if not scenario.settlement_relative_size:
        size_score = size_normal + np.log(severity_rel) / sigma

    report = occurrence + _report_delays(scenario, rng["report"], size_score)
    settlement_delay = _settlement_delays(
        scenario, rng["settlement"], size_score, without_payment, report, speed
    )
    settlement = report + settlement_delay
    additive = np.where(
        without_payment,
        0.0,
        scenario.additive_share
        * before_reopen_mean
        * severity_rel
        * _mean_one_lognormal(rng["additive"], _sigma_for_cv(scenario.additive_cv), n),
    )
    first_ultimate = case_size + additive
    revision_times, incurred_path, paid_path = _case_path(
        scenario,
        rng["revision"],
        case_size,
        scenario.without_payment_incurred * scenario.mean_severity * severity_rel,
        without_payment,
        size_score,
        relativities.deficiency[account],
        report,
        settlement_delay,
    )
    closure_lag = relativities.closure_lag[account] * rng["closure_lag"].exponential(1.0, n)
    first_close = settlement + closure_lag
    reopening = _reopenings(
        scenario, rng["reopen"], without_payment, first_close, speed, severity_rel
    )
    reopened = reopening.reopened
    ultimate = first_ultimate + np.where(reopened, reopening.extra, 0.0)

    times = np.column_stack(
        [
            report,
            revision_times,
            settlement,
            first_close,
            reopening.reopen_time,
            reopening.revision_time,
            reopening.reclose_time,
        ]
    )
    incurred = np.column_stack(
        [
            incurred_path,
            first_ultimate,
            first_ultimate,
            first_ultimate + reopening.reserve,
            first_ultimate + reopening.revised_reserve,
            ultimate,
        ]
    )
    paid = np.column_stack(
        [paid_path, first_ultimate, first_ultimate, first_ultimate, first_ultimate, ultimate]
    )
    always = np.ones(n, dtype=bool)
    valid = np.column_stack(
        [
            always,
            np.repeat(~without_payment[:, None], REVISION_COUNT, axis=1),
            closure_lag > 0,
            always,
            reopened,
            reopened,
            reopened,
        ]
    )
    event = np.empty(valid.shape, dtype=np.int8)
    event[:, 0] = REPORT
    event[:, 1 : REVISION_COUNT + 1] = REVISION
    event[:, REVISION_COUNT + 1] = np.where(without_payment, REVISION, PAYMENT)
    event[:, REVISION_COUNT + 2 :] = (CLOSE, REOPEN, REVISION, CLOSE)

    rows_per_claim = valid.sum(axis=1)
    claim_ids = np.arange(n)
    events = pd.DataFrame(
        {
            "claim": np.repeat(claim_ids, rows_per_claim),
            "account": np.repeat(account, rows_per_claim),
            "origin": np.repeat(origin, rows_per_claim),
            "time": times[valid],
            "event": pd.Categorical.from_codes(event[valid], categories=EVENT_TYPES),
            "incurred": incurred[valid],
            "outstanding": incurred[valid] - paid[valid],
            "paid": paid[valid],
        }
    )
    claims = pd.DataFrame(
        {
            "claim": claim_ids,
            "account": account,
            "origin": origin,
            "occurrence": occurrence,
            "report": report,
            "settlement": settlement,
            "closure": np.where(reopened, reopening.reclose_time, first_close),
            "ultimate": ultimate,
            "without_payment": without_payment,
            "reopened": reopened,
        }
    )
    return SimulatedBook(scenario=scenario, events=events, claims=claims, accounts=accounts)
