# LDF Lite for a Python workbench

Copy **`ldf_lite.py`** into the application and keep the MIT license notice. This module runs on Python 3.13+ with the standard library. It has no installer, server, file access or network calls. The optional CSV demo handles file input separately.

## Try it

From the extracted example folder, run the following with the workbench's Python interpreter. In the source repository, the demo script is under `tools/`.

```sh
python -S try_lite.py --age 17
python -S try_lite.py
python -S try_lite.py --benchmark
```

The first command looks up a portfolio age without needing an account. The second develops the simulated account at the ages in its CSV. Expect **2,475,815.64** adjusted ultimate and **2,671,977.26** from the portfolio factors. The last command times calibration and scoring separately, excluding CSV reads. The `-S` flag skips site packages.

For your own CSVs, give the script a directory as its first argument. Use the sample names and column order. The three portfolio triangles must have matching labels, with blank cells after the last observation. Omit `book_exposure.csv` if unavailable. For the account, omit the exposure column or leave it blank throughout if needed. Always keep covered years that genuinely had zero claims.

## Embed it

```python
from ldf_lite import AccountYear, PortfolioYear, calibrate, estimate

# Simulated example. Build once for each line, basis and portfolio version.
profile = calibrate(
    (12, 24, 36),
    [
        # year, incurred, reported counts, open counts, optional exposure
        PortfolioYear(2023, (500, 800, 1000), (8, 10, 10), (3, 1, 1), 100),
        PortfolioYear(2024, (500, 800), (8, 10), (5, 3), 100),
        PortfolioYear(2025, (550,), (8,), (4,), 100),
    ],
)

# Reuse the profile for every account. Keep all its years together.
result = estimate(profile, [
    AccountYear(year=2024, age=29, incurred=300, reported=4, open=1, exposure=40),
    AccountYear(year=2025, age=17, incurred=200, reported=3, open=2, exposure=30),
])
print(result.totals.ultimate_loss, result.totals.portfolio_loss)
print(result.mode, result.warnings)
print(profile.at_age(17).loss_factor)       # 17 months to ultimate
print(profile.link_ratios(17, 24))          # loss and count links, 17 to 24
```

A portfolio's **incurred LDFs alone are insufficient**. The adjustment also needs ultimate severity by year, claim reporting patterns and development per open claim. The three cumulative triangles supply these. Use one row per origin, oldest first, with only the observed cells. Calibration expects one fewer observed age for each successive year after the full rows. Changing a triangle, a tail factor, the closed load, late relativity or minimum support requires a fresh profile. Keep the profile and its version together, scoped to the organization and line.

### Connect a loss history

Call `estimate` once per account and line after assembling its annual loss history. Supply one to ten unique years. The calculation uses all years together to estimate unreported claims.

| AccountYear field | Source |
|---|---|
| `year` | Year label in the portfolio. Pass `policy_year=True` to `estimate` if using policy years as an approximation. |
| `age` | Actual whole months from period start to valuation. Keep month 17 as 17. |
| `incurred` | Reported paid plus case reserves, before development or trend. |
| `reported` | All reported claims, including closed claims with no payment. |
| `open` | Open and reopened claims, under the same definition as the portfolio. |
| `exposure` | Optional untrended amount in the portfolio's units. Use one consistent measure for all years. |

For example, this adapter accepts annual cells with decimal money and a nested exposure record. The caller selects the portfolio and matching exposure measure for the line. If a measure is unavailable, leave it out for the whole history.

```python
def adjusted_line(profile, cells, exposure_measure=None):
    history = []
    for cell in cells:
        if None in (cell.age_months, cell.incurred, cell.count, cell.open):
            raise ValueError(f"Incomplete loss history for {cell.year}")
        exposure = None
        if exposure_measure is not None:
            if cell.exposure is None or cell.exposure.measure != exposure_measure:
                raise ValueError(f"Missing or mismatched exposure for {cell.year}")
            exposure = float(cell.exposure.amount)
        history.append(AccountYear(
            year=cell.year, age=cell.age_months, incurred=float(cell.incurred),
            reported=cell.count, open=cell.open, exposure=exposure,
        ))
    return estimate(profile, history, policy_year=True)
```

Use matching loss, expense, deductible and limit bases. Treat missing periods, valuations, amounts or claim statuses as unavailable. Filling gaps with zeros changes the estimate. Pass plain Python numbers, converting decimal amounts to floats for this calculation. For a decimal money field, convert back at the output boundary with `Decimal(str(value)).quantize(Decimal("0.01"))`.

Show `result.totals.ultimate_loss` beside the **untrended** portfolio benchmark `result.totals.portfolio_loss`. Keep the workbench's ordinary development calculation available. If a trended view is required, apply that year's trend once to the adjusted ultimate. The adjustment already includes development.

Each result row gives the two ultimates, the open, closed and unreported loss components, counts and factors. A factor with no positive denominator is `None`. Total factors divide the sums. Negative development is retained, with a zero floor on each final loss. Display `result.warnings` and catch `ValueError` as an unavailable estimate with a reason.

## The calculation

For each year, let **F** be the portfolio share of claims reported at that age and **P** the expected ultimate claims from portfolio frequency times account exposure. With exposure the credibility constant **K** defaults to 10. If either source lacks exposure, use **P = 1** for each year and **K = 0**.

```text
account scale = (sum(reported counts) + K) / (sum(P × F) + K)
unreported count = account scale × P × (1 − F)
ultimate loss = max(0, incurred + severity × (
    d × open + c × closed + r × unreported count
))
```

Here **d** is the calibrated development per open claim, **c** the closed-claim load and **r** the late-report severity multiplier. Zero expected reports with zero K in exposure mode is undefined and raises an error.

For an age between two columns, split the loss and count links using a constant compounded monthly rate. At month 17 the 12-to-24 link contributes its last 7/12 power to the remaining factor. Interpolate signed **d** linearly with weight 5/12 on month 24. The portfolio's severity stays tied to the year. Ages below the first column are rejected. Older ages use the last column and tail. `estimate` flags both interpolation and use of the last column beyond its age.

This is a modeling assumption between observations. The agreement tests measure reproduction of the calculator. They cannot establish how accurately it predicts future losses. Review the underlying account when one claim dominates, reserves tend to run off, or closure practices differ from the portfolio. The example portfolio is simulated.
