from dataclasses import dataclass, replace

import numpy as np
from scipy import stats

CELL_BANDS = (2.0, 5.0, 10.0, 25.0)
POST_PROTOCOL = "post-protocol"
REAL_BOOK_FIT = {
    "report_slow_share": 0.5704701850304498,
    "report_slow_median": 1.4417306110955057,
    "report_slow_sigma": 0.9749580127188997,
    "settlement_fast_share": 0.6285016352558221,
    "settlement_fast_size_weight": 0.6901098221147536,
    "settlement_median": 3.3186364722366664,
    "settlement_sigma": 0.39345785287297863,
    "without_payment_settlement_median": 0.09052853480260366,
    "without_payment_settlement_sigma": 1.0193257492298953,
    "initial_adequacy": 0.0010008339946605876,
    "adequacy_power": 5.2744100770402005,
    "adequacy_size_slope": 1.2581684937087108,
    "without_payment_share": 0.5780672759090025,
}


@dataclass(frozen=True)
class Scenario:
    name: str
    family: str
    role: str
    strength: str = ""
    n_years: int = 10
    valuation_time: float = 10.0
    bands: tuple[float, ...] = (2.0, 5.0, 10.0, 25.0, 50.0, 100.0, 250.0)
    band_counts: tuple[int, ...] = (25, 25, 10, 8, 6, 4, 2)
    claim_frequency: float = 0.05
    mean_severity: float = 1.0
    large_account_share: float = 0.0
    large_account_closure_lag: float = 0.0
    frequency_cv: float = 0.0
    severity_cv: float = 0.0
    speed_sd: float = 0.0
    closure_lag_mean: float = 0.0
    deficiency_sd: float = 0.0
    exposure_error_sd: float = 0.0
    size_cv: float = 3.0
    without_payment_share: float = 0.2
    without_payment_incurred: float = 0.1
    without_payment_settlement_median: float = 0.15
    without_payment_settlement_sigma: float = 0.6
    additive_share: float = 0.0
    additive_cv: float = 2.5
    report_fast_median: float = 0.0078
    report_fast_sigma: float = 1.61
    report_slow_median: float = 0.925
    report_slow_sigma: float = 0.84
    report_slow_share: float = 0.167
    report_size_slope: float = 0.0
    settlement_fast_share: float = 0.5
    settlement_fast_size_weight: float = 0.45
    settlement_fast_median: float = 0.04
    settlement_median: float = 2.02
    settlement_size_slope: float = 0.1
    settlement_sigma: float = 0.645
    settlement_relative_size: bool = False
    settlement_trend: float = 0.0
    initial_adequacy: float = 0.22
    adequacy_power: float = 1.6
    adequacy_size_slope: float = 1.0
    reserve_strengthening: float = 0.0
    major_revision_sd: float = 0.3
    minor_revision_sd: float = 0.1
    payment_share: float = 0.5
    reopen_probability: float = 0.0
    reopen_delay_mean: float = 0.75
    reopen_duration_mean: float = 0.6
    reopen_severity: float = 1.0
    reopen_cv: float = 1.5
    reopen_adequacy: float = 0.6
    calendar_midpoint: float = 5.0


@dataclass(frozen=True)
class AccountRelativities:
    frequency: np.ndarray
    severity: np.ndarray
    speed: np.ndarray
    closure_lag: np.ndarray
    deficiency: np.ndarray

    def __len__(self) -> int:
        return len(self.frequency)

    @classmethod
    def constant(
        cls,
        n_accounts: int,
        *,
        frequency: float = 1.0,
        severity: float = 1.0,
        speed: float = 1.0,
        closure_lag: float = 0.0,
        deficiency: float = 1.0,
    ) -> AccountRelativities:
        def full(value: float) -> np.ndarray:
            return np.full(n_accounts, float(value))

        return cls(
            full(frequency), full(severity), full(speed), full(closure_lag), full(deficiency)
        )


def default_expected_claims(scenario: Scenario) -> np.ndarray:
    expected = np.repeat(np.asarray(scenario.bands, dtype=float), scenario.band_counts)
    if scenario.large_account_share > 0:
        share = scenario.large_account_share
        expected = np.append(expected, expected.sum() * share / (1 - share))
    return expected


def _gamma_quantile(probabilities: np.ndarray, cv: float) -> np.ndarray:
    if cv == 0:
        return np.ones_like(probabilities)
    shape = 1 / cv**2
    return stats.gamma.ppf(probabilities, shape, scale=1 / shape)


def _lognormal_quantile(probabilities: np.ndarray, sd: float) -> np.ndarray:
    return np.exp(sd * stats.norm.ppf(probabilities))


def _relativities_at(
    scenario: Scenario,
    *,
    frequency: np.ndarray,
    severity: np.ndarray,
    speed: np.ndarray,
    closure_lag: np.ndarray,
    deficiency: np.ndarray,
) -> AccountRelativities:
    return AccountRelativities(
        frequency=_gamma_quantile(frequency, scenario.frequency_cv),
        severity=_gamma_quantile(severity, scenario.severity_cv),
        speed=_lognormal_quantile(speed, scenario.speed_sd),
        closure_lag=scenario.closure_lag_mean * stats.expon.ppf(closure_lag),
        deficiency=_lognormal_quantile(deficiency, scenario.deficiency_sd),
    )


