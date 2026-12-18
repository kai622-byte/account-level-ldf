# How much development should follow open claims?

This simulation investigates the allocation used by the account-level LDF calculator. It leaves the calculator and its defaults unchanged. The question is how to split the **remaining development at one age** between open claims, weighted by their origin year's severity, and positive incurred losses. A weight of 20% puts the remaining 80% on incurred. This weight is separate from the credibility of the unreported claim count.

## Decision for the UW Workbench

**Keep the 20% allocation at two open claims as a provisional default if a single rule is required.** No single replacement consistently improved five-year underwriting totals and the remaining open files. With credible, independently selected tails, an allocation that varies with the position of the age in the triangle is worth testing on the intended line. The percentages below are simulation fits. The model does not establish a full-credibility threshold for real portfolios.

**Use affected account factors with caution when a portfolio update has few open claims at or beyond 120 months.** Review the actual remaining files, including their outstanding amounts and likely closure, and test the selected tails. Reallocating zero dollars does nothing. With both tails at 1.000, the default closed load and no manual correction, the last age in this study has no balance to allocate. A claim can still develop.

## Two open claims in the portfolio

The counts in this section refer to **all portfolio opens at an age**, regardless of the number still open on a scored account. I fitted the weights before evaluating the final four batches. Negative changes in the table mean less normalized mean squared error (MSE) than the current 20% open / 80% incurred rule.

| Tail assumptions and age | Open / incurred | Annual evaluations | MSE change | Paired 95% interval |
|---|---:|---:|---:|---:|
| Both tails 1.000, before the last age | 7% / 93% | 310,368 | −2.75% | −7.62% to +0.16% |
| Independent tails, one rule for all eligible ages | 27% / 73% | 697,392 | +0.91% | −0.36% to +2.90% |
| Independent tails, before the last age | 10% / 90% | 435,552 | −1.97% | −5.69% to +0.38% |
| Independent tails, last age 60 months | 73% / 27% | 80,256 | −2.68% | −5.48% to +0.92% |
| Independent tails, last age 120 months | 100% / 0% | 181,584 | −1.54% | −2.92% to −0.49% |
| Independent tails, three age-specific choices combined | Varies | 697,392 | −2.16% | −4.32% to −0.32% |

A 60-month valuation is an interior age on a ten-year triangle. It only gets the 60-month last-age treatment on a five-year triangle. The 100% result places the entire remaining balance on open claims in that simulated case. The percentage describes how dollars are allocated. Uncertainty remains high because the external tail assumption determines the balance in the last column.

Across those 697,392 evaluations the three-way rule lowered mean absolute dollar error from $6,929 to $6,853. Mean signed error (estimate less outcome) rose from +$132 to +$338. The largest caution concerns **the 12,071 annual evaluations at 120 months where the portfolio had two opens and the account had at least one**. Putting 100% on open claims reduced the average shortfall from $12,170 to $3,720. Mean absolute error increased from $30,675 to $33,253. At 60 months under the same conditions the 73% choice changed the average error from −$2,652 to +$6,804.

There is no stable exact optimum across settings. On the development sample, minimizing mean absolute dollar error instead of normalized MSE picked 47% for the common independent-tail rule and 18% with unit tails. Across the four final batches, the retrospective MSE minima for the common independent-tail rule were 16%, 3%, 43% and 18%. The combined retrospective minimum was 12%. These figures illustrate variability and were never used to choose the tested rule.

## Weights fitted by open count

The entries are the percentage of the signed balance assigned by open claims. The balance of each percentage goes to positive incurred. The fitted schedules require the weight to stay level or rise with additional portfolio opens. They only apply below ten and after the first age.

| Portfolio opens | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Current rule | 10 | 20 | 30 | 40 | 50 | 60 | 70 | 80 | 90 |
| Unit tails, before last age | 1 | 7 | 21 | 21 | 27 | 30 | 30 | 51 | 78 |
| Independent tails, one schedule | 4 | 27 | 36 | 36 | 36 | 37 | 37 | 55 | 78 |
| Independent tails, before last age | 2 | 10 | 24 | 24 | 29 | 34 | 34 | 52 | 77 |
| Independent tails, last age 60 | 24 | 73 | 73 | 73 | 73 | 73 | 73 | 89 | 89 |
| Independent tails, last age 120 | 63 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |

The youngest age keeps its direct estimate and low-support warning. Later ages with zero opens use positive incurred. Ages with ten or more opens keep the direct fit in these schedules. For example, the unconstrained 60-month endpoint estimate for two opens was 80%. Enforcing monotonicity across counts gave 73%.

## How much does this change an account?

With independent tails the three-way schedule lowered normalized MSE by **3.11%** across the 4,232,544 annual evaluations with one to nine opens and a balance that could be redistributed. Many years in a complete account have adequate support, so the effects on totals are smaller. Each view below uses the same 1,382,400 independent evaluation accounts once. The views overlap.

| Account / portfolio history | Change in MSE from changing only the two-open rule | Change across one to nine opens | Mean absolute error, current → full schedule |
|---|---:|---:|---:|
| Five years / five years | +0.006% | −0.148% | $156,768 → $156,757 |
| Five years / ten years | Under 0.001% in magnitude | −0.001% | $147,238 → $147,236 |
| Ten years / ten years | −0.029% | −0.215% | $158,504 → $158,450 |

