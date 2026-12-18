"""Summarize validation without refitting any rule on the evaluation accounts."""

import json

import numpy as np
import pandas as pd

from ldf.features.study import MONEY_UNIT

from .fit import CURRENT, GROUPS
from .simulate import DEVELOPMENT, HOLDOUT, OUT, REPLICATES, RUNS, SEED
from .validate import METHODS, VIEWS


def read_surfaces(splits, source):
    parts = []
    for split in splits:
        with np.load(OUT / f"{split}-{source}-surface.npz") as table:
            parts.append({key: table[key] for key in table.files})
    return {
        key: np.concatenate([part[key] for part in parts])
        if key in ("scores", "counts")
        else sum(part[key] for part in parts)
        for key in parts[0]
    }


def resample(splits, draws=3000):
    # A block includes one book from every scenario and size, all its accounts,
    # both triangle lengths, and all ages. Condition on each split's pilot tails.
    rng = np.random.default_rng(SEED + 1)
    counts = rng.multinomial(REPLICATES, np.full(REPLICATES, 1 / REPLICATES), (draws, splits))
    return counts.reshape(draws, -1).astype(float)


def contrast(control, candidate, w):
    delta = (candidate.sum() / control.sum() - 1) * 100
    boot = ((w @ candidate) / (w @ control) - 1) * 100
    lo, hi = np.quantile(boot, [0.025, 0.975])
    return dict(mse_change_pct=delta, low_pct=lo, high_pct=hi)


def stats(values, count):
    return dict(
        nrmse_pct=100 * np.sqrt(values[0] / count),
        mae_usd=values[1] * MONEY_UNIT / count,
        bias_usd=values[2] * MONEY_UNIT / count,
    )


def annual(fit, test, source, w, choices):
    rows, curves = [], []
    for g, group in enumerate(("all", *GROUPS)):
        key = slice(None) if not g else slice(g - 1, g)
        for k, current in enumerate(CURRENT):
            train = fit["scores"][:, key, k].sum(axis=(0, 1))
            paired = test["scores"][:, key, k].sum(axis=1)
            count = test["counts"][:, key, k].sum()
            if not count:
                continue
            totals = paired.sum(axis=0)
            selected = choices["by_position"][g - 1][k] if g else choices["monotone"][k]
            # Test argmins are diagnostics only. All reported gains use trained weights.
            split_min = paired[:, 0].reshape(-1, REPLICATES, 101).sum(axis=1).argmin(axis=1)
            entry = dict(
                tails=source,
                position=group,
                support=k + 1,
                account_years=count,
                current=current,
                fit=selected,
                unconstrained_fit=train[0].argmin(),
                fit_mae=train[1].argmin(),
                test_min=totals[0].argmin(),
                repeat_minima="/".join(map(str, split_min)),
                **contrast(paired[:, 0, current], paired[:, 0, selected], w),
                **stats(totals[:, selected], count),
            )
            entry.update({"current_" + n: v for n, v in stats(totals[:, current], count).items()})
            if k == 1:
                sim_min = (w @ paired[:, 0]).argmin(axis=1)
                entry["test_min_low"], entry["test_min_high"] = np.quantile(
                    sim_min, [0.025, 0.975], method="nearest"
                )
                for z in range(101):
                    curves.append(
                        dict(
                            tails=source,
                            position=group,
                            weight_pct=z,
                            fit_mse_change_pct=(train[0, z] / train[0, current] - 1) * 100,
                            test_mse_change_pct=(totals[0, z] / totals[0, current] - 1) * 100,
                            **stats(totals[:, z], count),
                        )
                    )
            rows.append(entry)
    return rows, curves


def scenarios(fit, test, source):
    rows = []
    for j, run in enumerate(RUNS):
        train = fit["by_run"][j, :, 1, 0].sum(axis=0)
        actual = test["by_run"][j, :, 1, 0].sum(axis=0)
        n = test["by_run_n"][j, :, 1].sum()
        combined = test["by_run"][:, :, 1, 0].sum(axis=(0, 1))
        rows.append(
            dict(
                tails=source,
                scenario=run,
                account_years=n,
                fit=train.argmin(),
                test_min=actual.argmin(),
                test_min_omitting_scenario=(combined - actual).argmin(),
            )
        )
    return rows


def schedule_scores(test, source, choices, w):
    """Compare the same locked rule over all ages, including the two-claim subset."""
    rows = []
    for label, subset in (("1-9", slice(None)), ("2", slice(1, 2))):
        schedules = {
            "current": np.tile(CURRENT, (3, 1)),
            "monotone": np.tile(choices["monotone"], (3, 1)),
            "by_position": np.array(choices["by_position"]),
        }
        count = test["counts"][:, :, subset].sum()
        for name, table in schedules.items():
            values = np.take_along_axis(test["scores"], table[None, :, :, None, None], axis=-1)
            paired = values[:, :, subset, :, 0].sum(axis=(1, 2))
            if name == "current":
                reference = paired[:, 0]
            rows.append(
                dict(
                    tails=source,
                    support=label,
                    rule=name,
                    account_years=count,
                    **stats(paired.sum(axis=0), count),
                    **contrast(reference, paired[:, 0], w),
                )
            )
    return rows


def account_scores(source, w):
    runs = [np.load(OUT / f"{s}-{source}-totals.npy") for s in HOLDOUT]
    data = np.concatenate(runs)
    rows = []
    for i, name in enumerate(VIEWS):
        for j, rule in enumerate(METHODS):
            sample = data[:, i, j]
            total = sample.sum(axis=0)
            rows.append(
                dict(
                    tails=source,
                    history=name,
                    rule=rule,
                    observations=int(total[-1]),
                    **stats(total, total[-1]),
                    **contrast(data[:, i, 0, 0], sample[:, 0], w),
                )
            )
    return rows


def main():
    w = resample(len(HOLDOUT))
    reports = {
        "support": [],
        "two-claim-curves": [],
        "scenarios": [],
        "accounts": [],
        "schedules": [],
    }
    for source, choices in json.loads((OUT / "locked.json").read_text()).items():
        fit = read_surfaces(DEVELOPMENT, source)
        test = read_surfaces(HOLDOUT, source)
        rows, curves = annual(fit, test, source, w, choices)
        reports["support"].extend(rows)
        reports["two-claim-curves"].extend(curves)
        reports["scenarios"].extend(scenarios(fit, test, source))
        reports["schedules"].extend(schedule_scores(test, source, choices, w))
        reports["accounts"].extend(account_scores(source, w))
    for name, table in reports.items():
        pd.DataFrame(table).to_csv(OUT / f"{name}.csv", index=False, float_format="%.9g")


if __name__ == "__main__":
    main()
