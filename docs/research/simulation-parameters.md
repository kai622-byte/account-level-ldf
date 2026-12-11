# Simulation parameters

This note fixes every parameter of the claim simulator in `src/ldf/features/simulator`, scenario by scenario, and records what those parameters produce when measured on large simulated books. Each scenario is a parameter set in `SCENARIOS` (`src/ldf/features/simulator/scenario.py`); no scenario has its own code path. Only simulated data appears here.

## Conventions

- Time is in years. Accident year `k = 0..9` occupies `[k, k + 1)` and carries the label `2016 + k`. Valuation dates are integer times. The study valuation date is `t = 10`, so accident year `k` is at age `12 * (10 - k)` months there. Every claim is simulated to final closure, beyond `t = 10`.
- Money is in units of `S`, the expected ultimate per claim at book rates (`mean_severity = 1`). That expectation includes claims closed without payment, additive development and reopening payments.
- A book has 80 accounts. Bands of expected claims per accident year are 2, 5, 10, 25, 50, 100 and 250, holding 25, 25, 10, 8, 6, 4 and 2 accounts: 1,675 expected claims a year and 16,750 over ten years at book rates. Each account's exposure is level across years and equals its band divided by the book frequency `q = 0.05` claims per unit of exposure. Bands come from parameters, never from realized counts.
- Every random draw comes from `numpy` generators spawned from the caller's seed through `SeedSequence`, one stream per purpose (account relativities, exposure error, counts, occurrence, size, closure without payment, reporting, settlement, revisions, additive development, closure lag, reopening). Each stream draws the same number of variates whatever the parameter values, so two runs with one seed and different strengths share their random numbers.
- Measured values below come from one book per scenario at 20 times the default exposure (about 335,000 claims; S9 about 480,000), seed 20261210, valued at ages 12 to 120 months with the snapshot module and averaged over all accident years. Account relativities are drawn once for that book. The standard error of a measured share is below 0.002; the factors' excess over 1 carries a Monte Carlo error of roughly 1% of itself at 12 months, rising to about 4% at 60 months, because claim sizes are heavy-tailed.

## The claim process in S0

Every scenario starts from these values and changes only the ones its row below names.

**Arrivals.** Claims of an account-year arrive as a Poisson count with mean equal to the account's band times its frequency relativity (1 in S0). Occurrence times are uniform within the accident year.

**Size.** Each claim first draws a standard normal size score `z`. A claim closes without payment with probability 0.20, independent of everything else, and then has ultimate 0. Otherwise its case size is lognormal with coefficient of variation 3 (log-sd 1.517) and mean 1.25 S, so that the mean over all claims is S; the ultimate per claim, counting the zeros, has coefficient of variation 3.39. An account's severity relativity multiplies the size. Wherever later steps use size, they use the score `z`, plus `ln(severity relativity) / 1.517` when settlement follows absolute size.

**Reporting.** The report delay from occurrence is a mixture of two lognormals: with probability 0.833 a median of 0.0078 years (about three days) and log-sd 1.61, otherwise a median of 0.925 years and log-sd 0.84. In S0 it does not depend on size, so claims reported late are of average size and the true `r` is 1. A size slope `b_r` multiplies the delay by `exp(b_r * z)`.

**Settlement.** A claim with payment settles in one of two modes. It is fast when `0.45 z + sqrt(1 - 0.45^2) e < 0` for an independent standard normal `e`, which happens for half of the claims with payment and more often for small ones. The delay from report is the mode's median (0.04 years, about two weeks, when fast; 2.02 years when slow) times `exp(0.1 z + 0.645 u)` with `u` standard normal. Settlement delay therefore rises with size through both the mode and the slope. A claim without payment carries a case reserve of 0.1 S from report and closes at zero after a lognormal delay with median 0.15 years and log-sd 0.6.

**Case estimates.** A claim with payment opens with an estimate and is revised four times, at fractions `tau` of its settlement delay drawn as sorted uniforms. The second and fourth revisions are major: the estimate moves to size times the adequacy path times mean-one lognormal noise with log-sd 0.3. The first and third are minor: the previous estimate times noise with log-sd 0.1. The opening estimate is a major one at `tau = 0`. The adequacy path is

```text
a(tau) = 1 - (1 - a0) * (1 - tau)^1.6
a0     = 1 / (1 + odds)
odds   = (0.78 / 0.22) * m * exp(-1.0 * z - g * (t - 5))
```

with `m` the account's deficiency relativity (1 in S0), `t` the calendar time of the estimate and `g` the rate of reserve strengthening (0 in S0). A claim of median size opens at 22% of its ultimate, one a standard deviation larger at 43%, two larger at 68%, one smaller at 9%. Development therefore scales with current incurred, and larger claims carry proportionally less of it.

**Payments.** Each revision pays up to `0.5 * tau` of the case size, never more than the revised estimate. The estimate is never set below cumulative paid, so incurred stays at or above paid and outstanding stays non-negative. At settlement the final payment brings paid and incurred to the claim's first ultimate.

**Closure.** A claim closes at settlement unless its account has a closure lag. With a lag, a payment event at settlement brings incurred to its final value and the claim closes `lag * Exp(1)` years later, with nothing left to develop.

**Reopening.** A claim with payment reopens with the scenario's probability, after an exponential delay with mean 0.75 years. It reopens with a reserve of 0.6 times an extra amount of 1.0 S times the account's severity relativity times a mean-one lognormal with coefficient of variation 1.5 (with noise of log-sd 0.3), is revised once at a uniform point of an exponential duration with mean 0.6 years, and closes again when the extra amount is paid. It reopens at most once. The expected extra amount is taken out of the case size, so S stays 1.

**Additive development.** In S14 and T0 half of the expected ultimate of a claim with payment (before any reopening) comes from an amount that is independent of the case estimate and of timing: mean-one lognormal with coefficient of variation 2.5, scaled by the account's severity relativity, paid at settlement. The case estimate covers only the other half and is adequate from report, so a claim's remaining development while open is that amount alone.

**Account speed.** An account's speed relativity multiplies its settlement delays, and through `tau` the timing of its revisions, and its reopening delays and durations.

**Exposure.** Each account's exposure is level across years. Measured exposure equals true exposure in every scenario but S0-exposure-error, where each account-year's measured exposure is the true value times an independent mean-one lognormal with log-sd 0.2. Book exposure is the sum of the measured account exposures. Truth for scoring uses true exposure: an account-year's expected ultimate at book rates is its band times S.

