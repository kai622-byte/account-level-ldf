"""Describe each switch. Recheck any adverse slope that disqualified status, post hoc."""

import json

import numpy as np
import pandas as pd
from decisions import decision_path
from design import BOOKS, HERE, NAMES
from engine import indices, scenario_path

from ldf.features.study.scoring import slope, slope_magnitude_difference
from ldf.features.study.selection import SIGNIFICANCE, SLOPE_REFERENCE


def slopes(seed, mode, run, chosen, check):
    raw = np.load(scenario_path({"seed": seed, "run": run}), mmap_mode="r")
    for parity, half in enumerate(("selection", "reporting")):
        d = raw[parity::2]
        models = list(dict.fromkeys(["status", chosen, SLOPE_REFERENCE]))
        frames = []
        for m in models:
            frames.append(
                pd.DataFrame(
                    {
                        "estimator": m,
                        "book": np.repeat(np.arange(parity, BOOKS, 2), d.shape[1]),
                        "open_ratio": d[:, :, 1].ravel(),
                        "reported": d[:, :, 0].ravel(),
                        "run": run,
                        "error": d[:, :, indices(mode)][:, :, NAMES[mode].index(m)].ravel(),
                    }
                )
            )
        frame = pd.concat(frames, ignore_index=True)
        for m in models:
            value = slope(frame, m)
            diff = slope_magnitude_difference(frame, m, SLOPE_REFERENCE)
            if half == "selection" and m == "status":
                np.testing.assert_allclose(
                    [diff.value, diff.se], [check["value"], check["se"]], atol=1e-12, rtol=1e-12
                )
            yield dict(
                seed=seed,
                mode=mode,
                scenario=run,
                half=half,
                selected=chosen,
                method=m,
                slope=value.value,
                se=value.se,
                abs_gap_vs_known=diff.value,
                gap_se=diff.se,
            )


if __name__ == "__main__":
    measures = pd.read_csv(HERE / "seeds.csv")
    switches = measures[measures.selected != "status"]
    cols = [
        "seed",
        "mode",
        "selected",
        "qualifiers",
        "status_failures",
        "severity_failures",
        "status_blend_lead_se",
        "reporting_rule",
        "reporting_status-severity",
        "reporting_blend-0.75",
    ]
    switches[cols].to_csv(HERE / "switches.csv", index=False)
    results = []
    for entry in switches.itertuples():
        decision = json.loads(decision_path(entry.seed).read_text())[entry.mode]["decision"]
        for run, stat in decision["checks"]["status"]["slope_other_runs"].items():
            if stat["value"] > SIGNIFICANCE * stat["se"]:
                results.extend(slopes(entry.seed, entry.mode, run, entry.selected, stat))
    if results:
        pd.DataFrame(results).to_csv(HERE / "slope-check.csv", index=False, float_format="%.10g")
