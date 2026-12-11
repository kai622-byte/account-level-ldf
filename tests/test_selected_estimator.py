import re
from pathlib import Path

from ldf.features.calculator import SELECTED_ESTIMATOR, WITH_EXPOSURE, WITHOUT_EXPOSURE

FINDINGS = Path(__file__).resolve().parents[1] / "docs" / "research" / "simulation-findings.md"


def test_calculator_applies_the_estimators_the_findings_name():
    text = FINDINGS.read_text()
    for mode, label in ((WITHOUT_EXPOSURE, "Without exposure"), (WITH_EXPOSURE, "With exposure")):
        match = re.search(rf"\*\*{label}:\*\* the calculator applies `([^`]+)`", text)
        assert match, f"the findings do not name the estimator for {mode}"
        assert SELECTED_ESTIMATOR[mode] == match.group(1)
