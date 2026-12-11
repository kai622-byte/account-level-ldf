import numpy as np
import pytest

from ldf.features.realbook import decay_tail, tail
from ldf.features.realbook.tails import DECAY, DOUBLE, NONE


def test_decay_tail_extends_a_geometric_decay_without_limit():
    excess = 0.08 * 0.5 ** np.arange(4)
    fitted = decay_tail(1 + excess)
    expected = np.prod(1 + excess[-1] * 0.5 ** np.arange(1, 200))
    assert fitted.decay == pytest.approx(0.5)
    assert fitted.factor == pytest.approx(expected)
    assert not fitted.fallback


def test_only_the_last_four_factors_are_fitted():
    late = 1 + 0.02 * 0.5 ** np.arange(4)
    assert decay_tail(np.r_[3.0, 2.0, late]).factor == pytest.approx(decay_tail(late).factor)


def test_a_factor_at_or_below_one_falls_back_to_the_last_factor_once():
    fitted = decay_tail(np.array([1.03, 0.999, 1.004, 1.002]))
    assert fitted.fallback
    assert fitted.factor == pytest.approx(1.002)


def test_factors_that_do_not_decay_fall_back_to_the_last_factor_once():
    fitted = decay_tail(np.array([1.001, 1.002, 1.004, 1.008]))
    assert fitted.fallback
    assert fitted.factor == pytest.approx(1.008)


def test_a_last_factor_below_one_gives_no_tail_on_fallback():
    assert decay_tail(np.array([1.03, 1.01, 1.004, 0.998])).factor == 1.0


def test_the_three_rules_are_none_decay_and_twice_the_decay_excess():
    factors = 1 + 0.04 * 0.5 ** np.arange(4)
    decay = tail(factors, DECAY).factor
    assert tail(factors, NONE).factor == 1.0
    assert tail(factors, DOUBLE).factor == pytest.approx(1 + 2 * (decay - 1))
    with pytest.raises(ValueError, match="unknown tail rule"):
        tail(factors, "other")