## Scenario parameters

Each row fixes the seven items for one run: (1) severity, (2) reporting, (3) how development relates to current incurred, (4) known and unreported development (measured below), (5) share closed without payment, (6) the size that settlement follows, (7) closure lag, reopening, account relativities and exposure error. "As S0" means the S0 value above. Account relativities are drawn afresh in every simulated book: gamma with mean 1 for frequency and severity, lognormal with median 1 for speed and deficiency, and an account mean closure lag of `L * Exp(1)` years.

| Run | Severity (1) | Reporting (2) | Development (3) | Closed without payment (5) | Settlement follows (6) | Closure lag, reopening, relativities, exposure (7) | Why this strength |
|---|---|---|---|---|---|---|---|
| S0 | Lognormal CV 3, mean 1.25 S for paying claims | As described | Scales with incurred; odds as above | 0.20 | Absolute size | None; no reopening; no relativities; exposure exact | Baseline fitted to the targets |
| S14 | Half from the additive amount (CV 2.5), half case size | As S0 | Added independently of incurred: case reserves adequate, the additive amount arrives at settlement | 0.20 | Absolute case size | As S0 | Additive half chosen so the 12-month factor stays near 1.6 |
| S13 | As S0 | As S0 | None expected: adequacy 1 at every age, noise only | 0.20 | Absolute size | As S0 | Reserves need no development |
| S1-low | As S0 | As S0 | As S0 | 0.20 | Absolute size | Frequency relativity CV 0.15 | Implied credibility constant 1/CV² = 44, above the default 10 |
| S1-high | As S0 | As S0 | As S0 | 0.20 | Absolute size | Frequency relativity CV 0.6 | Implied constant 2.8, below the default 10 |
| S2-low | As S0, times severity relativity | As S0 | As S0, adequacy follows relative size | 0.20 | Size relative to the account's mean | Severity relativity CV 0.25 | A one-sd account is 25% more or less severe |
| S2-high | As S0, times severity relativity | As S0 | As S0, adequacy follows relative size | 0.20 | Size relative to the account's mean | Severity relativity CV 0.5 | A one-sd account is 50% more or less severe |
| S7-low | As S0 | Delay times `exp(0.3 z)` | As S0 | 0.20 | Absolute size | As S0 | Measured `r` at 12 months 1.19 |
| S7-high | As S0 | Delay times `exp(0.6 z)` | As S0 | 0.20 | Absolute size | As S0 | Measured `r` at 12 months 1.41 |
| S8-low | Case size reduced by the expected reopening amount | As S0 | As S0, plus reopening | 0.20 | Absolute size | Reopening probability 0.05 | Measured `c` at 12 months 0.020 S |
| S8-high | As S8-low | As S0 | As S0, plus reopening | 0.20 | Absolute size | Reopening probability 0.15 | Measured `c` at 12 months 0.064 S, which moves a calibrated `d` up by about 0.08 |
| S3a-low | As S0 | As S0 | As S0 | 0.20 | Absolute size | Speed relativity log-sd 0.3 | A one-sd slow account takes 35% longer |
| S3a-high | As S0 | As S0 | As S0 | 0.20 | Absolute size | Speed relativity log-sd 0.6 | A one-sd slow account takes 82% longer |
| S3b-low | As S0 | As S0 | As S0 | 0.20 | Absolute size | Closure lag, `L` = 0.25 years | Book open share at 12 months 0.58 against 0.45 |
| S3b-high | As S0 | As S0 | As S0 | 0.20 | Absolute size | Closure lag, `L` = 0.75 years | Book open share at 12 months 0.68 |
| S11-low | As S0 | As S0 | As S0, odds times the account's deficiency relativity | 0.20 | Absolute size | Deficiency relativity log-sd 0.25 | A one-sd account's deficiency odds are 28% higher or 22% lower |
| S11-high | As S0 | As S0 | As S11-low | 0.20 | Absolute size | Deficiency relativity log-sd 0.5 | Odds 65% higher or 39% lower at one sd |
| S4 | As S0 | As S0 | Deficient: odds doubled (median claim opens at 12% of ultimate) | 0.20 | Absolute size | As S0 | Book `d` at 12 months 0.82 against 0.60 |
| S5 | As S0 | As S0 | Redundant: `a0` = 1.3 for every claim, falling to 1 at settlement | 0.20 | Absolute size | As S0 | Negative development at every age |
| S6 | As S0 | As S0 | Odds times `exp(-0.08 (t - 5))`: 1.49 at `t` = 0, 0.67 at `t` = 10 | 0.20 | Absolute size | As S0 | Reserves strengthen over the ten years |
| S12 | As S0 | As S0 | As S0 | 0.20 | Absolute size; settlement delays times `exp(-0.06 (report time - 5))` | As S0 | Settlement 35% slower for claims reported at `t` = 0, 26% faster at `t` = 10 |
| S9 | As S0 | As S0 | As S0 | 0.20 | Absolute size | An 81st account with 717.9 expected claims a year (30% of the book) and a fixed mean closure lag of 0.75 years; no lag elsewhere | The S3b-high lag on the large account |
| S10 | As S0 | Both report medians times 0.25 | As S0 | 0.20 | Absolute size; all settlement medians times 0.25 | As S0 | 94% of claims reported and 75% of them closed by 12 months |
| S15 | As S0; paying claims average 2.0 S | As S0 | As S0 | 0.50 | Absolute size; fast mode follows size with weight 0.9 | As S0 | Closed claims carry little incurred: `sO/sC` 10.6 at 12 months and the coefficient negative |
| S0-spread-low | Lognormal CV 1.65 | As S0 | As S0 with `a0` odds 0.735/0.265 and power 1.25 | 0.20 | Absolute size | As S0 | Development CV at 12 months 1.5; factors refitted to the targets |
| S0-spread-high | Lognormal CV 5.0 | As S0 | As S0 with `a0` odds 0.794/0.206 and power 1.39 | 0.20 | Absolute size | As S0 | Development CV at 12 months about 4 (4.9 in the measured book); factors refitted |
| S0-exposure-error | As S0 | As S0 | As S0 | 0.20 | Absolute size | Measured exposure log-sd 0.2 per account-year | Exposure off by about 20% in a typical year |
| T0 | Half additive (CV 2.5), half case size | As S0 | Added independently: case estimate equals case size from report with no noise, additive amount at settlement | 0.00 | Independent of size (fast-mode weight 0, slope 0) | None; no reopening; homogeneous accounts; exposure exact | Satisfies the independence assumptions exactly |

