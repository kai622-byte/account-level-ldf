"""Recompute summaries from the per-seed decisions and cell mean squared errors."""

import json
from collections import Counter

import numpy as np
import pandas as pd
from decisions import decision_path
from design import FIXED, HERE, MODES, NAMES, QUALIFYING, SEEDS
from scipy.stats import norm, t

from ldf.features.simulator import CELL_BANDS
from ldf.features.study.selection import CANDIDATES, TIE_MARGIN, TIE_ORDER


def wilson(k, n):
    z = norm.ppf(0.975)
    p = k / n
    center = p + z * z / (2 * n)
    width = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return np.clip(100 * np.array([center - width, center + width]) / (1 + z * z / n), 0, 100)


def transform(ratios):
    return 100 * np.expm1(ratios)


def inference(delta):
    # delta is one paired log ratio per independent replication, on held-out portfolios.
    delta = np.asarray(delta)
    mean = delta.mean()
    half = t.ppf(0.975, len(delta) - 1) * np.std(delta, ddof=1) / np.sqrt(len(delta))
    return dict(
        delta_pct=transform(mean),
        low_pct=transform(mean - half),
        high_pct=transform(mean + half),
        inverse_pct=transform(-mean),
        inverse_low_pct=transform(-mean - half),
        inverse_high_pct=transform(-mean + half),
        better=int((delta < -1e-12).sum()),
        tied=int((abs(delta) <= 1e-12).sum()),
        worse=int((delta > 1e-12).sum()),
        median_pct=np.median(transform(delta)),
        min_pct=transform(delta.min()),
        max_pct=transform(delta.max()),
    )


def minimizers(score):
    return [m for m, v in score.items() if v - min(score.values()) < 1e-12]


def unpack(seed, mode, doc):
    assert (
        doc["seed"] == seed
        and tuple(doc["runs"]) == QUALIFYING
        and tuple(doc["bands"]) == CELL_BANDS
    )
    data = doc[mode]
    decision = data["decision"]
    names = NAMES[mode]
    all_names = names + (FIXED,)
    assert tuple(data["methods"]) == all_names
    ratios = {}
    scores = {}
    best = {}
    for half in ("selection", "reporting"):
        arr = np.array(data["cells"][half])
        assert arr.shape == (len(QUALIFYING), len(CELL_BANDS), len(all_names))
        assert (arr > 0).all() and np.isfinite(arr).all()
        log = np.log(arr / arr[:, :, [0]])
        ratios[half] = log
        scores[half] = dict(zip(all_names, log.mean(axis=(0, 1)), strict=True))
        best[half] = minimizers({m: scores[half][m] for m in names})
    chosen = decision["applied"]
    quals = [c for c in CANDIDATES if not decision["checks"][c]["failures"]]
    assert quals == decision["qualifiers"]
    qs = scores["selection"]
    if quals:
        tie = [m for m in quals if qs[m] - min(qs[q] for q in quals) <= TIE_MARGIN]
        assert tie == decision["tie_set"] and chosen == next(m for m in TIE_ORDER if m in tie)
    else:
        assert chosen == min((m for m in names if m not in CANDIDATES), key=qs.get)
    status = decision["checks"]["status"]
    blend = status["against_benchmarks"]["blend-0.75"]
    entry = dict(
        seed=seed,
        mode=mode,
        selected=chosen,
        qualifiers="|".join(quals),
        tie_set="|".join(decision["tie_set"]),
        selection_lowest="|".join(best["selection"]),
        reporting_lowest="|".join(best["reporting"]),
        status_blend_lead_se=-blend["value"] / blend["se"],
        status_failures=" | ".join(status["failures"]),
        severity_failures=" | ".join(decision["checks"]["status-severity"]["failures"]),
    )
    for m in all_names:
        entry["selection_" + m] = transform(qs[m])
        entry["reporting_" + m] = transform(scores["reporting"][m])
    rs = scores["reporting"]
    entry["reporting_rule"] = transform(rs[chosen])
    entry["status_cost_vs_rule"] = transform(-rs[chosen])
    entry["status_cost_vs_lowest"] = transform(-rs[best["reporting"][0]])
    entry["rule_cost_vs_lowest"] = transform(rs[chosen] - rs[best["reporting"][0]])
    arr = np.array(data["cells"]["reporting"])
    # Include two selection policies and an infeasible hindsight reference for comparison.
    report = ratios["reporting"]
    augmented = np.concatenate(
        [
            report,
            report[
                :, :, [names.index(m) for m in (chosen, best["selection"][0], best["reporting"][0])]
            ],
        ],
        axis=2,
    )
    return entry, decision, best, augmented, arr


def summarize():
    docs = {s: json.loads(decision_path(s).read_text()) for s in SEEDS}
    entries, frequencies, performance, details, pairs = [], [], [], [], []
    for mode in MODES:
        items = [unpack(seed, mode, data) for seed, data in docs.items()]
        entries.extend(z[0] for z in items)
        names = NAMES[mode]
        choices = names + (FIXED, "rule", "lowest-on-selection", "hindsight")
        winners = Counter(z[1]["applied"] for z in items)
        for name in names:
            selected = winners[name]
            lo, hi = wilson(selected, len(items))
            frequencies.append(
                dict(
                    mode=mode,
                    method=name,
                    selected=selected,
                    selected_pct=100 * selected / len(items),
                    low_pct=lo,
                    high_pct=hi,
                    qualified=sum(name in z[1]["qualifiers"] for z in items)
                    if name in CANDIDATES
                    else None,
                    selection_lowest_or_tied=sum(name in z[2]["selection"] for z in items),
                    reporting_lowest_or_tied=sum(name in z[2]["reporting"] for z in items),
                )
            )
        x = np.stack([z[3] for z in items])
        scores = x.mean(axis=(1, 2))
        pooled = np.stack([z[4] for z in items]).mean(axis=0)
        for j, method in enumerate(choices):
            stat = inference(scores[:, j])
            pooled_delta = (
                transform(np.log(pooled[:, :, j] / pooled[:, :, 0]).mean())
                if j < pooled.shape[2]
                else None
            )
            performance.append(dict(mode=mode, method=method, **stat, pooled_pct=pooled_delta))
            for i, base in enumerate(choices):
                pairs.append(
                    dict(
                        mode=mode,
                        method=method,
                        reference=base,
                        **inference(scores[:, j] - scores[:, i]),
                    )
                )
            for axis, labels, values in [
                ("scenario", QUALIFYING, x[:, :, :, j].mean(axis=2)),
                ("band", CELL_BANDS, x[:, :, :, j].mean(axis=1)),
            ]:
                for k, label in enumerate(labels):
                    details.append(
                        dict(
                            mode=mode,
                            group=axis,
                            label=label,
                            method=method,
                            **inference(values[:, k]),
                        )
                    )
    for filename, rows in [
        ("seeds", entries),
        ("selection", frequencies),
        ("heldout", performance),
        ("groups", details),
        ("pairwise", pairs),
    ]:
        pd.DataFrame(rows).to_csv(HERE / f"{filename}.csv", index=False, float_format="%.10g")
    print("Summarized", len(SEEDS), "independent seeds in", len(MODES), "modes")


if __name__ == "__main__":
    summarize()
