import numpy as np
import pandas as pd

from ldf.features.calculator.display import styled


def _shown(frame: pd.DataFrame) -> list[list[str]]:
    lines = styled(frame).hide(axis="index").to_string(delimiter="|").splitlines()
    return [line.split("|") for line in lines[1:]]


def test_money_gets_thousands_separators_and_no_decimals():
    frame = pd.DataFrame({"ultimate loss": [2475816.4, 1234.6], "reported incurred": [1e6, 0.0]})
    assert _shown(frame) == [["2,475,816", "1,000,000"], ["1,235", "0"]]


def test_factors_keep_four_decimals_and_counts_one():
    frame = pd.DataFrame({"loss factor": [1.57531], "ultimate count": [5432.14]})
    assert _shown(frame) == [["1.5753", "5,432.1"]]


def test_years_and_ages_are_not_given_separators():
    frame = pd.DataFrame({"accident year": [2015], "age": [120], "ultimate loss": [1500.0]})
    assert _shown(frame) == [["2015", "120", "1,500"]]


def test_rounding_noise_shows_as_zero_and_blanks_stay_blank():
    frame = pd.DataFrame({"column residual": [-5e-12], "exposure": [np.nan]})
    assert _shown(frame) == [["0", ""]]
