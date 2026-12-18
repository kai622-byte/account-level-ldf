# `account-level-ldf` for a Python workbench

Copy **`account_level_ldf.py`** into the application and keep the MIT license notice. This module runs on Python 3.10+ with the standard library. It has no installer, server, file access or network calls. The optional CSV demo handles file input separately.

## Try it

From the extracted example folder, run the following with the workbench's Python interpreter. In the source repository, the demo script is under `tools/`.

```sh
python -S try_example.py --age 17
python -S try_example.py
python -S try_example.py --benchmark
```

The first command looks up a portfolio age without needing an account. The second develops the simulated account at the ages in its CSV. Expect **2,475,815.64** adjusted ultimate and **2,671,977.26** from the portfolio factors. The last command times calibration and scoring separately, excluding CSV reads. The `-S` flag skips site packages.

For your own CSVs, give the script a directory as its first argument. Use the sample names and column order. The three portfolio triangles must have matching labels, with blank cells after the last observation. Omit `book_exposure.csv` if unavailable. Account CSVs can omit either or both trailing columns, `exposure` and `case_reserve`. Always keep covered years that genuinely had zero claims.

## Embed it

```python
from account_level_ldf import AccountYear, PortfolioYear, calibrate, estimate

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

A portfolio's **incurred LDFs alone are insufficient**. The adjustment also needs ultimate severity by year, claim reporting patterns and development per open claim. Supply cumulative incurred losses, cumulative reported counts and open counts at each valuation. Use one row per origin, oldest first, with only the observed cells. Calibration expects one fewer observed age for each successive year after the full rows. Refit after changing any input or assumption. Keep the profile and its version together, scoped to the organization and line.

### Connect a loss history

Call `estimate` once per account and line after assembling its annual loss history. Five years is typical. Supply one to ten unique years. The calculation uses all years together to estimate unreported claims.

| AccountYear field | Source |
|---|---|
| `year` | Year label in the portfolio. Pass `policy_year=True` to `estimate` if using policy years as an approximation. |
| `age` | Actual whole months from period start to valuation. Keep month 17 as 17. |
| `incurred` | Reported paid plus case reserves, before development or trend. |
| `reported` | All reported claims, including closed claims with no payment. |
| `open` | Open and reopened claims, under the same definition as the portfolio. |
| `exposure` | Optional untrended amount in the portfolio's units. Use one consistent measure for all years. |
| `case_reserve` | Optional outstanding balance on reported open claims at valuation. It is already included in incurred loss. Leave unknown balances blank. |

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

Each result row gives the two ultimates, the open, closed and unreported loss components, development allocated by incurred, counts and factors. A factor with no positive denominator is `None`. Total factors divide the sums. Negative development is retained, with a zero floor on each final loss. Display `result.warnings` and catch `ValueError` as an unavailable estimate with a reason.

## Few open claims

**When a portfolio update shows few open claims at 120 months (10 years) or later, use the affected account factors with caution.** A handful of open claims may still hold substantial risk. Review those files, test alternative incurred and reported-count tails, and compare the portfolio LDF. A tail of 1.000 assumes no further net development. It gives no assurance that a particular open claim is adequately reserved.

Support is the portfolio open count at one development age, across all observed origins. It is independent of the number of account years supplied. For example, a five-year history can include an older claim year. The ten-year caution flags portfolio ages with fewer than ten opens, or fewer than `minimum_support` if set higher. It also covers an older account age that relies on a sparse earlier endpoint. Portfolio warnings accompany every estimate, so check which ages the account actually uses.

- **First observed age.** Below `minimum_support` (default 10), the direct estimate stays unchanged. The warning shows the count, the minimum and the absence of an earlier age to pool with. With zero opens the remaining balance is unallocated at this age.
- **Later ages.** With enough open claims the direct fit stays unchanged. Below the minimum, `sparse_method="same_age"` splits the remaining development between open claims and positive incurred at that age. This avoids importing earlier development into a mature year. With zero opens, the entire balance goes to positive incurred. Even a year with no open claims can receive this component.
- **Audit.** Check `profile.by_age[age].support`, `.open_development`, `.incurred_rate` and `.residual`. The account amounts are `row.open_development` and `row.incurred_development`. With `sparse_method="pooled"` the original study's backward pooling remains available for reproducing older calculations.

For the 36-month column in the example above, there is one open portfolio claim, 1,000 incurred and no further development under the default assumptions. For 100 incurred and one claim still open, the former method projected 176.44. The revised estimate is 100.00. With an incurred tail of 1.05, 50 remains in the portfolio. The open claim receives 10% of that amount, or 5.00, and the account receives 100/1,000 of the remaining 45.00. The account estimate becomes 109.50 against the portfolio estimate of 105.00.

The linear weights and configurable ten-claim threshold are modeling choices introduced after the original study. Ten open claims alone cannot establish statistical credibility. Validate the weights and signed errors on independent experience for the intended line and use. See [ASOP 25, section 3.2](https://www.actuarialstandardsboard.org/asops/credibility-procedures/) on procedure selection and [ASOP 43, sections 3.6–3.7](https://www.actuarialstandardsboard.org/asops/propertycasualty-unpaid-claim-estimates/) on assumptions and reasonableness.

### What changed in a simulation

In the source repository, run `uv run python tools/check_sparse_ages.py`. This separate stress test uses the baseline S0 claim process and seed 20261218. Each of 100 calibration portfolios contains 30 simulated accounts. Each fit scores 100 separate accounts with exposure and ten expected claims per year. Each five-year history uses the latest five years of the corresponding ten-year history. All 100 portfolios had fewer than ten claims open at 120 months.

**Mean absolute error in dollars with both tails set to 1.000**

| History | Cases | Original pooling | Same age | Portfolio LDF |
|---|---:|---:|---:|---:|
| Five-year total | 10,000 | 109,526 | 109,526 | 124,773 |
| Ten-year total | 10,000 | 116,247 | 115,994 | 131,377 |
| Only the 120-month year, when the account still had an open claim | 496 | 29,166 | 23,171 | 23,171 |

The five-year estimates matched because the younger ages had sufficient portfolio support in this run. The ten-year mean absolute error fell by $253. Resampling whole portfolios 5,000 times gave a paired 95% bootstrap interval for the reduction of $53 to $507.

**Check for bias as well.** The 496 open account years at 120 months averaged $6,287 below the simulated outcome under the new rule, versus $37 below under pooling. Across all ten-year totals, the average shortfall increased from $6,257 to $6,895. A separate simulated sample of 2,000 accounts supplied an incurred tail of 1.002701 and a count tail of 1.000374 for a sensitivity test. The new rule's average shortfall then fell to $147 for ten-year totals but remained $4,036 for those 496 open years. These simulated tail values apply only to this exercise. Review material open claims individually before relying on a mature account factor.

## Reserve adequacy in UW Workbench

Keep the default **zero** for a neutral estimate. If account evidence indicates a carrier or third-party administrator (TPA) books less than the portfolio normally would at the same age, enter a positive correction for that difference. Use a negative correction for redundant reserves. The base estimate already includes ordinary development on open claims. Adding the full expected future cost again would double count that development.

Pass the setting for this account when calling `estimate`. Reuse the same calibrated profile. This example uses the `profile` from the embedding example above.

```python
from account_level_ldf import ReserveAdjustment