Scenarios with a calendar effect (S6, S12) measure time from `t = 5`, the middle of the ten accident years. Under T0 a claim's remaining development is independent of its current incurred within each status class, because neither timing nor the additive amount depends on the case size.

## Scored runs

There are 27 scored runs. A cell is one qualifying run at one band of 25 or fewer expected claims a year: bands 2, 5, 10 and 25. The 11 qualifying runs give 44 cells. Stress runs and the S0 sensitivities are reported but are not cells. T0 is for the theory checks only and is not scored.

| # | Run | Role | Cells |
|---|---|---|---|
| 1 | S0 | qualifying | bands 2, 5, 10, 25 |
| 2 | S14 | qualifying | bands 2, 5, 10, 25 |
| 3 | S13 | qualifying | bands 2, 5, 10, 25 |
| 4 | S1-low | qualifying | bands 2, 5, 10, 25 |
| 5 | S1-high | qualifying | bands 2, 5, 10, 25 |
| 6 | S2-low | qualifying | bands 2, 5, 10, 25 |
| 7 | S2-high | qualifying | bands 2, 5, 10, 25 |
| 8 | S7-low | qualifying | bands 2, 5, 10, 25 |
| 9 | S7-high | qualifying | bands 2, 5, 10, 25 |
| 10 | S8-low | qualifying | bands 2, 5, 10, 25 |
| 11 | S8-high | qualifying | bands 2, 5, 10, 25 |
| 12 | S3a-low | stress | none |
| 13 | S3a-high | stress | none |
| 14 | S3b-low | stress | none |
| 15 | S3b-high | stress | none |
| 16 | S11-low | stress | none |
| 17 | S11-high | stress | none |
| 18 | S4 | stress | none |
| 19 | S5 | stress | none |
| 20 | S6 | stress | none |
| 21 | S12 | stress | none |
| 22 | S9 | stress | none |
| 23 | S10 | stress | none |
| 24 | S15 | stress | none |
| 25 | S0-spread-low | sensitivity | none |
| 26 | S0-spread-high | sensitivity | none |
| 27 | S0-exposure-error | sensitivity | none |
| – | T0 | theory | not scored |

## S0 against its targets

The targets allow 0.03 on shares and 10% on each factor's excess over 1. Over eight S0 books of about 1.7 million claims each, the largest share deviation was 0.0054 and the factor excess errors averaged +2.6%, +1.0%, -3.6%, -3.6% and +2.4% at 12 to 60 months, never beyond 5.4% in any book. The test suite checks one book of about one million claims.

| Age | Target `F` | Measured `F` | Target open share | Measured open share | Target `f` | Measured `f` |
|---|---|---|---|---|---|---|
| 12 | 0.85 | 0.851 | 0.45 | 0.446 | 1.60 | 1.600 |
| 24 | 0.95 | 0.951 | 0.30 | 0.294 | 1.25 | 1.249 |
| 36 | 0.98 | 0.980 | 0.18 | 0.179 | 1.12 | 1.117 |
| 48 | 0.99 | 0.991 | 0.10 | 0.103 | 1.06 | 1.057 |
| 60 | 0.995 | 0.995 | 0.06 | 0.059 | 1.03 | 1.030 |

The book behind this table (seed 20261210, 334,599 claims) has `sO/sC` = 2.40 at 12 months and a coefficient of variation of remaining development per open claim of 2.78 at 12 months. That coefficient of variation is itself noisy because sizes are heavy-tailed: it ranged from 2.39 to 2.59 over four other books of 500,000 claims. It rises with age as the open claims become fewer and larger.

## S0 open and closed claims, and the sign of the book factor's bias

`sO` and `sC` are the mean reported incurred of one open and one closed claim, `d` and `c` the mean remaining development per open and per closed claim, all in units of S, measured with the snapshot module on the S0 book above. The last column is the coefficient of `(o_book - o)` in the book factor's bias per reported claim. It is positive at every age in S0, so the book factor overstates development for an account with fewer open claims than the book and understates it for one with more.

| Age | sO | sC | sO/sC | d | c | f | (d - c)*S - (f - 1)*(sO - sC) | sign |
|---|---|---|---|---|---|---|---|---|
| 12 | 1.086 | 0.451 | 2.40 | 0.603 | 0.000 | 1.600 | 0.223 | positive |
| 24 | 1.469 | 0.581 | 2.53 | 0.546 | 0.000 | 1.249 | 0.325 | positive |
| 36 | 1.713 | 0.740 | 2.31 | 0.485 | 0.000 | 1.117 | 0.372 | positive |
| 48 | 1.918 | 0.844 | 2.27 | 0.443 | 0.000 | 1.057 | 0.381 | positive |
| 60 | 2.081 | 0.906 | 2.30 | 0.406 | 0.000 | 1.030 | 0.371 | positive |
| 72 | 2.157 | 0.945 | 2.28 | 0.398 | 0.000 | 1.017 | 0.378 | positive |
| 84 | 2.329 | 0.964 | 2.42 | 0.394 | 0.000 | 1.010 | 0.380 | positive |
| 96 | 2.596 | 0.975 | 2.66 | 0.363 | 0.000 | 1.006 | 0.354 | positive |
| 108 | 2.731 | 0.983 | 2.78 | 0.348 | 0.000 | 1.003 | 0.342 | positive |
| 120 | 2.803 | 0.989 | 2.83 | 0.284 | 0.000 | 1.002 | 0.280 | positive |

With `c = 0` and `r = 1`, the coefficient at an age is negative exactly when `sO/sC` exceeds `1 + d * F / (1 - F)`, which is 4.4 at the S0 values for 12 months. S15 is built to cross it:

| Age | sO | sC | sO/sC | d | c | f | (d - c)*S - (f - 1)*(sO - sC) | sign |
|---|---|---|---|---|---|---|---|---|
| 12 | 1.649 | 0.156 | 10.59 | 0.920 | 0.000 | 1.728 | -0.168 | negative |

From 24 months on S15's coefficient is positive again.

## Measured reporting pattern, open share and factors

Measured on one book per run as described under Conventions; ages in months.

