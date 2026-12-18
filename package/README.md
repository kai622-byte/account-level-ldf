# account-level-ldf

Adjusts portfolio loss development factors (LDFs) to one account using its open and reported claim counts.

A portfolio LDF assumes the account has a typical mix of open and closed claims for its age. An account with few open claims usually has less development left, and one with many open claims has more. This package estimates each account's ultimate loss and claim count from its own open and reported counts, and returns the plain portfolio LDF estimate beside them.

It uses only the Python standard library, reads no files and makes no network calls.

```sh
pip install account-level-ldf
```

## Example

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

## What you need

- **Portfolio inputs** include cumulative incurred losses, cumulative reported counts and a snapshot of open claims at each age. Give only the observed cells, oldest year first. Exposure is optional.
- **Account inputs** typically cover five accident years, with a maximum of ten. Give each year's age in months, incurred loss, reported count and open count. Exposure and case reserves are optional.

Use the same loss, expense, deductible and limit basis for both. Incurred losses are untrended and include case reserves. Reported counts include claims closed without payment. Ages between two columns, such as 17 months, are interpolated and flagged.

## Few open claims

**Use affected account LDFs with caution when a portfolio update shows few open claims at 120 months (10 years) or later.** Review the remaining files, check the incurred and count tails and compare the portfolio estimate. A small number of claims can still carry substantial exposure.

The first age keeps its direct estimate and warns when open claims fall below `minimum_support` (default 10). For later ages below the threshold, the calculator splits the remaining development at that age between open claims and positive incurred. With two open claims out of a minimum of ten, the weights are 20% and 80%. The second amount appears separately as `row.incurred_development`. Even an account with no open claims can receive this part.

This rule was added after the original study. The threshold and weights are modeling choices. Use `calibrate(..., sparse_method="pooled")` to reproduce the earlier approach.

## Optional interpolation between ages

`calibrate(ages, years, weibull_weight=0.75)` gives 75% weight to the two-point Weibull projection and 25% to the compounded projection. The default is `0` (compounded). Use `1` for Weibull alone. Each method pools all years and applies annual zero floors before the results are combined.

Weibull interpolation requires positive ages and decreasing factors above 1. Loss and count factors fall back to compounded interpolation independently. Observed factors and tail selections stay unchanged. The example weight is illustrative. If both methods underestimate losses, blending cannot eliminate that bias.

## Reserve adequacy

If you know a carrier or administrator reserves more slowly than the portfolio, pass an adjustment with the account.

```python
from account_level_ldf import ReserveAdjustment

setting = ReserveAdjustment(percent=20, through_age=24)  # or per_open=500
```

Pass it as `estimate(..., reserve_adjustment=setting)`. A percentage needs `case_reserve` on each eligible year. The default of zero leaves the estimate unchanged.

## Limits

- The method is new and has not been peer reviewed. Its evidence so far is mathematical proofs, simulated accounts and triangles from public statutory filings.
- It responds to claim counts. It cannot tell on its own whether case reserves are adequate.
- One large claim, unusual closure practices or a portfolio that doesn't match the account can mislead it. Show the portfolio estimate beside it and use judgment.

Test it on your own history before using it for pricing or reserving.

## More

- [Integration guide](https://github.com/kai622-byte/account-level-ldf/blob/main/docs/account-level-ldf.md) with every input, the formula and a worked example
- [Paper](https://github.com/kai622-byte/account-level-ldf/blob/main/docs/paper/paper.pdf) and [simulation findings](https://github.com/kai622-byte/account-level-ldf/blob/main/docs/research/simulation-findings.md)
- [Desktop app](https://github.com/kai622-byte/account-level-ldf/blob/main/desktop/README.md) for Windows and Mac, with no Python needed

MIT license.
