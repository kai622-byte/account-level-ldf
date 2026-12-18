# Calculator guide

The calculator develops one account's losses with factors taken from a much larger portfolio, adjusting each accident year for the account's own open and closed claims. It runs on your machine; nothing is uploaded anywhere.

```bash
uv sync
uv run streamlit run src/ldf/features/calculator/app.py
```

The page opens in your browser with the simulated example files loaded. Replace them with your own portfolio and account in the two selectors at the top.

## What it computes

For each account accident year at valuation age $j$, the calculator first computes

$$
\text{raw ultimate loss} = I + d(j)\,S\,O + b(j)\,\max(I,0) + c\,S\,C + r\,S\,M + A, \qquad \text{ultimate count} = n + M,
$$

where $I$ is the account's reported incurred, $n$ its reported count, $O$ and $C = n - O$ its open and closed counts, $S$ the portfolio's ultimate severity for that accident year (chain-ladder ultimate loss over ultimate count), $d(j)$ the development per open claim in units of severity, $b(j)$ the rate applied to positive incurred, $c$ and $r$ the closed-claim load and late-report relativity you set, $M$ the account's expected count of claims still unreported, and $A$ the optional reserve correction (zero by default). The calculator floors each year's ultimate loss at zero.

The [original methodology](research/methodology.md) and studies below predate the [same-age allocation](account-level-ldf.md#few-open-claims) for later ages with few open claims. In that case the calculator now distributes the remaining development at that age between open claims and positive incurred. A portfolio age with four open claims and a minimum of ten allocates 40% by open claims and 60% by positive incurred. An account with no open claims can receive some of the second amount.

**When updating a portfolio with few open claims at 120 months or later, use the affected account factors with caution.** Review the remaining files, test the incurred and count tails and compare the portfolio estimate. Ten years here refers to development age. The account usually has five years of history and can have up to ten.

The calculator uses `status` with or without exposure. The [original study](research/simulation-findings.md) selected it under a fixed rule. For accounts with 2 to 25 expected claims a year and no exposure data, it reduced normalized mean squared error relative to the portfolio factor by **35.82% on the selection portfolios and 30.58% on the separate reporting portfolios**. These figures use the geometric mean of error ratios across the qualifying scenarios and account sizes.

In a [supplementary study](research/replication/report.md), the same rule selected `status` on 27 of 32 fresh seeds. Always using `status` reduced test error relative to the portfolio factor by 32.84% without exposure and 32.89% with exposure. These are simulation averages for five-year totals. An individual account can still have substantial error or bias.

## Inputs

Use finite numeric values throughout. Leave optional exposure fields blank when unavailable. Nonnumeric entries can be treated as missing, and some non-finite values can pass validation. With exposure and $K=0$, the calculator rejects zero expected reports because the estimate would be undefined. Without exposure and with no reports in any account year, the pooled calculation gives zero unreported claims. The data then contain no basis for estimating the account's frequency.

### Portfolio triangles

Use three triangles with accident years down and ages in months across, observed to one valuation date.

| Triangle | Content |
|---|---|
| incurred | reported incurred (paid plus case outstanding) |
| open counts | claims open at each valuation |
| reported counts | every claim ever reported, including those closed without payment |

Give them as three CSV files or as one workbook with sheets named `incurred`, `open_counts` and `reported_counts`. The first column holds the accident year; the header row holds the ages (12, 24, ...). Look at `examples/` for the layout.

Optionally add portfolio exposure, one value per accident year, as a CSV (`accident_year`, `exposure`) or a workbook sheet named `exposure`. Exposure is needed for the credibility count of unreported claims.

The portfolio and the account must count claims the same way and be on the same limit and deductible basis. The page asks for a basis label for each and prints both.

### Account rows

One to ten rows (five is typical), one per accident year, as a CSV or typed into the page:

| Column | Content |
|---|---|
| `accident_year` | an accident year of the portfolio |
| `age` | months from the start of the accident year to the account's valuation, in whole months from the first portfolio age onward |
| `reported_incurred` | the account's reported incurred |
| `reported_count` | every claim ever reported for that year, the portfolio's definition |
| `open_count` | claims open at the valuation |
| `exposure` | Optional, in the portfolio's exposure unit |
| `case_reserve` | Optional outstanding balance on open claims, already included in reported incurred |

### Reserve adequacy

Use **Reserve adequacy** in the sidebar to test a carrier-specific assumption. The default of zero leaves the original estimate in force. The calculator already accounts for normal development. A positive correction represents additional weakness relative to the portfolio at the same age. A negative correction represents redundancy relative to the portfolio. A third-party administrator's authority limits may prompt a review, but the calculator never infers a correction automatically.

1. Choose **Percent of case reserves** to multiply the booked balance by a signed percentage. With 100,000 booked, entering 20 adds 20,000 to the base projection. To move an 80,000 balance to a comparable 100,000 level, enter 25.
2. Alternatively choose **Amount per open claim**. A positive amount works even when balances are unknown or zero. Reductions and nonzero percentages require the outstanding balance for each affected year. A release cannot exceed the booked balance.
3. Set **Apply through age (months)** to limit the correction to younger years. Month 24 includes ages up to and including 24. Leave it blank to include every year with open claims.
4. Check the base estimate, reserve impact and revised ultimate. Clear the adjustment by entering zero. The portfolio LDF estimate, reported incurred and count results stay unchanged.

The annual zero floor applies once after including the correction. The workbook records the signed adjustment, actual impact after flooring, the original estimate and the assumptions. This manual adjustment is separate from the study results above.

### Ages between portfolio columns

Enter the actual valuation month. For month 17 between months 12 and 24, the elapsed fraction is 5/12 and the remaining fraction is 7/12. The calculator assumes a constant compounded monthly rate over each interval. If the observed 12-to-24 link is L, the 12-to-17 link is L^(5/12) and the 17-to-24 link is L^(7/12). Their product is L. Multiply the second link by the 24-to-ultimate factor for the 17-to-ultimate factor.

The simulated example gives a 12-to-24 loss link of 1.258924. Its two parts are 1.100694 and 1.143755. The 17-month portfolio factor is **1.431212** to ultimate. The count link is split the same way, giving a 17-month count factor of **1.121485**. The share reported is the reciprocal of that count factor.

Development per open claim and the rate on positive incurred can be negative, so the calculator interpolates each one linearly. Year-specific severity and frequency stay fixed. The portfolio-share warning uses a straight-line estimate of reported counts where both cells exist and the latest observed count otherwise.

The page shows the split links separately and exports them to **interpolated links**. Only the original columns are used for calibration. The monthly pattern is an assumption between observations. The study measured performance at the original ages.

### Assumptions (sidebar)

| Assumption | Default | What it does |
|---|---|---|
| Incurred tail factor | 1.000 | Development beyond the last triangle age. A last age-to-age factor above 1.005 with a tail of 1.000 triggers a warning. |
| Count tail factor | 1.000 | Claims reported beyond the last triangle age. |
| Closed-claim load $c$ | 0 | Expected development of a closed claim (reopenings), in units of severity. |
| Late-report relativity $r$ | 1 | Severity of claims reported after age $j$ relative to the portfolio's average. |
| Credibility constant $K$ | 10 | Used with exposure: weight on the account's own reported count when estimating its frequency. $K$ is one over the squared coefficient of variation of account frequency around the portfolio's; 10 means about 32%. |
| Minimum portfolio open claims per age | 10 | Below this count, later ages put less weight on open claims. The first age keeps its direct fit and warns. |
| Policy-year account | off | Reads policy years as accident years of the same label, with a warning. |

The portfolio's triangles cannot separate $d$ from $c$ and $r$: any $c$ and $r$ reproduce the portfolio's column totals, and a wrong value moves $d$ instead (methodology note, P8 and P9). Set $c$ and $r$ from what you know about reopenings and late-reported claims; in the study, leaving them at the defaults when the truth differed cost little in five-year totals.

## Outputs

**Portfolio development** shows the age-to-ultimate factor, the share of counts reported $F$, the portfolio's open share, $d$, $b$, open counts and column residuals. The pooling fields support comparison with prior calculations. Check any unallocated balance. The second table shows how each accident year's projection differs from its chain-ladder ultimate on the latest diagonal.

**Account results** give annual ultimate loss and count, the adjusted factors beside the portfolio's, and a breakdown of reported loss, development on open and closed claims, development allocated by incurred, unreported loss and any reserve correction. The calculator omits factors with zero denominators and still shows the ultimates. Total factors divide total ultimate by total reported.

**Warnings, assumptions and limitations** are printed with the results. **Export workbook** writes the inputs, the calibration, the results, the totals, the estimator, the assumptions, the warnings and the limitations to one file.

### The example

The example files are a simulated portfolio of 80 accounts and one simulated account of about ten claims a year (money in units of a 25,000 mean severity). With exposure, the account's 2025 year at 12 months has 3 of 5 claims open against the portfolio's 45%, so its loss factor is 2.07 against the portfolio's 1.58. Its 2024 year at 24 months has 2 of 9 open against 29%, factor 1.05 against 1.25. Over five years the account's ultimate is 2,475,816 against 2,671,977 from the portfolio factor.

## Inputs the calculator blocks or warns on

| Condition | Behavior |
|---|---|
| Triangles differ in accident years or ages | Blocked, naming the first mismatched label |
| Blank inside the observed region | Blocked, naming the cell; a zero is data |
| Open count negative or above reported, portfolio or account | Blocked, naming the cell |
| Account year absent from the portfolio | Blocked: no severity exists to scale by |
| Account accident year or age with a fraction | Blocked, naming the row |
| Portfolio exposure blank, zero or negative for an accident year | Blocked, naming the accident year |
| Reported counts implying more than all claims reported by an age (a count age-to-age factor or count tail below 1) | Blocked, naming the age |
| Account age below the first triangle age | Blocked |
| Account age between triangle ages | Interpolate the surrounding factors and flag the age. Both endpoint factors must be positive. |
| Exposure mode with zero expected reports and K = 0 | Blocked |
| $(1 - F(j))\,r(j)$ above 1, or rising with age | Blocked: more unreported loss than the ultimate holds |
| Account age above the last triangle age | Last-age values and the tail, with a warning |
| First age below minimum open count | Warn with count and threshold. Keep the estimate unchanged. |
| Later age below minimum open count | Use the remaining development at that age and show the allocation weights. |
| Few open claims at 120 months or later | Review the tail and open files. Use affected factors with caution. |
| $d$ negative | Kept, with a warning showing the $r$ in force |
| Reported incurred or count zero | Ultimates returned; factor not available |
| Ultimate below zero | Floored at zero, with a warning |
| Exposure for the account but not the portfolio | Pooled unreported count, with a warning |
| No exposure and no reported claims in any year | Zero unreported claims, with a warning |
| Account over 20% of the portfolio's reported claims | Warning: the calibration is partly the account's own experience |
| Last age-to-age factor above 1.005 with tail 1.000 | Warning: a tail factor is probably needed |
| Policy-year account | Read as accident years, with a warning |

## When the adjustment is unreliable

From the simulation study (see the findings for the numbers):

- **Case reserves redundant across the portfolio.** When development is negative and proportional to case size, the portfolio factor, which scales with incurred, did better than development per open claim.
- **The account keeps claims open longer than the portfolio after their development is done.** Its open count then overstates what is left to develop. In the strong version of this scenario the adjustment still beat the portfolio factor but did worse than developing the account's claims at the portfolio's open share.
- **One large open claim dominates the account.** Where case reserves on large claims are as inadequate in proportion as on small ones, development per open claim understates that claim. In the study a handful of such accounts carried much of the adjustment's squared error.
- **How much weight to give the adjustment.** Across the 32 replications, full weight reduced test error relative to a 75% blend by 1.79% without exposure and 1.81% with it. The study did not estimate an optimal weight for your account.
- **Differences between accounts.** A high reported incurred amount per claim can reflect case reserving, timing or chance. In a scenario with persistent differences in expected ultimate cost per claim, a separately tuned severity adjustment improved test error by about 7%. A high reported average by itself does not identify that scenario.
- **Scope of the evidence.** The estimator was selected on simulated accounts. A later simulation, R1, matched patterns from public portfolio triangles. No comparison used actual account-level outcomes.

The adjustment matters most for small accounts whose open share differs from the portfolio's at the young ages, and little for lines that report and settle quickly.