### Counts reported, F

| Run | 12 | 24 | 36 | 48 | 60 |
|---|---|---|---|---|---|
| S0 | 0.851 | 0.951 | 0.980 | 0.991 | 0.995 |
| S14 | 0.851 | 0.951 | 0.980 | 0.991 | 0.995 |
| S13 | 0.851 | 0.951 | 0.980 | 0.991 | 0.995 |
| S1-low | 0.851 | 0.951 | 0.980 | 0.990 | 0.995 |
| S1-high | 0.851 | 0.951 | 0.980 | 0.990 | 0.995 |
| S2-low | 0.851 | 0.951 | 0.980 | 0.991 | 0.995 |
| S2-high | 0.851 | 0.951 | 0.980 | 0.991 | 0.995 |
| S7-low | 0.851 | 0.949 | 0.978 | 0.989 | 0.994 |
| S7-high | 0.851 | 0.945 | 0.972 | 0.984 | 0.990 |
| S8-low | 0.851 | 0.951 | 0.980 | 0.991 | 0.995 |
| S8-high | 0.851 | 0.951 | 0.980 | 0.991 | 0.995 |
| S3a-low | 0.851 | 0.951 | 0.980 | 0.991 | 0.995 |
| S3a-high | 0.851 | 0.951 | 0.980 | 0.991 | 0.995 |
| S3b-low | 0.851 | 0.951 | 0.980 | 0.991 | 0.995 |
| S3b-high | 0.851 | 0.951 | 0.980 | 0.991 | 0.995 |
| S11-low | 0.851 | 0.951 | 0.980 | 0.991 | 0.995 |
| S11-high | 0.851 | 0.951 | 0.980 | 0.991 | 0.995 |
| S4 | 0.851 | 0.951 | 0.980 | 0.991 | 0.995 |
| S5 | 0.851 | 0.951 | 0.980 | 0.991 | 0.995 |
| S6 | 0.851 | 0.951 | 0.980 | 0.991 | 0.995 |
| S12 | 0.851 | 0.951 | 0.980 | 0.991 | 0.995 |
| S9 | 0.851 | 0.950 | 0.980 | 0.990 | 0.995 |
| S10 | 0.943 | 0.997 | 1.000 | 1.000 | 1.000 |
| S15 | 0.851 | 0.951 | 0.980 | 0.991 | 0.995 |
| S0-spread-low | 0.851 | 0.951 | 0.980 | 0.991 | 0.995 |
| S0-spread-high | 0.851 | 0.951 | 0.980 | 0.991 | 0.995 |
| S0-exposure-error | 0.851 | 0.951 | 0.980 | 0.991 | 0.995 |
| T0 | 0.851 | 0.951 | 0.980 | 0.991 | 0.995 |

### Open share of reported claims

| Run | 12 | 24 | 36 | 48 | 60 |
|---|---|---|---|---|---|
| S0 | 0.446 | 0.294 | 0.179 | 0.103 | 0.059 |
| S14 | 0.446 | 0.294 | 0.179 | 0.103 | 0.059 |
| S13 | 0.446 | 0.294 | 0.179 | 0.103 | 0.059 |
| S1-low | 0.445 | 0.294 | 0.178 | 0.103 | 0.059 |
| S1-high | 0.447 | 0.295 | 0.179 | 0.103 | 0.059 |
| S2-low | 0.446 | 0.294 | 0.179 | 0.103 | 0.059 |
| S2-high | 0.446 | 0.294 | 0.179 | 0.103 | 0.059 |
| S7-low | 0.443 | 0.291 | 0.178 | 0.103 | 0.060 |
| S7-high | 0.439 | 0.288 | 0.176 | 0.103 | 0.061 |
| S8-low | 0.451 | 0.299 | 0.183 | 0.106 | 0.061 |
| S8-high | 0.461 | 0.311 | 0.193 | 0.113 | 0.066 |
| S3a-low | 0.432 | 0.267 | 0.153 | 0.086 | 0.049 |
| S3a-high | 0.416 | 0.234 | 0.135 | 0.081 | 0.050 |
| S3b-low | 0.575 | 0.351 | 0.219 | 0.129 | 0.075 |
| S3b-high | 0.678 | 0.446 | 0.299 | 0.195 | 0.127 |
| S11-low | 0.446 | 0.294 | 0.179 | 0.103 | 0.059 |
| S11-high | 0.446 | 0.294 | 0.179 | 0.103 | 0.059 |
| S4 | 0.446 | 0.294 | 0.179 | 0.103 | 0.059 |
| S5 | 0.446 | 0.294 | 0.179 | 0.103 | 0.059 |
| S6 | 0.446 | 0.294 | 0.179 | 0.103 | 0.059 |
| S12 | 0.445 | 0.292 | 0.177 | 0.103 | 0.060 |
| S9 | 0.545 | 0.350 | 0.215 | 0.126 | 0.073 |
| S10 | 0.248 | 0.032 | 0.005 | 0.001 | 0.000 |
| S15 | 0.351 | 0.191 | 0.118 | 0.069 | 0.040 |
| S0-spread-low | 0.446 | 0.294 | 0.179 | 0.103 | 0.059 |
| S0-spread-high | 0.446 | 0.294 | 0.179 | 0.103 | 0.059 |
| S0-exposure-error | 0.446 | 0.294 | 0.179 | 0.103 | 0.059 |
| T0 | 0.511 | 0.359 | 0.212 | 0.120 | 0.067 |

### Incurred factor to ultimate, f

