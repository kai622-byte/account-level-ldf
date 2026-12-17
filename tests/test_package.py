import importlib

import numpy as np
import pytest

from ldf.shared import Triangle


def test_runtime_and_oracle_packages_import():
    for name in ("numpy", "pandas", "scipy", "streamlit", "openpyxl", "chainladder"):
        importlib.import_module(name)


def test_triangle_rejects_values_that_do_not_match_its_labels():
    with pytest.raises(ValueError, match="shape"):
        Triangle(
            origins=np.array([2020, 2021]), ages=np.array([12, 24, 36]), values=np.zeros((2, 2))
        )