history = [
    AccountYear(2024, 29, 300, 4, 1, exposure=40, case_reserve=80),
    AccountYear(2025, 17, 200, 3, 2, exposure=30, case_reserve=100),
]
setting = ReserveAdjustment(percent=20, through_age=24)
result = estimate(profile, history, reserve_adjustment=setting)
t = result.totals
print(t.base_ultimate_loss, t.reserve_impact, t.ultimate_loss, t.portfolio_loss)
assert t.reserve_impact == 20  # 20% of 100. The 29-month year is outside the cutoff.
```

- **Percentage of booked reserves.** Enter `percent=20` to add 20 per 100 booked. The denominator matters. A balance of 80 that should be 100 relative to the portfolio requires a **25% uplift**. A known zero balance yields zero in percentage mode.
- **Amount per open claim.** For a split that is unavailable, or cases awaiting initial authority, `ReserveAdjustment(per_open=500, through_age=24)` adds 500 currency units for each eligible open claim. Choose one basis. A negative per-claim adjustment requires booked balances and cannot release more than is outstanding.
- **Age limit.** The limit includes the specified valuation month. Omit `through_age` to include all ages. Closed years have zero adjustment. Keep the scope to years with the same reserving practice.
- **Inputs.** For a nonzero percentage or any reduction, supply `case_reserve` on each eligible year. The balance must be nonnegative and no greater than incurred on this loss basis. A year with zero open claims can have a blank or zero balance. When paid is available on the same basis, outstanding equals reported incurred less paid.
- **Audit.** Keep the assumption, supporting reason and valuation date alongside the result. The signed `reserve_adjustment` is applied before the annual zero floor. `reserve_impact` is the change after flooring. The booked incurred denominator, claim counts, unreported loss and portfolio comparison stay fixed. The optional correction reflects underwriting judgment and was outside the original simulation study.

Try the CSV example with `python -S try_example.py --reserve-percent 20 --reserve-through-age 24`. Its two eligible years hold 97,740.81 in case reserves. The base ultimate of 2,475,815.64 increases by 19,548.16 to 2,495,363.80. For the alternative basis use `--reserve-per-open 500` in place of `--reserve-percent 20`. The separate `--age` command only looks up portfolio factors.

## The calculation

For each year, let **F** be the portfolio share of claims reported at that age and **P** the expected ultimate claims from portfolio frequency times account exposure. With exposure the credibility constant **K** defaults to 10. If either source lacks exposure, use **P = 1** for each year and **K = 0**.

```text
account scale = (sum(reported counts) + K) / (sum(P × F) + K)
unreported count = account scale × P × (1 − F)
ultimate loss = max(0, incurred + b × max(incurred, 0) + reserve adjustment + severity × (
    d × open + c × closed + r × unreported count
))
```

Here **d** is the calibrated development per open claim in units of severity, **b** is the rate on positive incurred, **c** the closed-claim load and **r** the late-report severity multiplier. Zero expected reports with zero K in exposure mode is undefined and raises an error.

For each later age with low support, start with **R**, the sum of projected ultimate losses less incurred across its observed origins, after deducting the modeled cost of closed and unreported claims. Let **D** be the sum of each origin's severity times its open claim count and **T** the sum of positive incurred. For positive bases and a positive minimum, use

```text
Z = min(1, portfolio open claims / minimum_support)
d = Z × R / D
b = (1 − Z) × R / T
d × D + b × T = R
```

The last identity reconciles the portfolio column before account-specific adjustments and floors. It holds for negative balances too. If only one base is positive, it takes the full balance. If neither is positive, the calculator warns and leaves the balance unallocated. Setting the minimum to zero retains direct fits for positive support. The unreported-count credibility constant **K** and manual reserve adjustment remain independent.

## Interpolation between ages

By default, for an age between two columns, split the loss and count links using a constant compounded monthly rate. At month 17 the 12-to-24 link contributes its last 7/12 power to the remaining factor. Interpolate signed **d** and **b** linearly with weight 5/12 on month 24. The portfolio's severity stays tied to the year. Ages below the first column are rejected. Older ages use the last column and tail. `estimate` flags both interpolation and use of the last column beyond its age.

### Optional Weibull blend

Pass `weibull_weight` to `calibrate` as a number from 0 to 1. The default `0` keeps compounded interpolation. A weight of `1` requests two-point Weibull interpolation. For example, `profile = calibrate(ages, years, weibull_weight=0.75)` gives the Weibull projection 75% of the weight. To try the same setting in the CSV demo, run `python -S try_example.py --age 17 --weibull-weight 0.75`.

For an intermediate weight, `estimate` projects the entire history twice. Each projection estimates its own pooled unreported count and applies reserve adjustments and annual zero floors. Each year's projected amounts and counts are then weighted and summed. A row's `floored` flag is true if either projection needed the floor. The warnings identify the affected projection. Even a year at an observed age can share a change in the pooled count estimate when another year is between ages.

`profile.at_age` returns the weighted loss and reported-count factors for that age. `profile.link_ratios` uses ratios of these factors. The account calculation pools each method separately, so using a weighted factor directly in the pooling formula can give a different answer.

For each factor **F**, the Weibull method interpolates `log(-log(1 - 1/F))` linearly against log age. This requires positive ages and a decreasing pair of factors strictly above 1. Other valid pairs retain compounded interpolation, independently for losses and counts. Open-claim development stays linear. Observed age factors and selected tails are unchanged.

The weight is independent of the credibility constant **K**. The example illustrates the API. A blend stays between the two estimates and cannot remove a shared downward bias. Check your tail selections and compare signed and absolute errors on mature accounts before choosing a weight.

This is a modeling assumption between observations. The agreement tests measure reproduction of the calculator. They cannot establish how accurately it predicts future losses. Review the underlying account when one claim dominates, reserves tend to run off, or closure practices differ from the portfolio. The example portfolio is simulated.