| Run | 12 | 24 | 36 | 48 | 60 |
|---|---|---|---|---|---|
| S0 | 1.600 | 1.249 | 1.117 | 1.057 | 1.030 |
| S14 | 1.566 | 1.288 | 1.152 | 1.080 | 1.043 |
| S13 | 1.165 | 1.050 | 1.022 | 1.010 | 1.005 |
| S1-low | 1.609 | 1.248 | 1.115 | 1.055 | 1.029 |
| S1-high | 1.609 | 1.253 | 1.117 | 1.060 | 1.031 |
| S2-low | 1.601 | 1.250 | 1.117 | 1.057 | 1.030 |
| S2-high | 1.601 | 1.251 | 1.117 | 1.057 | 1.030 |
| S7-low | 1.667 | 1.297 | 1.147 | 1.078 | 1.043 |
| S7-high | 1.743 | 1.343 | 1.188 | 1.115 | 1.073 |
| S8-low | 1.651 | 1.276 | 1.132 | 1.066 | 1.035 |
| S8-high | 1.765 | 1.332 | 1.164 | 1.084 | 1.046 |
| S3a-low | 1.580 | 1.224 | 1.100 | 1.049 | 1.027 |
| S3a-high | 1.548 | 1.203 | 1.092 | 1.048 | 1.028 |
| S3b-low | 1.600 | 1.249 | 1.117 | 1.057 | 1.030 |
| S3b-high | 1.600 | 1.249 | 1.117 | 1.057 | 1.030 |
| S11-low | 1.596 | 1.248 | 1.116 | 1.057 | 1.030 |
| S11-high | 1.596 | 1.248 | 1.116 | 1.057 | 1.030 |
| S4 | 1.844 | 1.342 | 1.157 | 1.077 | 1.040 |
| S5 | 0.969 | 0.936 | 0.958 | 0.975 | 0.986 |
| S6 | 1.599 | 1.245 | 1.113 | 1.054 | 1.028 |
| S12 | 1.599 | 1.250 | 1.116 | 1.058 | 1.031 |
| S9 | 1.606 | 1.254 | 1.117 | 1.057 | 1.030 |
| S10 | 1.226 | 1.015 | 1.002 | 1.001 | 1.000 |
| S15 | 1.728 | 1.312 | 1.145 | 1.073 | 1.038 |
| S0-spread-low | 1.600 | 1.251 | 1.118 | 1.058 | 1.031 |
| S0-spread-high | 1.569 | 1.249 | 1.122 | 1.061 | 1.032 |
| S0-exposure-error | 1.600 | 1.249 | 1.117 | 1.057 | 1.030 |
| T0 | 1.578 | 1.282 | 1.143 | 1.075 | 1.040 |

## Measured development per open claim and its split

The remaining development of an open claim is its true ultimate minus its incurred at the valuation date. The split row gives the share of all remaining development, at that age, carried by claims already reported (open and closed); the rest belongs to claims not yet reported. The coefficient of variation is left out for S13 and S5, whose mean development is near zero or negative.

### Mean remaining development per open claim, d (units of S)

| Run | 12 | 24 | 36 | 48 | 60 |
|---|---|---|---|---|---|
| S0 | 0.603 | 0.546 | 0.485 | 0.443 | 0.406 |
| S14 | 0.564 | 0.628 | 0.641 | 0.636 | 0.616 |
| S13 | -0.012 | 0.004 | 0.011 | 0.005 | -0.007 |
| S1-low | 0.605 | 0.538 | 0.479 | 0.425 | 0.391 |
| S1-high | 0.616 | 0.546 | 0.482 | 0.457 | 0.424 |
| S2-low | 0.602 | 0.548 | 0.486 | 0.442 | 0.407 |
| S2-high | 0.600 | 0.548 | 0.486 | 0.441 | 0.409 |
| S7-low | 0.591 | 0.535 | 0.487 | 0.462 | 0.430 |
| S7-high | 0.580 | 0.527 | 0.477 | 0.470 | 0.442 |
| S8-low | 0.621 | 0.569 | 0.510 | 0.469 | 0.436 |
| S8-high | 0.656 | 0.614 | 0.557 | 0.516 | 0.486 |
| S3a-low | 0.601 | 0.536 | 0.475 | 0.433 | 0.425 |
| S3a-high | 0.588 | 0.547 | 0.487 | 0.454 | 0.436 |
| S3b-low | 0.468 | 0.457 | 0.396 | 0.353 | 0.320 |
| S3b-high | 0.397 | 0.359 | 0.290 | 0.233 | 0.188 |
| S11-low | 0.599 | 0.543 | 0.482 | 0.441 | 0.404 |
| S11-high | 0.599 | 0.543 | 0.482 | 0.442 | 0.405 |
| S4 | 0.821 | 0.745 | 0.663 | 0.610 | 0.567 |
| S5 | -0.469 | -0.411 | -0.361 | -0.343 | -0.342 |
| S6 | 0.602 | 0.536 | 0.466 | 0.417 | 0.372 |
| S12 | 0.603 | 0.551 | 0.484 | 0.447 | 0.420 |
| S9 | 0.497 | 0.463 | 0.402 | 0.357 | 0.332 |
| S10 | 0.549 | 0.397 | 0.277 | 0.393 | 0.516 |
| S15 | 0.920 | 1.047 | 0.922 | 0.852 | 0.792 |
| S0-spread-low | 0.597 | 0.547 | 0.488 | 0.448 | 0.423 |
| S0-spread-high | 0.579 | 0.551 | 0.511 | 0.479 | 0.431 |
| S0-exposure-error | 0.603 | 0.546 | 0.485 | 0.443 | 0.406 |
| T0 | 0.504 | 0.504 | 0.507 | 0.507 | 0.497 |

### Standard deviation of remaining development per open claim (units of S)

| Run | 12 | 24 | 36 | 48 | 60 |
|---|---|---|---|---|---|
| S0 | 1.68 | 1.83 | 1.83 | 2.02 | 1.88 |
| S14 | 1.73 | 1.82 | 1.87 | 1.91 | 1.78 |
| S13 | 1.72 | 1.88 | 1.86 | 2.06 | 1.95 |
| S1-low | 1.65 | 2.28 | 2.38 | 2.87 | 3.28 |
| S1-high | 1.77 | 1.95 | 1.89 | 2.00 | 2.63 |
| S2-low | 1.71 | 1.81 | 2.01 | 2.27 | 1.98 |
| S2-high | 1.89 | 1.98 | 2.37 | 2.71 | 2.24 |
| S7-low | 1.54 | 1.80 | 2.03 | 2.01 | 1.92 |
| S7-high | 1.47 | 1.59 | 1.72 | 1.97 | 2.35 |
| S8-low | 1.64 | 1.78 | 1.77 | 1.94 | 1.81 |
| S8-high | 1.61 | 1.71 | 1.70 | 1.82 | 1.69 |
| S3a-low | 1.70 | 1.82 | 1.99 | 1.79 | 1.82 |
| S3a-high | 1.71 | 1.91 | 1.81 | 1.73 | 1.74 |
| S3b-low | 1.50 | 1.68 | 1.66 | 1.81 | 1.68 |
| S3b-high | 1.39 | 1.50 | 1.43 | 1.48 | 1.30 |
| S11-low | 1.68 | 1.82 | 1.83 | 2.01 | 1.88 |
| S11-high | 1.70 | 1.83 | 1.85 | 2.03 | 1.89 |
| S4 | 1.83 | 1.93 | 1.94 | 2.09 | 1.94 |
| S5 | 2.79 | 2.77 | 2.40 | 2.53 | 2.48 |
| S6 | 1.68 | 1.82 | 1.84 | 2.02 | 1.89 |
| S12 | 1.64 | 1.86 | 2.10 | 2.02 | 2.28 |
| S9 | 1.42 | 1.62 | 1.94 | 2.10 | 2.49 |
| S10 | 1.87 | 1.67 | 2.19 | 2.14 | 1.61 |
| S15 | 4.43 | 2.73 | 3.16 | 3.54 | 3.63 |
| S0-spread-low | 0.91 | 1.00 | 1.04 | 1.09 | 1.11 |
| S0-spread-high | 2.83 | 3.02 | 2.95 | 3.43 | 2.87 |
| S0-exposure-error | 1.68 | 1.83 | 1.83 | 2.02 | 1.88 |
| T0 | 1.25 | 1.26 | 1.27 | 1.29 | 1.24 |