### Should the minimum change for the whole portfolio?

The calculator currently increases the share allocated by open claims in a straight line until it reaches 100% at ten opens. In a separate search over 21 thresholds, **75 opens** minimized the sum of the three account-total MSEs in the first development batch. This reduces the two-claim weight to 2.67% and changes many other ages, including those with 10–74 opens. The following results use independently estimated tails.

| Held-out outcome | Change in MSE at a threshold of 75 | Paired 95% interval |
|---|---:|---:|
| Five years / five years | −2.52% | −8.97% to +2.09% |
| Five years / ten years | −1.19% | −2.94% to −0.12% |
| Ten years / ten years | −1.34% | −3.14% to −0.13% |

The tradeoff concerns accounts with at least one open claim at the final age. Across all portfolio open counts, the higher threshold **increased** MSE for those years by 5.42% at month 60 and 0.35% at month 120. The threshold of 75 is a candidate to backtest if the main goal is estimating account totals. The gains in the table cannot be attributed to the two-claim split alone.

## Design and checks

- The project simulator produced 72,000 independent portfolio draws. Each draw supplied a ten-year triangle and a nested five-year triangle from the latest five origins. Each calibration was paired with 48 separately generated accounts, 12 at each of 2, 5, 10 and 25 expected claims per year. Each account is observed at annual ages from 12 through 120 months. Dollar amounts use an expected loss of $25,000 per claim at portfolio rates.
- The eight equally represented simulated processes were S0 (baseline), S4 (weaker reserves), S5 (redundancy), S3b-high (closure lag), S8-high (reopenings), S10 (fast settlement), S14 (additive development) and R1 (a simulated long-tailed process using parameters fitted to a filing). Portfolio volumes were 50, 150 and 300 expected claims per year. Filtering for sparse ages changes the mix of scenarios. All account outcomes are synthetic.
- Each batch comprised 300 independent replications of all 24 scenario and size combinations. In each scenario and batch an independent pilot of 2,500 ten-year accounts supplied the ratio of ultimate loss to incurred and ultimate claims to reported at 60 and 120 months. Neither the scored accounts nor their outcomes entered those tails. The unit-tail sensitivity used 1.000 for both. The calculator used exposure, the default unreported-count credibility of 10 and no manual reserve adjustment.
- The initial training batch and five exploratory evaluations became the six development batches after early results showed instability. They contained 43,200 portfolios and 2,073,600 scored accounts. The choices were locked before the four final evaluation batches of 28,800 fresh portfolios and 1,382,400 fresh accounts. Results in the tables come only from those four batches.
- For annual fitting, every portfolio age from the five-on-five and ten-on-ten views with one to nine opens and a nonzero allocation difference contributes all 48 evaluation accounts. The five-on-ten view is reserved for testing totals. Some account years recur under different triangle designs. Observations sharing a portfolio are dependent. Weights were searched from 0% to 100% in one-point steps, with the annual zero floor applied after each split. Dynamic programming minimized the total squared loss subject to nondecreasing weights. Each error is divided by expected loss at portfolio rates for that account size and horizon before squaring. This limits the influence of larger accounts and penalizes large relative misses. Dollar MAE and signed bias are separate diagnostics.
- Paired percentile intervals use 3,000 bootstrap resamples of whole replication blocks within each of the four final batches. Each block keeps the 24 books, all their accounts and all history views together. Intervals are conditional on the four simulated pilot sets, the fitted rules and the specified claim processes. They do not cover changes in actual business mix, tail misspecification, model selection or multiple comparisons.
- The batched evaluator calls the portable calibration. Its annual outputs were independently checked against 30,720 portable calculator rows. The tests cover the annual floor, unchanged youngest age, zero terminal balance, dynamic programming and the portfolio comparison.

For use on real accounts, check the proposed procedure against comparable historical valuations and eventual outcomes. The intended purpose and similarity of experience matter under [ASOP 25, sections 3.2–3.5](https://www.actuarialstandardsboard.org/asops/credibility-procedures/). [ASOP 43, sections 3.6–3.7](https://www.actuarialstandardsboard.org/asops/propertycasualty-unpaid-claim-estimates/) discusses assumption and reasonableness checks.

## Reproduction

From the project root in the research environment, run these commands in order. The analysis requires roughly 2 GB of temporary storage and adds no dependencies to the portable calculator.

```sh
.venv/bin/python -m tools.credibility.simulate
.venv/bin/python -m tools.credibility.fit
.venv/bin/python -m tools.credibility.validate
.venv/bin/python -m tools.credibility.report
.venv/bin/python -m pytest -q tests/test_credibility_simulation.py
```

The random seed is 2026121807. Outputs go under `dist/credibility`. The files `support.csv`, `schedules.csv`, `accounts.csv`, `scenarios.csv` and `two-claim-curves.csv` contain the results. `locked.json` records the fitted weights. In the CSVs, `unit` means both tails are 1.000 and `pilot` means independently estimated tails. A negative `mse_change_pct` favors the candidate. `test_min` and `repeat_minima` are descriptive results from the evaluation set. The `fit` column in `support.csv` gives the tested weights. In `accounts.csv`, `only_two` changes the common allocation at two opens, `two_by_position` changes just the two-open allocation by age position and `by_position` changes the whole sparse schedule.