def draw_relativities(
    scenario: Scenario, n_accounts: int, rng: np.random.Generator
) -> AccountRelativities:
    uniforms = rng.random((5, n_accounts))
    return _relativities_at(
        scenario,
        frequency=uniforms[0],
        severity=uniforms[1],
        speed=uniforms[2],
        closure_lag=uniforms[3],
        deficiency=uniforms[4],
    )


def relativity_grid(
    scenario: Scenario, quantiles: tuple[float, ...] = (0.05, 0.25, 0.5, 0.75, 0.95)
) -> AccountRelativities:
    probabilities = np.asarray(quantiles, dtype=float)
    varying = {
        "severity": scenario.severity_cv > 0,
        "speed": scenario.speed_sd > 0,
        "closure_lag": scenario.closure_lag_mean > 0,
        "deficiency": scenario.deficiency_sd > 0,
    }
    axes = [probabilities if flag else np.array([0.5]) for flag in varying.values()]
    mesh = [axis.ravel() for axis in np.meshgrid(*axes, indexing="ij")]
    grid = _relativities_at(
        scenario,
        frequency=np.full(len(mesh[0]), 0.5),
        severity=mesh[0],
        speed=mesh[1],
        closure_lag=mesh[2],
        deficiency=mesh[3],
    )
    grid = replace(grid, frequency=np.ones(len(grid)))
    if scenario.large_account_closure_lag > 0:
        lags = np.array([0.0, scenario.large_account_closure_lag])
        grid = AccountRelativities(
            frequency=np.tile(grid.frequency, 2),
            severity=np.tile(grid.severity, 2),
            speed=np.tile(grid.speed, 2),
            closure_lag=np.repeat(lags, len(grid)),
            deficiency=np.tile(grid.deficiency, 2),
        )
    return grid


def _registry() -> dict[str, Scenario]:
    s0 = Scenario(name="S0", family="S0", role="qualifying")

    def variant(family: str, role: str, strength: str = "", **changes) -> Scenario:
        name = f"{family}-{strength}" if strength else family
        return replace(s0, name=name, family=family, role=role, strength=strength, **changes)

    fast = 0.25
    runs = [
        s0,
        variant("S14", "qualifying", initial_adequacy=1.0, additive_share=0.5),
        variant("S13", "qualifying", initial_adequacy=1.0),
        variant("S1", "qualifying", "low", frequency_cv=0.15),
        variant("S1", "qualifying", "high", frequency_cv=0.6),
        variant("S2", "qualifying", "low", severity_cv=0.25, settlement_relative_size=True),
        variant("S2", "qualifying", "high", severity_cv=0.5, settlement_relative_size=True),
        variant("S7", "qualifying", "low", report_size_slope=0.3),
        variant("S7", "qualifying", "high", report_size_slope=0.6),
        variant("S8", "qualifying", "low", reopen_probability=0.05),
        variant("S8", "qualifying", "high", reopen_probability=0.15),
        variant("S3a", "stress", "low", speed_sd=0.3),
        variant("S3a", "stress", "high", speed_sd=0.6),
        variant("S3b", "stress", "low", closure_lag_mean=0.25),
        variant("S3b", "stress", "high", closure_lag_mean=0.75),
        variant("S11", "stress", "low", deficiency_sd=0.25),
        variant("S11", "stress", "high", deficiency_sd=0.5),
        variant("S4", "stress", initial_adequacy=s0.initial_adequacy / (2 - s0.initial_adequacy)),
        variant("S5", "stress", initial_adequacy=1.3, adequacy_size_slope=0.0),
        variant("S6", "stress", reserve_strengthening=0.08),
        variant("S12", "stress", settlement_trend=0.06),
        variant("S9", "stress", large_account_share=0.3, large_account_closure_lag=0.75),
        variant(
            "S10",
            "stress",
            report_fast_median=s0.report_fast_median * fast,
            report_slow_median=s0.report_slow_median * fast,
            settlement_fast_median=s0.settlement_fast_median * fast,
            settlement_median=s0.settlement_median * fast,
            without_payment_settlement_median=s0.without_payment_settlement_median * fast,
        ),
        variant("S15", "stress", without_payment_share=0.5, settlement_fast_size_weight=0.9),
        variant(
            "S0",
            "sensitivity",
            "spread-low",
            size_cv=1.65,
            initial_adequacy=0.265,
            adequacy_power=1.25,
        ),
        variant(
            "S0",
            "sensitivity",
            "spread-high",
            size_cv=5.0,
            initial_adequacy=0.206,
            adequacy_power=1.39,
        ),
        variant("S0", "sensitivity", "exposure-error", exposure_error_sd=0.2),
        variant(
            "T0",
            "theory",
            without_payment_share=0.0,
            settlement_fast_size_weight=0.0,
            settlement_size_slope=0.0,
            initial_adequacy=1.0,
            major_revision_sd=0.0,
            minor_revision_sd=0.0,
            additive_share=0.5,
        ),
        variant("R1", POST_PROTOCOL, **REAL_BOOK_FIT),
    ]
    return {scenario.name: scenario for scenario in runs}


SCENARIOS = _registry()
