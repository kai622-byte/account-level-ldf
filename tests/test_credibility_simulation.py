"""The weight search must move just the two allocations of one balance."""

from itertools import combinations_with_replacement
from pathlib import Path

import numpy as np
import pytest

from ldf import account_level_ldf as model


@pytest.fixture
def experiment(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]))
    from tools.credibility import design, fit, simulate

    return design, fit, simulate


def test_annual_sweep_matches_portable_estimates(experiment):
    design, _, sim = experiment
    books, accounts = sim.trial("S0", 5, np.random.SeedSequence(321))
    for years, tails in ((5, (1.04, 1.01)), (10, (1.0, 1.0)), (10, (1.03, 1.01))):
        coef = design.coefficients(books, 5, years, tails)[:, None, :]
        for length in {5, years}:
            for exposure in (True, False):
                p = design.projection(coef, accounts[:, None], length, exposure)
                assert np.all(p.change[:, :, 0] == 0)
                if length == years and tails == (1.0, 1.0):
                    assert np.all(p.change[:, :, -1] == 0)
                for minimum in [1, 10, 75]:
                    profile = design.profile(books, 5, years, tails, minimum)
                    z = np.minimum(p.support / minimum, 1)
                    estimates = p.errors(z) + p.truth
                    for ix in (0, 12, 24, 36):
                        history = [
                            model.AccountYear(
                                2025 - j,
                                (j + 1) * 12,
                                *accounts[:3, ix, j].tolist(),
                                float(accounts[3, ix, j]) if exposure else None,
                            )
                            for j in range(length)
                        ]
                        expected = model.estimate(profile, history)
                        np.testing.assert_allclose(
                            estimates[0, ix], [r.ultimate_loss for r in expected.rows], atol=1e-10
                        )
                        assert p.portfolio[0, ix].sum() == pytest.approx(
                            expected.totals.portfolio_loss
                        )


def test_monotone_schedule_is_grid_optimal(experiment):
    _, fit, _ = experiment
    loss = np.random.default_rng(17).random((4, 6))
    expected = min(
        combinations_with_replacement(range(6), 4),
        key=lambda path: sum(loss[i, j] for i, j in enumerate(path)),
    )
    assert fit.monotone(loss) == list(expected)


def test_grid_counts_accounts_once_and_floors_before_scoring(experiment):
    design, fit, sim = experiment
    n = len(sim.BANDS)
    samples = np.ones((1, n, 3))
    p = design.Projection(
        support=np.array([[2, 2, 2]]),
        base=-samples,
        change=samples * [2, 2, 0],
        portfolio=samples,
        truth=samples * 0.5,
        opened=samples,
        years=3,
    )
    scores = np.zeros((1, 3, 9, 3, 101))
    count = np.zeros((1, 3, 9), dtype=int)
    fit.add_grid(scores, count, p)
    # Exclude the first age and the endpoint with no allocation to vary.
    assert count.sum() == count[0, 0, 1] == n
    mse, mae, bias = scores[0, 0, 1]
    assert mse.argmin() == 75
    assert mae[0] == -bias[0] == mae[100] == bias[100] == n * 0.5
