"""Replay all saved scenario inputs in Node. Requires Python 3.10+ and Node, no packages.

From the project root, after run.py:
    python tools/reserve_scenarios/verify_desktop.py
"""

import csv
import json
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from hashlib import sha256
from math import isfinite
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "dist" / "ldf-reserve-comparison"
sys.path.insert(0, str(ROOT / "tools"))
from try_example import load_portfolio  # noqa: E402

SCENARIOS = ("few", "many", "redundant", "inadequate")
RULES = {
    "base": {},
    "plus20_24": {"percent": 20, "through_age": 24},
    "minus20_24": {"percent": -20, "through_age": 24},
    "plus20_all": {"percent": 20},
    "minus20_all": {"percent": -20},
}
FIELDS = ("Five-year ultimate", "Latest ultimate", "Five-year control", "Latest control")
ENGINE = (ROOT / "desktop" / "engine.js").read_text(encoding="utf-8")
REPLAY = """
const {ages, years, accounts, rules} = JSON.parse(require("fs").readFileSync(0, "utf8"));
const profile = LDF.calibrate(ages, years);
const out = {};
for (const [key, rows] of Object.entries(accounts)) {
  for (const use of [0, 1]) {
    const account = rows.map(r => ({...r, exposure: use ? 200 : null}));
    const estimates = {};
    for (const [name, reserve_adjustment] of Object.entries(rules)) {
      const result = LDF.estimate(profile, account, {reserve_adjustment});
      const latest = result.rows[result.rows.length - 1];
      estimates[name] = [result.totals.ultimate_loss, latest.ultimate_loss,
                         result.totals.portfolio_loss, latest.portfolio_loss];
    }
    out[key + "/" + use] = estimates;
  }
}
process.stdout.write(JSON.stringify(out));
"""


@dataclass
class Check:
    comparisons: int = 0
    max_gap: float = 0
    cent_mismatches: int = 0

    def compare(self, actual, expected):
        if not isfinite(actual) or not isfinite(expected):
            raise ValueError("Nonfinite estimate")
        self.comparisons += 1
        self.max_gap = max(self.max_gap, abs(actual - expected))
        self.cent_mismatches += round(actual, 2) != round(expected, 2)


def read_inputs(name):
    accounts = {}
    with (HERE / f"{name}-inputs.csv").open(newline="") as source:
        for row in csv.DictReader(source):
            key = row["youngest_month"] + "/" + row["account"]
            accounts.setdefault(key, []).append(
                {
                    field: parse(row[field])
                    for field, parse in (
                        ("year", int),
                        ("age", int),
                        ("incurred", float),
                        ("reported", int),
                        ("open", int),
                        ("case_reserve", float),
                    )
                }
            )
    for month in range(12, 25):
        for account in range(1, 1001):
            history = accounts[f"{month}/{account}"]
            if [r["year"] for r in history] != list(range(2021, 2026)) or [
                r["age"] for r in history
            ] != list(range(month + 48, month - 1, -12)):
                raise ValueError(f"Invalid account history in {name} for {month}/{account}")
    if len(accounts) != 13_000:
        raise ValueError(f"Unexpected number of account histories in {name}")
    return accounts


def verify(name, node, ages, years):
    # Send only the raw input histories and portfolio triangles to the JS engine.
    data = dict(ages=ages, years=years, accounts=read_inputs(name), rules=RULES)
    run = subprocess.run(
        [node, "-e", ENGINE + REPLAY],
        input=json.dumps(data, default=asdict, allow_nan=False),
        text=True,
        capture_output=True,
        check=True,
    )
    estimates = json.loads(run.stdout)
    checks = [Check() for _ in FIELDS]
    with (HERE / f"{name}.csv").open(newline="") as source:
        for row in csv.DictReader(source):
            key = "/".join(row[field] for field in ("month", "account", "exposure"))
            actual = estimates.pop(key)
            for option in RULES:
                columns = (option, option + "_newest", "portfolio", "portfolio_newest")
                for check, amount, column in zip(checks, actual[option], columns, strict=True):
                    check.compare(amount, float(row[column]))
    if estimates or any(check.comparisons != 130_000 for check in checks):
        raise ValueError(f"Incomplete reference data in {name}")
    return checks


def main():
    node = shutil.which("node")
    if not node:
        raise SystemExit("Node.js is required for the replay")
    ages, years = load_portfolio(ROOT / "examples")
    version = subprocess.check_output([node, "--version"], text=True).strip()
    lines = [
        f"Python {sys.version.split()[0]} and Node {version}",
        f"desktop/engine.js SHA-256 {sha256(ENGINE.encode()).hexdigest()}",
        "4 scenarios x 1,000 histories x 13 months x 2 exposure modes x 5 reserve settings",
        "The control is checked under each setting. Each distinct control is repeated five times.",
        "Cents use Python round(value, 2) for both outputs. Dollar gaps use unrounded amounts.",
        "",
        f"{'Scenario':<12} {'Measure':<20} {'Checked':>10} {'Max gap ($)':>17} {'Same cents':>12}",
    ]
    total = [Check() for _ in FIELDS]
    for name in (*SCENARIOS, "All"):
        checks = total if name == "All" else verify(name, node, ages, years)
        for field, sample, combined in zip(FIELDS, checks, total, strict=True):
            if name != "All":
                combined.comparisons += sample.comparisons
                combined.max_gap = max(combined.max_gap, sample.max_gap)
                combined.cent_mismatches += sample.cent_mismatches
            lines.append(
                f"{name:<12} {field:<20} {sample.comparisons:>10,} {sample.max_gap:>17.10g} "
                f"{sample.comparisons - sample.cent_mismatches:>12,}"
            )
    matched = all(not check.cent_mismatches for check in total)
    lines.append("All amounts agree to the cent." if matched else "Cent discrepancies detected.")
    report = "\n".join(lines) + "\n"
    (HERE / "desktop-parity.log").write_text(report, encoding="utf-8")
    print(report, end="")
    if not matched:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
