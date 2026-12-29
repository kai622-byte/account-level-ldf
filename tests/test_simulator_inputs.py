"""Run the offline simulator's CSV importer against the shipped calculation engine."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="Simulator import tests require Node.js")
SCRIPT = (
    (ROOT / "desktop/engine.js").read_text()
    + (ROOT / "simulator/inputs.js").read_text()
    + """
const args = JSON.parse(require("fs").readFileSync(0, "utf8"));
try {
  const {profile, rows, warnings, synthetic} = Inputs.parse(...args);
  const estimate = profile && LDF.estimate(profile, rows);
  console.log(JSON.stringify({rows, warnings, estimate, synthetic}));
} catch (error) {
  console.log(JSON.stringify({error: error.message}));
}
"""
)


def parse(mode, files, **options):
    result = subprocess.check_output(
        [NODE, "-e", SCRIPT], text=True, input=json.dumps([mode, files, options])
    )
    return json.loads(result)


def test_combined_ldfs_with_bom_quoted_amount_and_optional_actual():
    rows = parse(
        "ldf",
        {
            "ldf": (
                "\ufeffaccident_year,reported_incurred,reported_count,loss_ldf,count_ldf,actual_ultimate\r\n"
                '2024,"12,345.67",8,1.3,1.2,\r\n2025,0,0,1.7,1.5,0'
            )
        },
    )["rows"]
    assert rows[0] == dict(
        year=2024,
        incurred=12345.67,
        reported=8,
        loss_ldf=1.3,
        count_ldf=1.2,
        actual=None,
        age=None,
        exposure=None,
        open=None,
    )
    assert rows[1]["actual"] == 0


def test_join_schedule_by_exact_age_with_tsv_account():
    files = {
        "ldf": "age,loss_ldf,count_ldf\n12,1.55,1.1\n24,1.22,1.04",
        "account": "YEAR\tage\tincurred\treported\tactual_ultimate\n2024\t24\t1,000\t4\t1220",
    }
    row = parse("ldf", files)["rows"][0]
    assert row["actual"] == 1220
    assert (row["incurred"], row["loss_ldf"], row["count_ldf"]) == (1000, 1.22, 1.04)
    files["account"] = files["account"].replace("\t24\t", "\t17\t")
    assert "age 17" in parse("ldf", files)["error"]


def test_schedule_only_constructs_up_to_ten_synthetic_years_from_the_youngest_ages():
    schedule = "age,loss_ldf,count_ldf\n" + "".join(
        f"{age},1.5,1.2\n" for age in range(144, 0, -12)
    )
    files = {"ldf": schedule}
    result = parse("ldf", files, simReports=10, outside=25_000, trend=0.25)
    assert result["synthetic"] and "by construction" in result["warnings"][0]
    assert [row["year"] for row in result["rows"]] == list(range(10, 0, -1))
    assert [row["age"] for row in result["rows"]] == list(range(12, 121, 12))
    first, second = result["rows"][:2]
    assert first["reported"] == 10 and first["incurred"] == pytest.approx(200_000)
    assert second["incurred"] == pytest.approx(160_000)
    assert first["exposure"] is first["open"] is first["actual"] is None
    assert "outside severity" in parse("ldf", files, simReports=10)["error"]
    assert "simulated reports" in parse("ldf", files, outside=25_000)["error"]


@pytest.mark.parametrize(
    ("data", "error"),
    [
        ("2025,1,1,1,1\n2025,2,1,1,1", "Duplicate account year"),
        ("2025,1,1,1", "width"),
        ("2025,1,1,1.1,0.99", "count LDF"),
        ("2025,1,1,0,1", "loss LDF"),
        ("2025,1,1.1,1,1", "whole number"),
        ("10000,1,1,1,1", "between 1 and 9999"),
        ("2025,1,0,1,1", "no reported claims"),
        ("2025,=10+10,1,1,1", "incurred"),
        ("2025,1e9999,1,1,1", "incurred"),
        ("2025,1,1,1,1\n" * 11, "at most ten"),
    ],
)
def test_invalid_ldfs(data, error):
    files = {"ldf": "year,incurred,reported,loss_ldf,count_ldf\n" + data}
    assert error in parse("ldf", files)["error"]


def test_desktop_examples_use_exposure_only_when_both_sides_supply_it():
    examples = ROOT / "examples"
    files = {
        "account": (examples / "account_history.csv").read_text(),
        "incurred": (examples / "book_incurred.csv").read_text(),
        "reported": (examples / "book_reported_counts.csv").read_text(),
        "open": (examples / "book_open_counts.csv").read_text(),
        "exposure": (examples / "book_exposure.csv").read_text(),
    }
    result = parse("triangle", files)
    assert result["estimate"]["mode"] == "with exposure"
    assert result["estimate"]["totals"]["ultimate_loss"] == pytest.approx(2_475_815.64, abs=0.01)
    del files["exposure"]
    pooled = parse("triangle", files)
    assert pooled["estimate"]["mode"] == "without exposure"
    assert "pooled counts" in pooled["warnings"][0]


TRIANGLES = {
    "incurred": "year,12,24\n2024,100,120\n2025,90,",
    "reported": "year,12,24\n2024,10,12\n2025,8,",
    "open": "year,12,24\n2024,5,3\n2025,4,",
}


def test_diagonal_fallback_is_labelled_and_applies_tails():
    result = parse("triangle", TRIANGLES, tailLoss=1.1, tailCount=1.05)
    assert "in-sample" in result["warnings"][0]
    assert [r["age"] for r in result["rows"]] == [24, 12]
    assert [r["incurred"] for r in result["rows"]] == [120, 90]
    assert [r["loss_ldf"] for r in result["rows"]] == pytest.approx([1.1, 1.32])
    assert [r["count_ldf"] for r in result["rows"]] == pytest.approx([1.05, 1.26])


@pytest.mark.parametrize(
    ("column", "value", "error"),
    [
        ("open", "year,12,36\n2024,5,3\n2025,4,", "age columns"),
        ("open", "year,12,24\n2023,5,3\n2025,4,", "year mismatch"),
        ("open", "year,12,24\n2024,,3\n2025,4,", "2024 at 12 months"),
        ("open", "year,12,24\n2024,5,3\n2025,4,0", "future cells"),
        ("open", "year,12,24\n2024,5,3\n2025,10,", "open count"),
        ("exposure", "year,exposure\n2024,50\n2026,60", "year mismatch"),
        ("account", "year,age,incurred,reported,open\n2023,12,11,2,1", "absent"),
    ],
)
def test_invalid_triangles(column, value, error):
    assert error in parse("triangle", {**TRIANGLES, column: value})["error"]


def test_tables_are_bounded_before_calibration():
    long = "year,12\n" + "2025,10\n" * 501
    wide = "year," + ",".join(map(str, range(1, 242))) + "\n"
    assert "500 data rows" in parse("triangle", {"incurred": long})["error"]
    assert "241 columns" in parse("triangle", {"incurred": wide})["error"]
