# Calculator guide

The calculator develops one account's losses with factors taken from a much larger portfolio, adjusting each accident year for the account's own open and closed claims. It runs on your machine; nothing is uploaded anywhere.

```bash
uv sync
uv run streamlit run src/ldf/features/calculator/app.py
```

The page opens in your browser with the simulated example files loaded. Replace them with your own portfolio and account in the two selectors at the top.

## What it computes

For each account accident year at valuation age $j$:

$$
\text{ultimate loss} = I + d(j)\,S\,O + c\,S\,C + r\,S\,M, \qquad \text{ultimate count} = n + M,
$$

where $I$ is the account's reported incurred, $n$ its reported count, $O$ and $C = n - O$ its open and closed counts, $S$ the portfolio's ultimate severity for that accident year (chain-ladder ultimate loss over ultimate count), $d(j)$ the development per open claim calibrated on the portfolio, $c$ and $r$ the closed-claim load and late-report relativity you set, and $M$ the account's expected count of claims not yet reported. The derivation, the proofs and the assumptions are in [research/methodology.md](research/methodology.md).

The estimator in force is `status` with or without exposure. It is the one the simulation study selected under its fixed rule; the study is in [research/simulation-findings.md](research/simulation-findings.md). On the simulated qualifying scenarios it had about 36% less mean squared error than the portfolio factor on five-year totals for accounts of 2 to 25 expected claims a year, and it removes the portfolio factor's bias by open share.

## Inputs

### Portfolio triangles

Three cumulative triangles with accident years down and ages in months across, observed to one valuation date:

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
| `age` | months from the start of the accident year to the account's valuation, on the triangles' age grid (or above the last age) |
| `reported_incurred` | the account's reported incurred |
| `reported_count` | every claim ever reported for that year, the portfolio's definition |
| `open_count` | claims open at the valuation |
| `exposure` | optional; in the portfolio's exposure unit |

### Assumptions (sidebar)

| Assumption | Default | What it does |
|---|---|---|
| Incurred tail factor | 1.000 | Development beyond the last triangle age. A last age-to-age factor above 1.005 with a tail of 1.000 triggers a warning. |
| Count tail factor | 1.000 | Claims reported beyond the last triangle age. |
| Closed-claim load $c$ | 0 | Expected development of a closed claim (reopenings), in units of severity. |
| Late-report relativity $r$ | 1 | Severity of claims reported after age $j$ relative to the portfolio's average. |
| Credibility constant $K$ | 10 | Used with exposure: weight on the account's own reported count when estimating its frequency. $K$ is one over the squared coefficient of variation of account frequency around the portfolio's; 10 means about 32%. |
| Minimum portfolio open claims per age | 10 | Ages with fewer portfolio open claims take $d$ pooled over a window of earlier ages. |
| Policy-year account | off | Reads policy years as accident years of the same label, with a warning. |

The portfolio's triangles cannot separate $d$ from $c$ and $r$: any $c$ and $r$ reproduce the portfolio's column totals, and a wrong value moves $d$ instead (methodology note, P8 and P9). Set $c$ and $r$ from what you know about reopenings and late-reported claims; in the study, leaving them at the defaults when the truth differed cost little in five-year totals.

## Outputs

**Portfolio development.** By age: the age-to-ultimate factor, the share of counts reported $F$, the portfolio's open share, $d$, the portfolio's open-claim support and pooled support, whether the age was pooled, whether its residual is unallocated (no open claims), and the column residual. The balance holds for each age column, not for each accident year; the second table shows the difference by accident year along the latest diagonal.

**Account results.** For each year: ultimate loss and count, the adjusted loss and count factors beside the portfolio's, and the split of the ultimate into reported, development on open claims, development on closed claims and not-yet-reported claims. Factors show as not available when reported incurred or count is zero; the ultimates are still given. Totals give the five-year factor as total ultimate over total reported, not an average of yearly factors.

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
| Account age below the first triangle age or between ages | Blocked |
| $(1 - F(j))\,r(j)$ above 1, or rising with age | Blocked: more unreported loss than the ultimate holds |
| Account age above the last triangle age | Last-age values and the tail, with a warning |
| Portfolio open count at an age under the minimum | $d$ pooled with earlier ages, with a warning and the support shown |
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
- **How much of the adjustment to apply is not settled.** The full adjustment beat a 75% blend with the portfolio factor on one half of the replicate portfolios but not, beyond noise, on the other. If one of the conditions above may apply, weigh the portfolio factor's answer, which the page shows beside the adjustment.
- **Conditions the inputs cannot show:** a different claim department, settlement speed or reserving practice at the account; a portfolio whose closure rate or reserving changed over time; claims that are larger or smaller than the portfolio's. The study simulated each of these, and in every one the adjustment still beat the portfolio factor; only the strong closure-lag case made it worse than developing at the portfolio's open share.
- **Everything here is conditional on the simulated claim process.** The calculator was not fitted to real triangles.

The adjustment matters most for small accounts whose open share differs from the portfolio's at the young ages, and little for lines that report and settle quickly.
