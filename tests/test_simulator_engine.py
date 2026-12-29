"""The offline simulator must compare both methods on the same synthetic accounts."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="Simulator tests require Node.js")
LDF = (
    "accident_year,reported_incurred,reported_count,loss_ldf,count_ldf,actual_ultimate\n"
    "2026,50000,8,2,1.25,\n2025,80000,10,1.25,1.25,"
)


def run(mode="ldf", files=None, **options):
    html = (ROOT / "downloads/ldf-only-calculator.html").read_text(encoding="utf-8")
    args = [mode, files or {"ldf": LDF}, {"trials": 100, "seed": 123, **options}]
    script = "\n".join(
        [
            (ROOT / "desktop/engine.js").read_text(encoding="utf-8"),
            html.split("/*calc-start*/")[1].split("/*calc-end*/")[0],
            (ROOT / "simulator/inputs.js").read_text(encoding="utf-8"),
            (ROOT / "simulator/simulation.js").read_text(encoding="utf-8"),
            f"const args = {json.dumps(args)};",
            """
try {
  console.log(JSON.stringify(Simulation.run(...args)));
} catch (error) {
  console.log(JSON.stringify({error: error.message}));
}
""",
        ]
    )
    return json.loads(subprocess.check_output([NODE, "-"], input=script, text=True, timeout=15))


def test_seed_replays_draws_and_only_affects_the_simulation():
    options = dict(outside=30_000, trend=0.25, credibility=15)
    result = run(**options)
    assert result["draws"] == run(**options)["draws"]
    other = run(seed=456, **options)
    assert result["draws"] != other["draws"]
    for r in (result, other):
        assert r["model"] == pytest.approx(270_000)
        assert r["plain"] == pytest.approx(200_000)
        assert r["summary"]["adjustmentPct"] == pytest.approx(35)


def test_actual_losses_and_year_labels_do_not_leak_into_simulation():
    raw = run()
    # A known zero is an outcome. A blank is not.
    observed = run(files={"ldf": LDF.replace("2026", "2022").replace("2025", "2021") + "0"})
    assert raw["observed"] is None and observed["observed"] is not None
    assert observed["summary"]["observedYears"] == 1
    assert observed["observed"]["actual"] == 0
    assert observed["observed"]["plainMae"] == pytest.approx(100_000)
    assert observed["observed"]["modelMae"] == pytest.approx(80_000 + 130_000 / 15 * 2.5)
    for key in ("draws", "model", "plain"):
        assert raw[key] == observed[key]


def test_triangle_metrics_from_paired_draws_and_summary_allowlist():
    files = {"account": (ROOT / "examples/account_history.csv").read_text()}
    for key, name in [
        ("incurred", "incurred"),
        ("reported", "reported_counts"),
        ("open", "open_counts"),
        ("exposure", "exposure"),
    ]:
        files[key] = (ROOT / f"examples/book_{name}.csv").read_text()
    result = run("triangle", files)
    assert result["model"] == pytest.approx(2_475_815.64, abs=0.01)
    assert result["plain"] == pytest.approx(2_671_977.26, abs=0.01)
    draws = result["draws"]
    assert len(draws) == 100
    total = sum(d["truth"] for d in draws)
    model = [abs(d["truth"] - d["model"]) for d in draws]
    plain = [abs(d["truth"] - d["plain"]) for d in draws]
    # No year labels, amounts, raw counts, account details or paths belong in this payload.
    assert result["summary"] == {
        "method": "triangle",
        "trials": 100,
        "observedYears": 0,
        "adjustmentPct": pytest.approx(100 * (result["model"] / result["plain"] - 1), abs=0.01),
        "modelErrorPct": pytest.approx(100 * sum(model) / total, abs=0.01),
        "ldfErrorPct": pytest.approx(100 * sum(plain) / total, abs=0.01),
        "simulatedWinsPct": 100
        * sum(m < p for m, p in zip(model, plain, strict=True))
        / len(draws),
    }


def test_fully_developed_losses_have_no_error_and_ties_are_not_wins():
    result = run(files={"ldf": "year,incurred,reported,loss_ldf,count_ldf\n2026,1000,5,1,1"})
    summary = result["summary"]
    assert summary["modelErrorPct"] == summary["ldfErrorPct"] == summary["simulatedWinsPct"] == 0
    assert result["ties"] == len(result["draws"])
    for draw in result["draws"]:
        assert draw["truth"] == pytest.approx(draw["model"])
        assert draw["truth"] == pytest.approx(draw["plain"])


def test_plain_ldf_can_win_even_when_the_adjustment_is_available():
    # With perfect signal and no late reports, plain LDF exactly recovers ultimate.
    files = {"ldf": "year,incurred,reported,loss_ldf,count_ldf\n2026,1000,5,2,1"}
    result = run(files=files, outside=500, signal=1)
    assert result["summary"]["ldfErrorPct"] == 0 < result["summary"]["modelErrorPct"]
    assert result["wins"] == 0


def test_booking_noise_changes_trial_estimates_but_preserves_the_underlying_losses():
    files = {"ldf": "year,incurred,reported,loss_ldf,count_ldf\n2026,1000,5,2,1"}
    options = dict(files=files, outside=500, signal=1, sizeCV=0, accountCV=0)
    clean = run(**options)
    noisy = run(**options, noise=1)
    assert [d["truth"] for d in clean["draws"]] == [d["truth"] for d in noisy["draws"]]
    assert (clean["model"], clean["plain"]) == (noisy["model"], noisy["plain"])
    assert clean["summary"]["ldfErrorPct"] == 0
    assert noisy["summary"]["modelErrorPct"] < noisy["summary"]["ldfErrorPct"]


def test_open_mix_scenario_changes_bookings_only_in_the_trials():
    files = {
        "incurred": "year,12,24\n2024,100,150\n2025,100,",
        "reported": "year,12,24\n2024,10,10\n2025,10,",
        "open": "year,12,24\n2024,5,0\n2025,5,",
        "account": "year,age,incurred,reported,open\n2025,12,75,5,5",
    }
    base = run("triangle", files)
    more_open = run("triangle", files, statusEffect=1)
    assert base["rows"][0]["bookedRatio"] == pytest.approx(2 / 3)
    assert more_open["rows"][0]["bookedRatio"] == pytest.approx(1 / 3)
    assert base["model"] == more_open["model"]
    for original, changed in zip(base["draws"], more_open["draws"], strict=True):
        assert original["truth"] == changed["truth"]
        assert changed["plain"] == pytest.approx(original["plain"] / 2)


@pytest.mark.parametrize(
    "option",
    [
        {"seed": 0},
        {"trials": 99},
        {"trials": 20_001},
        {"sizeCV": -1},
        {"signal": 1.1},
        {"noise": -0.1},
        {"statusEffect": 1.1},
    ],
)
def test_unsupported_simulation_settings_are_rejected(option):
    assert run(**option)["error"]