### Coefficient of variation of remaining development per open claim

| Run | 12 | 24 | 36 | 48 | 60 |
|---|---|---|---|---|---|
| S0 | 2.78 | 3.34 | 3.77 | 4.55 | 4.63 |
| S14 | 3.07 | 2.90 | 2.92 | 3.00 | 2.89 |
| S1-low | 2.72 | 4.25 | 4.96 | 6.75 | 8.38 |
| S1-high | 2.88 | 3.57 | 3.91 | 4.38 | 6.20 |
| S2-low | 2.83 | 3.30 | 4.14 | 5.13 | 4.86 |
| S2-high | 3.15 | 3.61 | 4.87 | 6.15 | 5.48 |
| S7-low | 2.60 | 3.37 | 4.16 | 4.35 | 4.47 |
| S7-high | 2.53 | 3.02 | 3.62 | 4.19 | 5.33 |
| S8-low | 2.65 | 3.12 | 3.48 | 4.14 | 4.15 |
| S8-high | 2.45 | 2.79 | 3.05 | 3.52 | 3.48 |
| S3a-low | 2.83 | 3.40 | 4.18 | 4.14 | 4.28 |
| S3a-high | 2.90 | 3.48 | 3.71 | 3.82 | 3.99 |
| S3b-low | 3.20 | 3.68 | 4.19 | 5.13 | 5.24 |
| S3b-high | 3.50 | 4.18 | 4.94 | 6.35 | 6.89 |
| S11-low | 2.80 | 3.35 | 3.80 | 4.57 | 4.65 |
| S11-high | 2.84 | 3.38 | 3.83 | 4.59 | 4.66 |
| S4 | 2.22 | 2.59 | 2.92 | 3.44 | 3.43 |
| S6 | 2.79 | 3.40 | 3.94 | 4.85 | 5.08 |
| S12 | 2.72 | 3.37 | 4.33 | 4.53 | 5.43 |
| S9 | 2.85 | 3.51 | 4.82 | 5.89 | 7.49 |
| S10 | 3.41 | 4.20 | 7.91 | 5.45 | 3.12 |
| S15 | 4.82 | 2.61 | 3.43 | 4.16 | 4.59 |
| S0-spread-low | 1.53 | 1.83 | 2.14 | 2.44 | 2.62 |
| S0-spread-high | 4.88 | 5.48 | 5.77 | 7.16 | 6.66 |
| S0-exposure-error | 2.78 | 3.34 | 3.77 | 4.55 | 4.63 |
| T0 | 2.48 | 2.51 | 2.51 | 2.55 | 2.49 |

### Share of remaining development carried by reported claims

| Run | 12 | 24 | 36 | 48 | 60 |
|---|---|---|---|---|---|
| S0 | 0.61 | 0.76 | 0.81 | 0.83 | 0.82 |
| S14 | 0.59 | 0.78 | 0.85 | 0.87 | 0.88 |
| S13 | -0.03 | 0.02 | 0.09 | 0.06 | -0.09 |
| S1-low | 0.61 | 0.76 | 0.81 | 0.83 | 0.82 |
| S1-high | 0.62 | 0.76 | 0.81 | 0.82 | 0.83 |
| S2-low | 0.61 | 0.76 | 0.81 | 0.83 | 0.82 |
| S2-high | 0.61 | 0.76 | 0.81 | 0.83 | 0.82 |
| S7-low | 0.56 | 0.64 | 0.66 | 0.65 | 0.63 |
| S7-high | 0.51 | 0.56 | 0.51 | 0.46 | 0.40 |
| S8-low | 0.63 | 0.78 | 0.83 | 0.85 | 0.84 |
| S8-high | 0.66 | 0.81 | 0.86 | 0.88 | 0.88 |
| S3a-low | 0.60 | 0.74 | 0.78 | 0.80 | 0.79 |
| S3a-high | 0.59 | 0.72 | 0.77 | 0.80 | 0.80 |
| S3b-low | 0.61 | 0.76 | 0.81 | 0.83 | 0.82 |
| S3b-high | 0.61 | 0.76 | 0.81 | 0.83 | 0.82 |
| S11-low | 0.61 | 0.76 | 0.81 | 0.83 | 0.81 |
| S11-high | 0.61 | 0.76 | 0.81 | 0.83 | 0.81 |
| S4 | 0.68 | 0.82 | 0.85 | 0.87 | 0.86 |
| S5 | 5.56 | 1.69 | 1.45 | 1.36 | 1.37 |
| S6 | 0.61 | 0.76 | 0.81 | 0.82 | 0.80 |
| S12 | 0.61 | 0.76 | 0.81 | 0.83 | 0.82 |
| S9 | 0.61 | 0.76 | 0.81 | 0.82 | 0.82 |
| S10 | 0.70 | 0.82 | 0.78 | 0.79 | 0.97 |
| S15 | 0.65 | 0.80 | 0.84 | 0.85 | 0.85 |
| S0-spread-low | 0.60 | 0.76 | 0.81 | 0.83 | 0.82 |
| S0-spread-high | 0.61 | 0.77 | 0.82 | 0.84 | 0.82 |
| S0-exposure-error | 0.61 | 0.76 | 0.81 | 0.83 | 0.82 |
| T0 | 0.60 | 0.78 | 0.84 | 0.86 | 0.87 |

