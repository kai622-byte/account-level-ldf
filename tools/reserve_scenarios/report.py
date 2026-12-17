"""Turn the simulation output into an interactive report and four example cases."""

import csv
import json
import sys
from dataclasses import asdict
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "dist" / "ldf-reserve-comparison"
sys.path.insert(0, str(ROOT / "tools"))
from try_example import load_portfolio  # noqa: E402


def read(filename):
    with (OUT / filename).open(encoding="utf-8", newline="") as source:
        yield from csv.DictReader(source)


def render():
    fields = (
        "mae",
        "estimate_mean",
        "bias_pct",
        "within10_pct",
        "closer",
        "mae_improvement_pct",
        "final_mean",
    )
    data = {}
    for r in read("results.csv"):
        k = "/".join(r[f] for f in ("youngest_month", "exposure", "scope"))
        group = data.setdefault(k, {}).setdefault(r["scenario"], {})
        group[r["method"]] = [round(float(r[f]), 6) for f in fields]
    assert len(data) == 52 and all(
        len(x) == 4 and all(len(y) == 6 for y in x.values()) for x in data.values()
    )
    encoded = json.dumps(data, allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
    template = (HERE / "comparison.html").read_text(encoding="utf-8")
    (OUT / "comparison.html").write_text(template.replace("/* DATA */", encoded), encoding="utf-8")


def cases():
    ages, years = load_portfolio(ROOT / "examples")
    book = {"name": "Simulated", "ages": ages, "years": [asdict(y) for y in years]}
    names = {
        "few": "Few open claims",
        "many": "Many open claims",
        "redundant": "Redundant reserves",
        "inadequate": "Inadequate reserves",
    }
    directory = OUT / "case-files"
    directory.mkdir(exist_ok=True)
    with ZipFile(OUT.parent / "Account-Level-LDF-four-cases.zip", "w", ZIP_DEFLATED) as bundle:
        for i, (key, label) in enumerate(names.items(), 1):
            rows = []
            for line in read(f"{key}-inputs.csv"):
                if line["youngest_month"] == "17" and line["account"] == "1":
                    row = {k: int(line[k]) for k in ["year", "age", "reported", "open"]}
                    rows.append(
                        dict(
                            row,
                            exposure=200,
                            incurred=float(line["incurred"]),
                            case_reserve=float(line["case_reserve"]),
                        )
                    )
                    if len(rows) == 5:
                        break
            assert [r["age"] for r in rows] == [65, 53, 41, 29, 17]
            case = dict(
                format="account-level-ldf-1",
                name=label + " · Account 1",
                book=book,
                rows=rows,
                exposure=True,
                rule=dict(percent=0, through_age=24),
            )
            file = directory / f"{i}-{key}.json"
            file.write_text(
                json.dumps(case, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8"
            )
            bundle.write(file, file.name)


if __name__ == "__main__":
    render()
    cases()
