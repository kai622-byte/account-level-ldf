# Four reserve scenarios

We revalued the same 1,000 simulated accounts in four scenarios. Each has five accident years, 2021–2025. Each valuation uses the example portfolio, with 200 exposure units per account year when exposure is enabled. We also repeated the runs without exposure. The youngest year ranges from 12 to 24 months. The 13 valuations are repeated views of each account.

## Findings at 17 months

The table gives mean absolute error in dollars for the five-year total, with exposure. Lower is better. Each year has its own age. A through-24-month cutoff changes the 17-month year alone. The all-ages setting also reaches ages 29, 41, 53 and 65 months.

| Scenario | Portfolio LDF | Account-level 0% | −20% through 24 | +20% through 24 | −20% all | +20% all |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Few open claims | 159,650 | 53,816 | 53,760 | 54,431 | 53,698 | 54,507 |
| Many open claims | 251,819 | 127,391 | 127,264 | 135,297 | 140,341 | 175,894 |
| Redundant reserves | 267,824 | 226,062 | 194,004 | 260,111 | 149,363 | 308,705 |
| Inadequate reserves | 150,900 | 126,960 | 134,143 | 120,383 | 148,492 | 111,206 |

- **Few open claims.** At 17 months the adjustment through month 24 left the absolute error unchanged to the cent on 820 accounts. Neither direction materially improved mean absolute error.
- **Many open claims.** A 20% increase through month 24 raised error by 6.21%. Increasing all years raised it by 38.07%. The base already responds to the number of open claims.
- **Redundant reserves.** A 20% release through month 24 reduced error by 14.18%. It moved 888 accounts closer, left 29 tied and moved 83 farther away. Releasing across all ages reduced error by 33.93%.
- **Inadequate reserves.** A 20% increase through month 24 reduced error by 5.18%. It moved 651 accounts closer, left 29 tied and moved 320 farther away. Increasing across all ages reduced error by 12.41%. Older years in this simulation were also under-reserved.

These percentages describe reductions in average absolute error relative to the neutral account-level result. They do not measure the probability that any carrier's reserves are inadequate. The two 20% changes are sensitivity tests. A release of 20% of booked reserves is not the exact inverse of booking at 120% of the unpaid amount. The reserve scenarios hold payments, reporting, settlement and final loss fixed between them. The simulated final loss is available for scoring only.

## Simulation design

- The evaluation set uses seed 20261215, stream 0, and 50,151 claims in each scenario. The few-open scenario scales settlement times to 10% of the usual duration. The many-open scenario uses fewer fast settlements and a longer settlement distribution. At age 17 the latest year has 72.58% of reported claims open in the latter scenario, against 38.30% for the portfolio.
- Ten separate batches of 2,000 pilot accounts each set age-specific reserve multipliers, using streams 100–109. The targets are 120% coverage of remaining open-claim costs for redundancy, and 25% at month 12 rising by ten percentage points per year to 75% at month 72 for inadequacy. Realized coverage differs from these targets in the evaluation set.
- Booked reserves come from open claim events. Incurred loss includes those balances. The lever changes the estimated ultimate by the signed percentage times the eligible balance, subject to an annual zero floor. It leaves the original incurred inputs, ultimate counts and portfolio control unchanged. The control sums incurred times the portfolio factor at each age.
- Mean absolute error averages the absolute difference between the estimated and final total for each account. Bias divides aggregate signed error by aggregate final loss. Percentage errors exclude zero final losses. Closer, tied and worse compare absolute errors rounded to cents. The results include the youngest year separately.
- The desktop replay uses the saved inputs and verifies five-year and latest-year results against the Python module's run. Agreement measures implementation consistency. Predictive performance depends on the simulated assumptions.

## Files and rerun

Open `dist/ldf-reserve-comparison/comparison.html` locally for the interactive report. `results.csv` includes every combination and metric. `month-17.csv` contains the table slice above. Each scenario has an account-level estimates file, a five-year input file and a profile by age. The separate JSON cases use account 1 at month 17, initially at 0%. The desktop and Python code never receive evaluation truth as an account input.

Use the full project environment for simulation and Node.js for cross-checking. From the repository root run

```sh
python tools/reserve_scenarios/run.py
python tools/reserve_scenarios/verify_desktop.py
python tools/reserve_scenarios/report.py
```

The runner additionally verifies the unadjusted estimate, portfolio controls and final losses against the prior study when its data are present in `dist/ldf-four-scenarios/`. The downloadable study archive includes the current run, scripts, example portfolio, desktop engine and Python source. Its generated data can be inspected without installing the project.