### Mean remaining development per closed claim, c (units of S)

| Run | 12 | 24 | 36 | 48 | 60 |
|---|---|---|---|---|---|
| S0 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| S14 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| S13 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| S1-low | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| S1-high | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| S2-low | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| S2-high | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| S7-low | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| S7-high | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| S8-low | 0.020 | 0.010 | 0.006 | 0.004 | 0.002 |
| S8-high | 0.064 | 0.031 | 0.019 | 0.012 | 0.007 |
| S3a-low | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| S3a-high | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| S3b-low | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| S3b-high | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| S11-low | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| S11-high | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| S4 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| S5 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| S6 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| S12 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| S9 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| S10 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| S15 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| S0-spread-low | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| S0-spread-high | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| S0-exposure-error | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| T0 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |

### Mean ultimate of claims not yet reported, r (relative to S)

| Run | 12 | 24 | 36 | 48 | 60 |
|---|---|---|---|---|---|
| S0 | 0.98 | 0.95 | 0.97 | 1.00 | 1.09 |
| S14 | 0.99 | 0.97 | 0.99 | 1.02 | 1.04 |
| S13 | 0.98 | 0.95 | 0.97 | 1.00 | 1.09 |
| S1-low | 1.00 | 0.99 | 0.95 | 0.94 | 0.98 |
| S1-high | 0.97 | 1.00 | 1.01 | 1.07 | 1.06 |
| S2-low | 0.98 | 0.96 | 0.98 | 1.00 | 1.07 |
| S2-high | 0.99 | 0.97 | 0.99 | 0.99 | 1.05 |
| S7-low | 1.19 | 1.60 | 1.96 | 2.24 | 2.50 |
| S7-high | 1.41 | 2.04 | 2.73 | 3.40 | 3.94 |
| S8-low | 0.98 | 0.96 | 0.98 | 1.01 | 1.09 |
| S8-high | 0.98 | 0.96 | 0.98 | 1.00 | 1.07 |
| S3a-low | 0.98 | 0.95 | 0.97 | 1.00 | 1.09 |
| S3a-high | 0.98 | 0.95 | 0.97 | 1.00 | 1.09 |
| S3b-low | 0.98 | 0.95 | 0.97 | 1.00 | 1.09 |
| S3b-high | 0.98 | 0.95 | 0.97 | 1.00 | 1.09 |
| S11-low | 0.98 | 0.95 | 0.97 | 1.00 | 1.09 |
| S11-high | 0.98 | 0.95 | 0.97 | 1.00 | 1.09 |
| S4 | 0.98 | 0.95 | 0.97 | 1.00 | 1.09 |
| S5 | 0.98 | 0.95 | 0.97 | 1.00 | 1.09 |
| S6 | 0.98 | 0.95 | 0.97 | 1.00 | 1.09 |
| S12 | 0.98 | 0.95 | 0.97 | 1.00 | 1.09 |
| S9 | 0.98 | 0.98 | 0.99 | 1.01 | 1.03 |
| S10 | 0.98 | 1.07 | 0.89 | 1.10 | 0.18 |
| S15 | 0.98 | 0.97 | 1.02 | 1.08 | 1.14 |
| S0-spread-low | 0.99 | 0.97 | 0.98 | 1.00 | 1.07 |
| S0-spread-high | 0.96 | 0.93 | 0.96 | 1.00 | 1.11 |
| S0-exposure-error | 0.98 | 0.95 | 0.97 | 1.00 | 1.09 |
| T0 | 0.99 | 0.98 | 1.00 | 1.03 | 1.05 |

## True tail factors beyond 120 months

The incurred tail is total ultimate over total incurred at 120 months; the count tail is ultimate claim count over reported count at 120 months. The study's tail factor for each run is the value in this table. The claim CV is the coefficient of variation of ultimate per claim in the measured book, counting claims closed without payment.

| Run | Incurred tail beyond 120 | Count tail beyond 120 | Claims measured | Claim CV | Paid claims reopened |
|---|---|---|---|---|---|
| S0 | 1.0019 | 1.00044 | 334,599 | 3.61 | 0.000 |
| S14 | 1.0034 | 1.00044 | 334,599 | 2.34 | 0.000 |
| S13 | 0.9999 | 1.00044 | 334,599 | 3.61 | 0.000 |
| S1-low | 1.0025 | 1.00043 | 331,342 | 3.61 | 0.000 |
| S1-high | 1.0019 | 1.00045 | 318,272 | 3.62 | 0.000 |
| S2-low | 1.0019 | 1.00044 | 334,599 | 3.84 | 0.000 |
| S2-high | 1.0018 | 1.00044 | 334,599 | 4.37 | 0.000 |
| S7-low | 1.0055 | 1.00077 | 334,599 | 3.61 | 0.000 |
| S7-high | 1.0150 | 1.00203 | 334,599 | 3.61 | 0.000 |
| S8-low | 1.0023 | 1.00044 | 334,599 | 3.48 | 0.050 |
| S8-high | 1.0030 | 1.00044 | 334,599 | 3.24 | 0.149 |
| S3a-low | 1.0019 | 1.00044 | 334,599 | 3.61 | 0.000 |
| S3a-high | 1.0032 | 1.00044 | 334,599 | 3.61 | 0.000 |
| S3b-low | 1.0019 | 1.00044 | 334,599 | 3.61 | 0.000 |
| S3b-high | 1.0019 | 1.00044 | 334,599 | 3.61 | 0.000 |
| S11-low | 1.0019 | 1.00044 | 334,599 | 3.61 | 0.000 |
| S11-high | 1.0019 | 1.00044 | 334,599 | 3.61 | 0.000 |
| S4 | 1.0027 | 1.00044 | 334,599 | 3.61 | 0.000 |
| S5 | 0.9981 | 1.00044 | 334,599 | 3.61 | 0.000 |
| S6 | 1.0015 | 1.00044 | 334,599 | 3.61 | 0.000 |
| S12 | 1.0017 | 1.00044 | 334,599 | 3.61 | 0.000 |
| S9 | 1.0023 | 1.00042 | 478,070 | 3.50 | 0.000 |
| S10 | 1.0000 | 1.00000 | 334,599 | 3.61 | 0.000 |
| S15 | 1.0025 | 1.00044 | 334,599 | 4.77 | 0.000 |
| S0-spread-low | 1.0021 | 1.00044 | 334,599 | 1.95 | 0.000 |
| S0-spread-high | 1.0020 | 1.00044 | 334,599 | 6.26 | 0.000 |
| S0-exposure-error | 1.0019 | 1.00044 | 334,599 | 3.61 | 0.000 |
| T0 | 1.0034 | 1.00044 | 334,599 | 1.99 | 0.000 |

