"""Run with the project interpreter from the repository root."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scenarios import LABELS, NAMES, OUT, ROOT, N, pilot, simulate

sys.path.insert(0, str(ROOT / "tools"))
from try_example import AccountYear, ReserveAdjustment, calibrate, estimate, load_portfolio  # noqa: E402

OPTIONS = {
    "base": ReserveAdjustment(),
    "plus20_24": ReserveAdjustment(percent=20, through_age=24),
    "minus20_24": ReserveAdjustment(percent=-20, through_age=24),
    "plus20_all": ReserveAdjustment(percent=20),
    "minus20_all": ReserveAdjustment(percent=-20),
}
ALL = ["portfolio", *OPTIONS]


def scenario(index):
    name = NAMES[index]
    profile = calibrate(*load_portfolio(ROOT / "examples"))
    inc, n, o, true, res = simulate(index)
    assert ((res >= 0) & (res <= inc)).all() and np.all(res[o == 0] == 0)
    ref = OUT.parent / "ldf-four-scenarios" / f"{name}.csv"
    before = (
        pd.read_csv(ref).set_index(["youngest_month", "exposure", "account"]).sort_index()
        if ref.exists()
        else None
    )
    summary = []
    max_gap = 0
    with (
        (OUT / f"{name}.csv").open("w", newline="") as dest,
        (OUT / f"{name}-inputs.csv").open("w", newline="") as raw,
    ):
        w = csv.writer(dest)
        x = csv.writer(raw)
        x.writerow(
            [
                "account",
                "youngest_month",
                "year",
                "age",
                "incurred",
                "reported",
                "open",
                "case_reserve",
                "ultimate_truth",
            ]
        )
        w.writerow(
            [
                "account",
                "month",
                "exposure",
                "final",
                *ALL,
                "newest_final",
                *[m + "_newest" for m in ALL],
            ]
        )
        for m in range(12, 25):
            a = m - 12
            for use in (True, False):
                totals = np.zeros((N, 2, len(ALL)))
                for i in range(N):
                    rows = [
                        AccountYear(
                            2021 + y,
                            m + 48 - 12 * y,
                            float(inc[i, a, y]),
                            int(n[i, a, y]),
                            int(o[i, a, y]),
                            200.0 if use else None,
                            float(res[i, a, y]),
                        )
                        for y in range(5)
                    ]
                    if use:
                        x.writerows(
                            [
                                [
                                    i + 1,
                                    m,
                                    r.year,
                                    r.age,
                                    r.incurred,
                                    r.reported,
                                    r.open,
                                    r.case_reserve,
                                    true[i, j],
                                ]
                                for j, r in enumerate(rows)
                            ]
                        )
                    results = [
                        estimate(profile, rows, reserve_adjustment=cfg) for cfg in OPTIONS.values()
                    ]
                    base = results[0]
                    for r, cfg in zip(results[1:], list(OPTIONS.values())[1:], strict=True):
                        assert (
                            r.totals.portfolio_loss == base.totals.portfolio_loss
                            and r.totals.ultimate_count == base.totals.ultimate_count
                        )
                        for raw_row, old, new in zip(rows, base.rows, r.rows, strict=True):
                            expected = (
                                raw_row.case_reserve * cfg.percent / 100
                                if cfg.through_age is None or raw_row.age <= cfg.through_age
                                else 0.0
                            )
                            assert abs(new.ultimate_loss - old.ultimate_loss - expected) < 1e-7
                    totals[i, 0] = [
                        base.totals.portfolio_loss,
                        *[z.totals.ultimate_loss for z in results],
                    ]
                    totals[i, 1] = [
                        base.rows[-1].portfolio_loss,
                        *[z.rows[-1].ultimate_loss for z in results],
                    ]
                    w.writerow(
                        [
                            i + 1,
                            m,
                            int(use),
                            true[i].sum(),
                            *totals[i, 0],
                            true[i, -1],
                            *totals[i, 1],
                        ]
                    )
                if before is not None:
                    b = before.loc[m, use, :].sort_index()
                    for old, new in [
                        (b.lite, totals[:, 0, 1]),
                        (b.lite_newest, totals[:, 1, 1]),
                        (b.portfolio_factor_estimate, totals[:, 0, 0]),
                        (b.simulated_final, true.sum(axis=1)),
                        (b.newest_final, true[:, -1]),
                    ]:
                        gap = float(abs(old.to_numpy() - new).max())
                        max_gap = max(max_gap, gap)
                        assert gap < 1e-7 and (old.to_numpy().round(2) == new.round(2)).all()
                for j, scope in enumerate(["five_year_total", "youngest_year"]):
                    truth = true.sum(axis=1) if j == 0 else true[:, -1]
                    baseline = totals[:, j, 1]
                    for k, method in enumerate(ALL):
                        values = totals[:, j, k]
                        error = values - truth
                        abs_err = abs(error)
                        cmp = abs_err.round(2) - abs(baseline - truth).round(2)
                        rel = 100 * abs_err[truth > 0] / truth[truth > 0]
                        ref_mae = abs(baseline - truth).mean()
                        summary.append(
                            dict(
                                scenario=name,
                                description=LABELS[index],
                                youngest_month=m,
                                exposure=use,
                                scope=scope,
                                method=method,
                                accounts=N,
                                final_mean=truth.mean(),
                                estimate_mean=values.mean(),
                                change_from_base=(values - baseline).mean(),
                                bias_pct=100 * error.sum() / truth.sum(),
                                mae=abs_err.mean(),
                                rmse=np.sqrt(np.mean(error**2)),
                                median_ape_pct=np.median(rel),
                                within10_pct=100 * np.mean(rel <= 10),
                                mae_improvement_pct=100 * (1 - abs_err.mean() / ref_mae),
                                closer=int((cmp < 0).sum()),
                                tied=int((cmp == 0).sum()),
                                worse=int((cmp > 0).sum()),
                            )
                        )
    print(
        name,
        "neutral/control comparison with previous study",
        "max gap " + str(max_gap) if before is not None else "not available",
        flush=True,
    )
    return summary


if __name__ == "__main__":
    pilot()
    with ProcessPoolExecutor(4) as pool:
        out = pd.DataFrame([r for block in pool.map(scenario, range(4)) for r in block])
    out.to_csv(OUT / "results.csv", index=False, float_format="%.9f")
    selected = out[(out.youngest_month == 17) & out.exposure & (out.scope == "five_year_total")]
    selected.to_csv(OUT / "month-17.csv", index=False, float_format="%.8f")
    print(
        selected[
            [
                "scenario",
                "method",
                "mae",
                "mae_improvement_pct",
                "bias_pct",
                "closer",
                "tied",
                "worse",
            ]
        ]
        .round(3)
        .to_string(index=False)
    )
