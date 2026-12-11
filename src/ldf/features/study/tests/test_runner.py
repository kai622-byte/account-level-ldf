import dataclasses
import hashlib
import json

import numpy as np
import pandas as pd
import pytest

from ldf.features.simulator import SCENARIOS
from ldf.features.study.runner import (
    Observation,
    Truth,
    book_seed,
    calibration_run,
    estimate_observation,
    observe,
    parameter_document,
    run,
    score,
)


@pytest.fixture(scope="module")
def s0_tuned():
    return calibration_run("S0", tuning_books=2)


def _tables(path, name):
    return {
        k: pd.read_parquet(path / name / f"{k}.parquet")
        for k in ("accounts", "years", "calibration")
    }


@pytest.mark.slow
def test_two_scenario_two_book_run_reruns_to_identical_tables_and_records_its_provenance(tmp_path):
    for out in (tmp_path / "first", tmp_path / "second"):
        for name in ("S0", "S13"):
            run(name, 2, out, workers=2, chunk=1, tuning_books=2)
    for name in ("S0", "S13"):
        first, second = _tables(tmp_path / "first", name), _tables(tmp_path / "second", name)
        for kind in first:
            pd.testing.assert_frame_equal(first[kind], second[kind])
        manifest = json.loads((tmp_path / "first" / name / "manifest.json").read_text())
        assert manifest["scenario"] == json.loads(json.dumps(dataclasses.asdict(SCENARIOS[name])))
        assert manifest["master_seed"] == 20261210
        assert len(manifest["commit"]) >= 40
        expected_hash = hashlib.sha256(parameter_document().read_bytes()).hexdigest()
        assert manifest["parameter_document_sha256"] == expected_hash
        accounts = first["accounts"]
        assert set(accounts["half"]) == {"selection", "reporting"}
        assert set(accounts.loc[accounts["book"] == 0, "half"]) == {"selection"}


def test_estimates_never_see_the_truth_and_scoring_joins_it_afterwards(s0_tuned):
    assert not {f.name for f in dataclasses.fields(Observation)} & {
        f.name for f in dataclasses.fields(Truth)
    }
    observation, truth = observe(SCENARIOS["S0"], book_seed("S0", 0))
    estimates, _, implied = estimate_observation(s0_tuned, observation)
    doubled = dataclasses.replace(truth, ultimate_loss=truth.ultimate_loss * 2)
    plain, _ = score(observation, truth, estimates, implied)
    shifted, _ = score(observation, doubled, estimates, implied)
    pd.testing.assert_series_equal(plain["estimate"], shifted["estimate"])
    np.testing.assert_allclose(shifted["truth"], 2 * plain["truth"])


def test_size_bands_come_from_simulator_parameters_not_realized_counts():
    scenario = SCENARIOS["S1-high"]
    observation, truth = observe(scenario, book_seed("S1-high", 0))
    expected_bands = np.repeat(np.asarray(scenario.bands), scenario.band_counts)
    per_account = pd.Series(observation.band).groupby(observation.rows.account).first()
    np.testing.assert_array_equal(per_account.to_numpy(), expected_bands)
    np.testing.assert_array_equal(truth.expected_count, observation.band)
    realized = pd.Series(truth.ultimate_count).groupby(observation.rows.account).sum() / 5
    assert not np.allclose(realized.to_numpy(), per_account.to_numpy())