## Scoring and selection protocol

Fixed before the pilot and before any scored run. While the study pipeline was being debugged, before this section was committed, estimator errors were viewed on the first 30 scored books of S0 and of S14 (books 0 to 29, with untuned settings), on 30 further S0 books (books 1000 to 1029, ceilings only) and on 40 T0 books from a separate seed; nothing in this section was set or changed in response. Nothing in this section may change after results are seen; a reason to change it is reported instead.

### Runs, seeds and replicates

- Master seed 20261210. Each scored run has the fixed index in the run table above. Its replicate books draw their seeds from `SeedSequence(20261210, spawn_key=(run index, 0, book))`. Its calibration run is separate: claim-level parameters from `spawn_key=(run index, 1, 0)` (one book at 20 times the default exposure, plus a grid book with 50,000 claims at each relativity setting, at the 5th, 25th, 50th, 75th and 95th percentiles of each relativity the scenario varies), and 200 tuning books from `spawn_key=(run index, 1, 1, t)`. No scored book shares a stream with the calibration run.
- Default 1,000 replicate books per scored run. Books with an even index form the selection half and books with an odd index the reporting half. Selection reads only the selection half; the findings report both halves.
- Pilot: 100 books of S0, both modes. It measures, over all 100 books, the standard error of the band-2 cell score difference between `status` and `known-count` (the paired log ratio of their mean squared errors in that cell). Scaled by the square root of 100 over the planned book count, the larger of the two modes' values must be at most 0.005. If it is not, the book count rises in steps of 1,000 before any ranking is viewed; if more than 5,000 books per run would be needed, the study stops and reports. The pilot also measures time per book.

### What is scored

- Valuation at the end of accident year 10. The account rows are the five latest accident years (ages 12 to 60 months). Estimators see only the book's three triangles, the book's measured exposure, and the account rows. Truth is joined after estimation.
- Every estimator runs with $c = 0$, $r = 1$, credibility constant $K = 10$, the minimum book open-count support of 10, and the scenario's true tail factors for incurred and counts (measured on the calibration run). Settings for `status-severity` (the severity credibility constant $K_s$) and `status-regression` (the minimum number of accident years per step regression, $m_\text{min}$) are tuned per scenario on the calibration run's books, over the grids $K_s \in \{10, 30, 100, 300, 1000, 10^6\}$ and $m_\text{min} \in \{3, 4, 5, 6, 7, 8, 10\}$, by the lowest mean squared error of the five-year total in bands 2 to 25 in each mode. The calculator uses the values tuned on S0.
- Reported but never selected: the three ceilings (`oracle-status-book`, `oracle-status-account`, `oracle-case`, the last with 50 case-incurred bands per age); `status` at credibility constants 1, 3, 30 and 100 with exposure; and `status` calibrated at the true $c$ and $r$ by age from the calibration run.
- Two modes: without exposure (unreported counts pooled across the account's years) and with exposure (credibility unreported counts). Benchmarks that use the same inputs: without exposure, `book-factor`, `known-count`, `open-ratio`, `open-dollar` and the three blends; with exposure, those plus `theisen-hybrid`, `bornhuetter-ferguson`, `benktander` and `cape-cod`.
- Error is the estimate minus the realized ultimate, divided by the account's expected ultimate at book rates (expected claim count from its band, times the scenario's expected severity), on the five latest accident years combined.

### Selection rule

- A cell is one qualifying scenario at one strength and one size band of 25 or fewer expected claims a year (bands 2, 5, 10 and 25). Qualifying runs: S0, S14, S13, S1 low and high, S2 low and high, S7 low and high, S8 low and high: 11 runs and 44 cells.
- A candidate's cell score is the log of its mean squared error over `book-factor`'s in the cell, with both means taken over the selection-half books (each book's mean over the cell's accounts). Standard errors use the delta method over replicate-book means. The primary metric is the equal-weight mean of cell scores.
- The slope metric of an estimator in a run is the least-squares slope of signed error on the open-ratio stratum position, over accounts with at least one reported claim in bands 2 to 25. The open ratio is the account's open count over the open count the book's open share implies for its reported counts, both summed over its five years. Strata: [0, 0.25), [0.25, 0.5), [0.5, 0.75), [0.75, 1), [1, 1.25), [1.25, 1.5), [1.5, 2), 2 and above; each account sits at its stratum's mean open ratio. Accounts with no reported claim form their own stratum, reported but not used in the slope.
- A candidate (`status`, `status-severity`, `status-regression`) qualifies when all hold:
  1. it uses only calculator inputs and satisfies the zero-open, more-open and no-reported acceptance examples (tested in the code);
  2. its mean signed error over bands 2 to 25 combined in S0 is within 2% of expected ultimate in absolute value;
  3. its primary metric is below every same-input benchmark's by more than three standard errors of the paired difference;
  4. the magnitude of its slope metric is smaller than `known-count`'s by more than three standard errors in S0, and not larger by more than three standard errors in any other qualifying run.
- The qualifier with the lowest primary metric wins. Qualifiers within 0.02 of the best primary metric (about 2% in mean squared error) form a tie set, resolved in the order `status`, `status-severity`, `status-regression`.
- When no candidate qualifies in a mode, the calculator applies the benchmark with the lowest primary metric in that mode and states that no open-claim adjustment qualified. An estimator beats `book-factor` when its primary metric is below zero by more than three standard errors. If nothing beats `book-factor` in either mode, the calculator is not built.
- Stress runs (S3a, S3b, S11, S4, S5, S6, S12, S9, S10, S15) carry no veto. For each, at each strength, the findings report the winner's cell scores against `book-factor` and against `known-count` over bands 2 to 25. Where the winner is worse than `book-factor` by more than three standard errors, the condition becomes a stated limitation in the findings, the guide and the calculator's output.
