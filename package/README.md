# account-level-ldf

Estimate ultimate losses for one account and compare them with reported incurred losses multiplied by the loss development factor (LDF). Both calculators use the Python standard library and run offline on Python 3.10+.

```sh
python -m pip install --upgrade account-level-ldf
```

- **Have industry loss and reported-count LDFs?** Use the [LDF-only calculator](#ldf-only-calculator), new in 0.2.0.
- **Have incurred, reported-count and open-count triangles?** Use the [portfolio calculator](#portfolio-calculator). Its Python API is unchanged.

## LDF-only calculator

Open the included HTML calculator in your default browser. It starts with sample figures and supports pasting from a spreadsheet and downloading results as CSV.

```sh
python -m account_level_ldf
```

Use `python -m account_level_ldf --path` to locate the HTML file if you want to copy it to another computer. The file works on its own without Python.

For the same calculation in Python, pass all accident years together. Use paid losses plus case reserves for incurred, and count all reported claims, open and closed. Both factors develop from the year's current age to ultimate.

```python
from account_level_ldf import ldf_only

result = ldf_only.estimate(
    [
        ldf_only.Year(2025, incurred=180_000, reported=11, loss_ldf=1.25, count_ldf=1.05),
        ldf_only.Year(2026, incurred=120_000, reported=10, loss_ldf=1.60, count_ldf=1.18),
    ],
    outside_severity=25_000,
    severity_trend=0.03,
)
print(f"Ultimate loss {result.ultimate_loss:,.2f}")
print(f"LDF alone     {result.ldf_ultimate:,.2f}")
for warning in result.warnings:
    print(warning)
```

```text
Ultimate loss 460,378.56
LDF alone     417,000.00
```

The calculator estimates ultimate claims as reported claims times the count LDF. For each year it adds `ultimate claims × severity × (1 − 1 / loss LDF)` to incurred losses and floors the result at zero. See `result.years` for the annual estimates.

- Give `outside_severity` at the latest accident year's level. The annual trend (`0.03` for 3%) restates it for earlier years. Match limits and claim definitions across sources.
- The account's severity receives weight `D / (D + credibility)`, where `D` sums ultimate claims divided by the loss LDF across years. The default `credibility=100` is a starting assumption. Raising it puts more weight on the outside estimate.
- Omit `outside_severity` to use the account alone. With one year this gives the plain LDF estimate. A year with no reported claims gets zero ultimate loss and a warning. Consider an exposure-based estimate for that year.

This method has been tested on simulated accounts. It is separate from the open-claim adjustment studied in the paper.

## Portfolio calculator

The portfolio calculator uses the account's open and reported counts to adjust for its mix of open and closed claims. It returns both ultimate loss and claim count.

Calibrate a portfolio once, then reuse it for every account. All figures here are made up.

```python
from account_level_ldf import AccountYear, PortfolioYear, calibrate, estimate

portfolio = calibrate(
    (12, 24, 36),  # ages in months
    [
        # year, incurred, reported counts, open counts, exposure
        PortfolioYear(2023, (500, 800, 1000), (8, 10, 10), (3, 1, 1), 100),
        PortfolioYear(2024, (500, 800), (8, 10), (5, 3), 100),
        PortfolioYear(2025, (550,), (8,), (4,), 100),
    ],
)

result = estimate(
    portfolio,
    [
        AccountYear(year=2024, age=29, incurred=300, reported=4, open=1, exposure=40),
        AccountYear(year=2025, age=17, incurred=200, reported=3, open=2, exposure=30),
    ],
)

print(f"Account-level ultimate {result.totals.ultimate_loss:,.2f}")
print(f"Portfolio LDF ultimate {result.totals.portfolio_loss:,.2f}")
print(f"Account-level factor   {result.totals.loss_factor:.4f}")
for warning in result.warnings:
    print(warning)
```

```text
Account-level ultimate 736.16
Portfolio LDF ultimate 670.56
Account-level factor   1.4723
Last incurred link is 1.2500. A tail factor may be needed.
Age 24 has 4 portfolio open claims. Same-age allocation uses 40% on open claims and the rest on positive incurred.
Age 36 has 1 portfolio open claim. Same-age allocation uses 10% on open claims and the rest on positive incurred.
Age 29 interpolated between 24 and 36 months using compounded links and linear open-claim development.
Age 17 interpolated between 12 and 24 months using compounded links and linear open-claim development.
Account holds 39% of portfolio reports in these cells. Calibration partly reflects its own experience.
```

Always read `result.warnings`. In this example the portfolio has one claim open at month 36. With both tails set to 1 and no closed-claim load, the model has no development left to allocate at that age. A 2023 account with 100 incurred and one reported claim still open now projects to 100 at month 36. The selected tails are assumptions about future development.

### What you need

- **Portfolio inputs** include cumulative incurred losses, cumulative reported counts and a snapshot of open claims at each age. Give only the observed cells, oldest year first. Exposure is optional.
- **Account inputs** typically cover five accident years, with a maximum of ten. Give each year's age in months, incurred loss, reported count and open count. Exposure and case reserves are optional.

Use the same loss, expense, deductible and limit basis for both. Incurred losses are untrended and include case reserves. Reported counts include claims closed without payment. Ages between two columns, such as 17 months, are interpolated and flagged.

### Few open claims

**Use affected account LDFs with caution when a portfolio update shows few open claims at 120 months (10 years) or later.** Review the remaining files, check the incurred and count tails and compare the portfolio estimate. A small number of claims can still carry substantial exposure.

The first age keeps its direct estimate and warns when open claims fall below `minimum_support` (default 10). For later ages below the threshold, the calculator splits the remaining development at that age between open claims and positive incurred. With two open claims out of a minimum of ten, the weights are 20% and 80%. The second amount appears separately as `row.incurred_development`. Even an account with no open claims can receive this part.

This rule was added after the original study. The threshold and weights are modeling choices. Use `calibrate(..., sparse_method="pooled")` to reproduce the earlier approach.

### Optional interpolation between ages

`calibrate(ages, years, weibull_weight=0.75)` gives 75% weight to the two-point Weibull projection and 25% to the compounded projection. The default is `0` (compounded). Use `1` for Weibull alone. Each method pools all years and applies annual zero floors before the results are combined.

Weibull interpolation requires positive ages and decreasing factors above 1. Loss and count factors fall back to compounded interpolation independently. Observed factors and tail selections stay unchanged. The example weight is illustrative. If both methods underestimate losses, blending cannot eliminate that bias.

### Reserve adequacy

If you know a carrier or administrator reserves more slowly than the portfolio, pass an adjustment with the account.

```python
from account_level_ldf import ReserveAdjustment

setting = ReserveAdjustment(percent=20, through_age=24)  # or per_open=500
```

Pass it as `estimate(..., reserve_adjustment=setting)`. A percentage needs `case_reserve` on each eligible year. The default of zero leaves the estimate unchanged.

### Limits of the portfolio calculator

- The method is new and has not been peer reviewed. Its evidence so far is mathematical proofs, simulated accounts and triangles from public statutory filings.
- It responds to claim counts. It cannot tell on its own whether case reserves are adequate.
- In simulations, the adjustment could be less accurate than the plain portfolio LDF for large accounts whose average claim size differed from the portfolio's.
- One large claim, unusual closure practices or a portfolio that doesn't match the account can mislead it. Show the portfolio estimate beside it and use judgment.

Test it on your own history before using it for pricing or reserving.

## More

- [Integration guide](https://github.com/kai622-byte/account-level-ldf/blob/main/docs/account-level-ldf.md) with every input, the formula and a worked example
- [Paper](https://github.com/kai622-byte/account-level-ldf/blob/main/docs/paper/paper.pdf) and [simulation findings](https://github.com/kai622-byte/account-level-ldf/blob/main/docs/research/simulation-findings.md)
- [Desktop app](https://github.com/kai622-byte/account-level-ldf/blob/main/desktop/README.md) for Windows and Mac, with no Python needed

MIT license.
