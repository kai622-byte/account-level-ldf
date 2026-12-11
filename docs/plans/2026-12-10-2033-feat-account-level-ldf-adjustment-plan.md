---
title: Account-Level LDF Adjustment - Plan
type: feat
date: 2026-12-10
deepened: 2026-12-10
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Account-Level LDF Adjustment - Plan

## Goal Capsule

- **Objective:** An actuary can take a book's three triangles and one account's 5-year history and get ultimate losses and ultimate claim counts for that account that reflect the account's own open and reported claims. The answer comes with a written derivation and with simulation evidence of where it holds and where it fails.
- **Means:** Split each account-year's future development by claim status and calibrate the pieces on the book (KTD1, KTD2), then let a claim-level simulation choose the estimator the calculator uses (KTD6).
- **Authority:** The Product Contract's requirements govern behavior. Key Technical Decisions govern mechanism within them. Once U3 writes `docs/research/methodology.md`, that note governs formulas; where it corrects a formula in this plan, the note wins and records the correction.
- **Execution profile:** Code, one pull request, units in dependency order. Research and simulation land before the calculator.
- **Stop conditions:**
  - A numerical check of a proved result fails and the proof cannot be corrected: stop and report. Do not loosen the check.
  - No estimator beats `book-factor` under KTD6, with or without exposure: deliver U1 through U9, skip U10 and U11, and report.
  - Real book or account data is never committed. Only simulated data enters the repository.
- **Finishing:** The executor completes every unit the stop conditions leave in scope and opens the pull request. The user reads `docs/research/simulation-findings.md` before merging.

---

## Product Contract

### Summary

Build the research and the tool for developing one account's losses with factors taken from a much larger book. The work produces a checked literature review, a derivation with proofs, a simulated claim-snapshot database that scores candidate adjustments against known ultimates, and a local calculator that applies the adjustment the simulation selects.

### Problem Frame

Loss development factors are fitted on triangles that aggregate tens of accounts. The age-to-ultimate factor at a given age is an average over the book's mix of claims at that age: some closed, some open, some not yet reported. A single account's mix differs from the book's by chance, and the difference grows as the account gets smaller. An account with ten reported claims and none open at age 12 has nothing left to develop on its known claims, yet the book factor loads it with the book's average open-claim development. At the same reported incurred, an account with more open claims than the book's share gets too little. How the error nets out across accounts also depends on how much incurred open and closed claims carry (P3).

The published literature stops short of this. Theisen (1990) applies book factors to an individual risk and splits development into reported-claim and not-yet-reported parts, but drives the reported part by the risk's known losses, not by its open claims. Lindholm and Zakrisson (2022) make expected future payments linear in the open claim count, but for a whole book and for payments, not incurred losses. No located source adjusts a book factor by an account's open-claim share, and none proves when the book factor is biased for a small account. The method has to be assembled and proved here.

### Key Decisions

- **Ultimate loss and ultimate count are the outputs; the factor is derived from them.** An account-year with no reported claims still has an expected ultimate, so a factor cannot be the primary number. Governs R8.
- **"A factor of 1 when no claims are open" applies to known claims only.** On an accident-year basis, claims not yet reported at age 12 still add to the ultimate, so the total factor is 1 plus their expected cost over reported incurred. Governs R3.
- **The calculator is built last, from what the simulation supports.** It applies the open-claim adjustment where the study qualifies one and the best-scoring benchmark where it does not. The user named the calculator as the hoped-for end result. Governs R9.

### Requirements

**Research and theory**

- R1. A literature review states what published actuarial work says about adjusting book development for an individual account's claim status, with each citation checked against its source and the gaps named.
- R2. A written derivation gives the expected ultimate loss and ultimate claim count of an account-year from its reported incurred, reported count and open count, with proofs and stated assumptions.
- R3. The derivation yields both stated intuitions as consequences: with no open claims the development on known claims is zero, and at a given reported incurred the ultimate rises with the open count. It also states which way the book factor errs across accounts, which follows the sign of the coefficient in P3.
- R4. Each proved result is confirmed numerically against simulated data.

**Simulation**

- R5. A simulated claim database records every claim's status and incurred value at successive valuation dates for a book of accounts, with each claim's true ultimate known.
- R6. The simulation aggregates to the three book triangles (reported incurred, open counts, reported counts) and to per-account histories in the form an actuary would hold.
- R7. The study scores candidate adjustments against true ultimates by account size and by open-claim share, and states which adjustment to use and the conditions under which it fails.

**Calculator**

- R8. The calculator takes the three book triangles and one account's history of up to ten years, five being typical, and returns ultimate loss and ultimate claim count per year and in total, with the adjusted factors beside the book factors.
- R9. The calculator applies the estimator the study supports for the inputs supplied, names it on screen, and needs only what an actuary holds: the three triangles, the account rows, and optional assumptions that are shown on screen.
- R10. The calculator shows how each ultimate splits into reported, development on open claims, development on closed claims and not-yet-reported claims, and warns when an input falls outside what the book supports.

### Acceptance Examples

- AE1. Zero open claims
  - **Covers:** R3
  - **Given:** an account-year at age 12 with 10 reported claims, 0 open, and no closed-claim load.
  - **When:** the status estimator runs.
  - **Then:** development on open claims is 0, and the loss factor equals 1 plus not-yet-reported cost over reported incurred.
- AE2. More open claims, higher factor
  - **Covers:** R3
  - **Given:** two account-years identical except for open counts of 2 and 6, at an age where development per open claim is positive.
  - **When:** the status estimator runs.
  - **Then:** the year with 6 open claims has the higher ultimate and the higher factor.
- AE3. No reported claims
  - **Covers:** R8
  - **Given:** an account-year with zero reported claims and positive exposure.
  - **When:** the calculator runs.
  - **Then:** ultimate loss and count are positive, and both factors show as not available.
- AE4. Book totals are preserved
  - **Covers:** R9
  - **Given:** account rows that add up to the book's cells for one age column, with exposure shares that add to 1 in each accident year and each account's unreported count set to its exposure share of the book's projected unreported count.
  - **When:** the status estimator runs on each row.
  - **Then:** the account ultimates sum to the book's chain-ladder ultimates for that column.

### Scope Boundaries

Not in this work:

- Prediction intervals or full reserve distributions for the account. The study reports empirical error by account size instead.
- Limit, deductible or layer adjustments. Book and account are assumed to be on one loss basis.
- Paid-loss methods and corrections for changing claim practice in the book's own triangles.
- Fitting to real triangles. The repository holds simulated data only.
- Hosting, accounts or multi-user access. The calculator runs on the user's machine.
- Tail curve fitting. Tail factors are an input with a default of 1.000.
- Valuation dates off the triangle's age grid, for the book's latest diagonal or for the account's rows.

Considered and not built:

- **Leave-one-out calibration when the account is a large share of the book.** Aggregate triangles cannot have one account removed. The calculator warns above a 20% share instead. Account-level book data would change this.
- **A floor of zero on development per open claim.** A floor breaks the book balance in AE4 and hides redundant case reserves. The value is shown with a warning instead.
- **Estimating the late-report severity relativity by default.** The column balance cannot separate it from open-claim development (P8). It stays a visible assumption unless the study shows the regression candidate recovers it.
- **Forcing account ultimates to tie to the book's ultimate for each accident year.** The calculator sees one account, and the per-year difference carries information about the book's own open claims. The difference is shown as a diagnostic.
- **A veto on the calculator when the adjustment loses in a stress scenario.** Conditions such as an account that closes claims more slowly than the book cannot be seen in the calculator's inputs, and the actuary knows whether they apply. The findings, the guide and the calculator state each such condition instead. Evidence that users apply the adjustment without reading the limits would change this.
- **A least-squares ceiling fitted on true ultimates.** No decision in this plan reads it.

#### Deferred to Follow-Up Work

- A fourth triangle of case outstanding dollars, so development can follow reserve size instead of open counts. The study measures what this would add (U8) before anyone builds it.
- Account valuation ages between the triangle's ages, by interpolation.
- The user's own selected age-to-ultimate factors in place of the fitted ones.
- Prediction intervals from the variance formula in P7.
- An Excel workbook version of the calculator.
- Calibrating the simulator to the user's real triangles.

### Open Questions

None blocks implementation. Each has the default the plan uses.

- Do the book's reported counts include claims closed without payment? Default: yes, with the same definition for the account.
- Are book and account losses on the same limit and deductible basis? Default: yes. The calculator asks for a basis label on each and prints both.
- Is the account reported by policy year? Default: an annual policy year is treated as an accident year of the same label, with a warning.
- Can a case outstanding or paid triangle be obtained? Default: no.
- Is an exposure measure available for both book and account? Default: optional, with a pooled fallback (KTD4).
- If no open-claim adjustment qualifies, should the calculator still ship with the best benchmark? Default: yes.
- Should a stress scenario be able to stop the calculator from applying the adjustment? Default: no. The condition is stated instead.
- Do the S0 targets resemble the user's book? Default: the generic targets. Shares reported, open shares and factors by age from the user's own triangles can replace them in `docs/research/simulation-parameters.md` before the full run.
- Do early case reserves in the user's book track final claim size, and how much more incurred does an open claim carry than a closed one at 12 months? Default: unknown, so selection is scored under both development regimes (S0 and S14) and S15 tests the reversal.

---

## Planning Contract

### Key Technical Decisions

- KTD1. **Estimate the ultimate as reported incurred, plus development per claim by status, plus an exposure-driven amount for unreported claims.** The formula is in High-Level Technical Design. Under Poisson claim arrivals the estimator is unbiased given the account's open and closed counts, and under A3 it is the expected ultimate given reported incurred as well (P2). The user's open-ratio rule is the special case in P4, exact per dollar of incurred and approximate per claim. Theisen's split of reported and not-yet-reported development and Lindholm and Zakrisson's linear-in-open-count structure are the published precedents for its two halves.
- KTD2. **Calibrate development per open claim by balancing each age column against the book's chain-ladder ultimates, in units of the accident year's ultimate severity.** Given the two assumptions in KTD3, the three triangles identify it, and the estimator applied to the book's own cells then returns the book's ultimates (P6). Severity units carry trend between accident years without a separate trend input. The weighting is the one the dollar balance requires, not the minimum-variance one.
- KTD3. **The late-report severity relativity and the closed-claim load are stated assumptions, defaulting to 1.0 and 0.** The column balance cannot separate them from open-claim development (P8). A wrong value leaves the book's column totals unchanged and is absorbed by the calibrated development per open claim in the direction P9 gives. The error falls on account-years whose open count is out of proportion to their unreported count, including every year with no reported claims. U8 measures it.
- KTD4. **Unreported claim counts come from exposure with credibility, not from each year's own reported count times a factor.** Under a Poisson process the unreported count is independent of the reported count (P1), and with uncertain account frequency the posterior is the credibility blend in P5. Murphy and McLennan (2006) and Theisen (1990) argue the same on practical grounds. Without exposure, the account's years are pooled, which assumes level exposure across them and applies no credibility.
- KTD5. **Build a custom Python claim simulator on one transaction log.** No Python claim simulator was found, and the R packages SynthETIC and SPLICE have no accounts and no reopening. The simulator copies their dependence choices: claim size is drawn first, settlement delay rises with size, and case estimates move through major and minor revisions timed off the settlement delay. It adds accounts and a reopening transition. Its parameters are fixed in `docs/research/simulation-parameters.md` before the first full study run, because settings such as reserve adequacy and the spread of development per open claim decide which candidate wins.
- KTD6. **The study decides what the calculator applies by a rule fixed here, before any result exists.** Several estimators survived research, which is why the choice is the study's deliverable (R7) and not a planning decision.
  - The rule runs twice, once with account exposure available and once without. Each loss estimator carries its own unreported count, so no separate rule selects a count estimator.
  - Scenarios have roles, listed in the scenarios table. In a qualifying scenario an account's open claims are exchangeable with the book's. A stress scenario breaks that or shifts the book. Stress scenarios set the stated limits and carry no veto.
  - A cell is one qualifying scenario at one strength and one size band of 25 or fewer expected claims a year. A candidate's score in a cell is the paired log ratio of its mean squared error to `book-factor`'s, on the ultimate loss of the five latest accident years combined. Error is the estimate minus the realized ultimate, divided by the account's expected ultimate at book rates. The primary metric is the equal-weight mean of cell scores.
  - The slope metric is the slope of mean signed error across strata of the account's open share relative to the book's. It measures what the open-claim adjustment exists to remove and carries far less noise than squared error.
  - A candidate qualifies when all of these hold. It uses only calculator inputs and satisfies AE1 through AE3. Its mean signed error over bands 2 to 25 combined is within 2% of expected ultimate in S0. It beats every benchmark that uses the same inputs on the primary metric by more than three standard errors. Its slope metric is smaller in magnitude than `known-count`'s by more than three standard errors in S0, and not larger by more than three standard errors in any other qualifying scenario.
  - The qualifier with the lowest primary metric wins. Qualifiers within 2% of the best form a tie set, resolved in this order: `status`, `status-severity`, `status-regression`.
  - When no candidate qualifies in a mode, the calculator applies the benchmark with the lowest primary metric in that mode and says that no open-claim adjustment qualified.
  - For each stress scenario the findings report the winner's error against `book-factor` and `known-count` at each strength. Where the winner is worse than `book-factor` by more than three standard errors, the condition becomes a stated limitation in the findings, the guide and the calculator's output.
  - Selection uses half of the replicate books. The findings report performance on the other half.
- KTD7. **One estimator interface serves the study and the calculator.** Every estimator takes the book calibration and one account row and returns a finite ultimate loss and count, recording any fallback it used. The calculator therefore runs the code the study scored.
- KTD8. **Benchmark formulas are implemented directly; `chainladder` is a test oracle only.** Bornhuetter-Ferguson, Benktander and Cape Cod are closed-form in the book factors at account-year level. `chainladder` 0.10.1 checks the book-level development factors in tests. It installed and ran on Python 3.15.2 but does not declare support for it, so it stays out of runtime code. Munich chain ladder is excluded because it needs a paid triangle.
- KTD9. **Feature-first layout, tests inside each feature folder.** Each feature under `src/ldf/features/` exposes a public entry and imports other features only through theirs. Cross-feature checks live in the top-level `tests/` folder. This follows the user's stated code-style defaults.
- KTD10. **The calculator is a computation feature plus a thin Streamlit page.** Streamlit 1.68 has file upload and editable tables and installs on Python 3.15. All validation and arithmetic sit behind the computation entry so they are tested without a browser.
- KTD11. **Python 3.15 managed by `uv`, with a committed lock file.** numpy 2.5, pandas 3.1, scipy 1.18, pytest 9.2 and hypothesis 6.170 all resolved from wheels on the local 3.15.2. pandas is on major version 3, so the lock keeps results reproducible.
- KTD12. **Scoring uses realized ultimates at a single valuation date, over replicate books from one master seed.**
  - Every claim is simulated to final closure. Estimators see only the triangles and account rows as of the valuation date.
  - A book has 80 accounts over 10 accident years: 25, 25, 10, 8, 6, 4 and 2 accounts in the bands of 2, 5, 10, 25, 50, 100 and 250 expected claims a year.
  - Account relativities are redrawn in every replicate book.
  - The default is 1,000 replicate books per scored run. A 100-book pilot on S0 measures the standard error of the band-2 cell score difference between `status` and `known-count`. Scaled by the square root of 100 over the planned count, it must be at most 0.5%. If it is not, the count rises in steps of 1,000 before any ranking is viewed, and the run stops and reports if more than 5,000 books per run would be needed.
  - Standard errors are computed over replicate-book means, because accounts in one book share one calibration.
  - Oracle parameters and every tuned setting come from a separate calibration run per scenario, with its own seed stream, frozen before scoring. Per-account oracle parameters are measured there on a grid of relativity settings, and `oracle-status-account` interpolates the grid to each account.

### High-Level Technical Design

#### Notation

For one account-year at valuation age `j`:

```text
n      reported claim count           O   open claim count         C = n - O   closed claim count
I      reported incurred loss         E   exposure (optional)
F(j)   share of ultimate claim counts reported by age j, from the book's reported-count triangle
S      book ultimate severity for the accident year: chain-ladder ultimate loss / ultimate count
d(j)   expected remaining development on a claim open at age j, in units of S
c(j)   expected remaining development on a claim closed at age j, in units of S (default 0)
r(j)   severity of claims reported after age j, relative to S (default 1.0)
M      expected count of claims not yet reported at age j
f(j)   book age-to-ultimate factor on incurred loss
sO(j), sC(j)   mean reported incurred of one open claim and of one closed claim at age j
```

#### Estimator (KTD1)

```text
ultimate count = n + M
ultimate loss  = I + d(j)*S*O + c(j)*S*C + r(j)*S*M
loss factor    = ultimate loss / I       shown as not available when I <= 0
count factor   = ultimate count / n      shown as not available when n = 0
```

#### Calibration on the book (KTD2)

For each age `j`, summing over the accident years `i` observed at that age, with `U_i` and `N_i` the book's chain-ladder ultimate loss and count:

```text
S_i  = U_i / N_i
d(j) = sum_i [ U_i - I_ij - c(j)*S_i*C_ij - r(j)*S_i*(N_i - n_ij) ]  /  sum_i [ S_i * O_ij ]
```

The balance holds for each age column across accident years. It does not hold along the latest diagonal, and the difference by accident year is shown as a diagnostic.

#### Unreported counts (KTD4)

For an account with years `y` at ages `j_y`:

```text
book frequency         q_y  = N_y(book) / E_y(book)
prior expected count   N0_y = q_y * E_y(account)
expected reported      A    = sum_y N0_y * F(j_y)
credibility            Z    = A / (A + K)
account relativity     g    = Z * (sum_y n_y / A) + (1 - Z)
unreported count       M_y  = g * N0_y * (1 - F(j_y))

without exposure:      M_y  = (1 - F(j_y)) * sum_y n_y / sum_y F(j_y)
```

`K` equals 1 over the squared coefficient of variation of account frequency around the book's. The default is 10, a coefficient of variation near 32%, and it is shown on screen. The open and closed split adds nothing about frequency beyond the reported count.

#### Results to prove

The assumptions each result needs are named once:

- A1. Claims of an account-year arrive as a Poisson process with rate proportional to exposure, spread within the year as the book's exposure is.
- A2. Claim paths (report age, status over time, incurred over time) are independent and identically distributed across claims and accounts, and independent of the arrival process.
- A3. Within each status class at age `j`, a claim's remaining development is mean-independent of its current incurred value.
- A4. Each account has one frequency relativity, gamma-distributed with mean 1, constant across its years and independent of severity and settlement.

| ID | Result | Needs | Proof route |
|---|---|---|---|
| P1 | Open, closed and unreported counts at any age are independent Poisson variables, and given the counts the claims in each class are independent draws from that class | A1, A2 | Marking theorem for Poisson processes, with marks that may depend on occurrence time |
| P2 | Given open and closed counts, with known frequency, expected ultimate minus reported incurred equals `d*S*O + c*S*C + r*S*M`. With A3 the same holds given reported incurred as well | A1, A2 | P1 plus linearity within each class |
| P3 | The book factor is unbiased for an account on average and biased given its counts, by the expression below | A1, A2 | Write `f(j)` as a mixture over status and subtract P2 |
| P4 | With no unreported claims and `c = 0`, the account factor minus 1 equals the book's excess times the ratio of severity-weighted open claims per dollar of incurred, account to book. It reduces to `(f - 1) * o / o_book` only when the account's reported incurred per claim equals the book's | A1, A2, volume-weighted book factors | Special case of P2 |
| P5 | With known frequency the expected unreported count does not depend on the reported count. Under A4 it is the credibility formula above. It tends to the pooled count as `K` falls to 0, which is the chain-ladder count for a one-year account, and to the exposure-based count as `K` grows | A1, A2, A4 | Gamma-Poisson posterior on the pooled reported counts |
| P6 | The estimator applied to rows that partition a book column returns the book's chain-ladder ultimates when each row's unreported count is its exposure share of the book's projected unreported count. With credibility relativities the column differs by an amount that is zero in expectation | KTD2 | Linearity of the estimator in additive quantities |
| P7 | Under A3, with `M` the true conditional mean, mean squared error of the book factor equals that of the status estimator plus the mean squared difference between the two. Given counts and known frequency, the variance of the remaining development is linear in `O`, `C` and `M` | A1 to A3 | Orthogonality of conditional expectation |
| P8 | For any `r(j)` and `c(j)`, at an age with positive book open count, the balance gives a `d(j)` that reproduces the column total. The balance therefore cannot separate the three. Separation needs variation across accident years in the open, closed and unreported mix, and its precision does not improve as the book grows | none | One equation against three unknowns per age |
| P9 | As the book grows, the calibrated `d(j)` tends to the true value plus the terms below for a wrong `c` or `r` | A1 to A3 | Law of large numbers on the calibration ratio |

Bias of the book factor per reported claim given the account's counts (P3), with `o = O/n`, `o_book` the book's open share and `n_bar` the account's expected reported count:

```text
[ (d - c)*S - (f - 1)*(sO - sC) ] * (o_book - o)   +   r*S*(1 - F)/F * (1 - n_bar/n)
```

Given `n`, the first term has standard deviation `|(d - c)*S - (f - 1)*(sO - sC)| * sqrt(o_book * (1 - o_book) / n)` per claim. It shrinks with the square root of the claim count, which is why the book factor serves the book and fails a ten-claim account. The `sO - sC` term is the part the book factor already corrects, because closed claims carry less incurred than open ones. When open claims carry several times the incurred of closed ones the coefficient turns negative, and the book factor then understates a zero-open account in total. Under the S0 targets at 12 months the turning point is a ratio near 4.3.

Limit of the calibrated development per open claim (P9), with starred values true:

```text
d(j)  ->  d* + (c* - c)*(1 - o_book)/o_book + (r* - r)*(1 - F)/(F * o_book)
```

With reopenings or more severe late reports left at the defaults, `d` is too high. A tail factor that is too low pushes `d` down at every age.

#### Claim status

```mermaid
stateDiagram-v2
  [*] --> Unreported: claim occurs
  Unreported --> Open: reported
  Open --> Closed: settled
  Closed --> Open: reopened
  Closed --> [*]: final at ultimate
```

#### Data flow

```mermaid
flowchart TB
  SC[Scenario and master seed] --> SIM[Claim simulator: transaction log and true ultimates]
  SIM --> SNAP[Valuation snapshots: status and incurred per claim per date]
  SNAP --> TRI[Book triangles: incurred, open count, reported count]
  SNAP --> ACC[Account histories]
  CALRUN[Separate calibration run] --> ORA[Claim-level parameters for oracle candidates]
  TRI --> CAL[Book calibration: factors, F, S, d]
  CAL --> EST[Estimators, one interface]
  ACC --> EST
  ORA --> EST
  EST --> SCORE[Scoring against true ultimates]
  SIM --> SCORE
  SCORE --> FIND[Findings and selected estimator]
  FIND --> CALC[Calculator]
  UP[Uploaded triangles and account rows] --> CALC
```

#### Candidates

| Name | Ultimate loss | Role |
|---|---|---|
| `book-factor` | `f(j) * I` | benchmark |
| `known-count` | KTD1 with the account's open share replaced by the book's, so only the unreported part differs from `book-factor` | benchmark |
| `theisen-hybrid` | `I + (f - 1)*P*I + (1 - 1/f)*(1 - P)*expected loss`, with `P` the book's share of development from reported claims | benchmark, needs exposure |
| `bornhuetter-ferguson`, `benktander`, `cape-cod` | standard forms on the book factor | benchmark, needs exposure |
| `open-ratio` | `I * (1 + (f(j) - 1) * o / o_book)` | benchmark, the user's rule per claim |
| `open-dollar` | `I` plus all book development at that age spread per open claim | benchmark, the user's rule per dollar |
| `blend` | a fixed weight between `status` and `book-factor`, one entry each at 0.25, 0.5 and 0.75 | benchmark. Shows how much of the adjustment to apply when accounts differ from the book |
| `status` | KTD1 with KTD2 and KTD4 | candidate |
| `status-severity` | `status` with `d`, `c` and `r` scaled by the account's credibility-weighted severity relativity | candidate |
| `status-regression` | KTD1 with `d`, `c` and `r` fitted by regressing each step's incurred change on open, closed and newly reported counts across accident years | candidate |
| `oracle-status-book` | KTD1 with true book-wide `d`, `c`, `r` and `F` | ceiling for the structure |
| `oracle-status-account` | KTD1 with each account's own true parameters | ceiling. Its gap to the book version measures how far accounts are from exchangeable |
| `oracle-case` | expected ultimate by age, status and case-reserve band, plus true-frequency unreported cost | ceiling. Shows what case outstanding would add |

Only candidates can qualify under KTD6. `open-ratio`, `open-dollar` and `blend` cannot satisfy AE1 or AE3, so they are scored as benchmarks. The study also reports the book count factor `n / F(j)`, the exposure-based count, the credibility blend in KTD4 and the pooled count against true ultimate counts.

#### Scenarios

| ID | What varies | Role | What it tests |
|---|---|---|---|
| S0 | Nothing. One claim process, case reserves that start low so `d` is clearly positive at ages 12 to 60, development that scales with current incurred | qualifying | The selection baseline |
| S14 | S0 with development added independently of current incurred | qualifying | Whether the winner depends on how early reserves track final size |
| S13 | Case reserves adequate at every age, so `d` is near zero | qualifying | Whether anything is left once reserves need no development |
| S1 | Account frequency relativities | qualifying | P5 and a default `K` that is wrong in both directions |
| S2 | Account severity relativities, with settlement delay following size relative to the account's mean | qualifying | Whether `status-severity` earns its extra input |
| S7 | Late-reported claims more severe | qualifying | Cost of running at `r = 1` against the true `r` |
| S8 | Reopenings | qualifying | Cost of running at `c = 0` against the true `c` |
| S3a | Account settlement speed, with the whole claim process stretched in time | stress | Open claims that carry proportionally more development |
| S3b | Account closure lag only. Claims stay open after development has finished | stress | Open claims that carry no development |
| S11 | Case reserve adequacy that differs by account | stress | Development per open claim that is not the book's |
| S4, S5, S6 | Case reserves deficient, redundant, and shifting over calendar time, book-wide | stress | Sign and stability of `d` |
| S12 | Closure rate shifting over calendar time, book-wide | stress | The known failure of open-count methods |
| S9 | One account holding 30% of the book, with the S3b closure lag | stress | Calibration contaminated by an unusual account |
| S10 | Fast reporting and settlement | stress | A line where the adjustment should matter little |
| S15 | Many claims closed without payment, so closed claims carry little incurred and the P3 coefficient is negative at 12 months | stress | Whether the direction of the book factor's error reverses |
| T0 | Homogeneous accounts, known frequency, development added independently of current incurred | theory | The assumptions of P1 to P7, for U9 only |

S1, S2, S7, S8, S3a, S3b and S11 each run at two stated strengths. S0 also runs three sensitivity checks: the spread of development per open claim at a low and a high setting, and account exposure measured with error. Those three are reported and are not cells. That makes about 27 scored runs, which `docs/research/simulation-parameters.md` lists with the cells marked. Size bands are set from simulator parameters and not from realized counts.

Targets for S0, which the simulated book must meet within 0.03 on shares and 10% on the factor's excess over 1:

| Age in months | Counts reported `F` | Open share of reported | Book incurred factor to ultimate |
|---|---|---|---|
| 12 | 0.85 | 0.45 | 1.60 |
| 24 | 0.95 | 0.30 | 1.25 |
| 36 | 0.98 | 0.18 | 1.12 |
| 48 | 0.99 | 0.10 | 1.06 |
| 60 | 0.995 | 0.06 | 1.03 |

With `r = 1` these imply that known claims carry about 60% of remaining development at 12 months and about 80% from 36 months, close to the shares Theisen reports for general liability. At 12 months an open claim carries about 2.5 times the incurred of a closed one, which keeps the P3 coefficient positive in S0. Severity has a coefficient of variation near 3. Remaining development per open claim has one near 2.5, with 1.5 and 4 as the low and high settings. The study's tail factor is each scenario's true expected development beyond the last age.

#### Calculator input handling

| Condition | Behavior |
|---|---|
| Triangles differ in accident years or ages | Block, naming the first mismatched label |
| Blank inside the observed region | Block. A zero is data |
| Open count negative or above reported count, book or account | Block, naming the cell |
| Account year absent from the book's accident years | Block. No severity exists to scale by |
| Account age below the first triangle age, or between triangle ages | Block |
| `(1 - F(j)) * r(j)` above 1, or rising with age | Block. The relativity implies more unreported loss than the ultimate holds |
| Account age above the last triangle age | Use last-age values and the tail, with a warning |
| Book open count at an age is zero or under 10 | Pool `d` with the adjacent earlier age and warn. Show the support beside each `d` |
| `d` negative | Keep the value and warn, showing the `r` in force |
| Reported incurred or count is zero | Return ultimates. Show the factor as not available |
| Ultimate below zero | Floor at zero and warn |
| Exposure given for the account but not the book | Use the pooled fallback and warn |
| No exposure and no reported claims in any year | Return zero unreported claims and warn |
| Account holds over 20% of the book's reported counts | Warn that the calibration is partly the account's own experience |
| Last age-to-age factor above 1.005 with tail 1.000 | Warn that a tail factor is probably needed |
| Policy-year account | Treat as accident-year-equivalent and warn |

### Assumptions

These were inferred from the request and not confirmed with the user.

- The calculator is a local Python tool reading CSV and Excel, not an Excel workbook or a hosted site.
- Only the three named triangles are available. No paid or case outstanding dollars.
- The account history may carry an exposure measure, and often will not.
- The simulated book is a generic long-tail casualty book, not calibrated to the user's lines.
- Point estimates are enough for a first version, with error by account size reported from the simulation.
- The book's reported counts include claims closed without payment, and the account's counts follow the same definition.
- Book and account losses share one limit and deductible basis.
- The account's years are accident years that appear in the book's triangles, with exposure spread within each year as the book's is.
- Success means the selected estimator beats the benchmarks for small accounts in the simulation, with the limits of that claim stated.

### Output Structure

```text
pyproject.toml
uv.lock
README.md
examples/
  book_triangles.xlsx
  book_incurred.csv
  book_open_counts.csv
  book_reported_counts.csv
  account_history.csv
docs/
  calculator-guide.md
  research/
    literature-review.md
    methodology.md
    simulation-parameters.md
    simulation-findings.md
    figures/
src/ldf/
  shared/
  features/
    simulator/
    snapshots/
    development/
    estimators/
    study/
    calculator/
tests/
  theory/
```

Each feature folder holds its public entry, its modules and a `tests/` folder.

### Sequencing

```mermaid
flowchart TB
  U1[U1 scaffold] --> U4[U4 simulator]
  U1 --> U6[U6 book calibration]
  U2[U2 literature review] --> U3[U3 methodology note]
  U3 --> U6
  U4 --> U5[U5 snapshots and triangles]
  U3 --> U7[U7 estimators]
  U6 --> U7
  U5 --> U8[U8 study and findings]
  U7 --> U8
  U5 --> U9[U9 numerical checks]
  U7 --> U9
  U8 --> U10[U10 calculator computation]
  U9 --> U10
  U10 --> U11[U11 calculator page and guide]
```

### Implementation Constraints

- No comments in code unless a formula needs a pointer to its result in `docs/research/methodology.md`. Names carry the meaning.
- A feature imports another feature only through its public entry. Shared types live in `src/ldf/shared/`.
- Every random draw comes from a generator spawned from the run's master seed. No global random state.

### Risks and Dependencies

| Risk | Effect | Response |
|---|---|---|
| An account's open claims are not exchangeable with the book's open claims at the same age | `status` gives each extra open claim development it may not carry | S3a, S3b and S11 measure it at two strengths. The findings give the strength at which the gain disappears, and the calculator prints the assumption |
| Loss scores are dominated by a few very large claims | "Three standard errors" is looser than it reads | Selection and reporting use separate halves of the replicates, and the findings show whether the selection holds on the reporting half |
| Development follows reserve size, not claim count (A3 fails) | One open claim reserved at 2,000,000 gets the same dollars as one at 5,000 | `oracle-case` measures the loss. A large gap moves the fourth triangle from deferred to recommended |
| `r`, `c` or the tail is set wrong | The calibrated `d` absorbs the error in the direction P9 gives | S7 and S8 report the error. All three stay visible inputs |
| The study rewards exposure-based unreported claims and the result is read as support for the open-claim adjustment | The calculator ships a method for the wrong reason | `known-count` isolates the two effects, and the slope metric in KTD6 scores the open-claim part alone |
| Results depend on the simulated case-reserve process | A winner in simulation may not win on real data | Parameters are fixed before the first full run (KTD5). S13 and S4 to S6 vary reserve adequacy, and S14 varies whether development scales with current incurred. Findings state they are conditional on the simulator |
| Squared error for small accounts is mostly noise no estimator can remove | Candidates look alike and a tie-break decides | Paired comparisons, the slope metric, the pilot in KTD12, and the reducible share reported per cell |
| Late ages rest on one or two accident years | `d` at the tail is set by the tail factor | Minimum-support pooling in U6, with support shown |
| Literature claims rest on abstracts for most sources | A cited result may be misstated | U2 reads the primary source for every result U3 relies on |
| The full study is large: 1,000 books across about 27 scored runs, each with a calibration run | A slow per-book pipeline makes the study impractical | U4 and U5 stay array-based, and the pilot measures time per book before the full run |
| `chainladder` does not declare Python 3.15 support | A test dependency may break | It is used only in tests (KTD8), and the lock pins it |

### Sources and Research

Read in full during planning:

- Theisen, "Individual Risk Loss Development", CAS Discussion Paper Program 1990, pp. 281-316. https://www.casact.org/sites/default/files/database/dpp_dpp90_90dpp281.pdf. The hybrid formula on pp. 286-287 weights known-loss and expected-loss IBNR by `Pk(t)`, the book-level share of development from reported claims, tabulated as 0.610, 0.709 and 0.787 at 21, 33 and 45 months for premises and operations. Open claims and claim status do not appear.
- Lindholm and Zakrisson, "A collective reserving model with claim openness", ASTIN Bulletin 52(1), 2022. https://www.cambridge.org/core/product/068A08620123B24400194ACB3F837207/core-reader. Expected payment in a period is `psi` times the open count at its start (eq. 4.4), and expected outstanding is linear in the open count and the reported count (eq. 5.8). It uses payments only, fits unreported claims from the count triangle, and says nothing about sub-portfolios.
- Friedland, "Estimating Unpaid Claims Using Basic Techniques", ch. 12. https://www.casact.org/library/studynotes/Friedland_estimating.pdf. The case outstanding factor is `(reported CDF - 1) * paid CDF / (paid CDF - reported CDF) + 1`. The text says it assumes IBNR is proportional to reported claims.
- Murphy and McLennan, "A Method for Projecting Individual Large Claims", CAS Forum Fall 2006. https://www.casact.org/sites/default/files/database/forum_06fforum_209.pdf. It projects unreported large claims from exposure and argues against scaling them by reported counts.

The Appendix lists the remaining sources with their verification status. Tooling facts in KTD5, KTD8, KTD10 and KTD11 were checked on 2026-12-10 against PyPI, CRAN and a local install on Python 3.15.2.

---

## Implementation Units

| Unit | Title | Primary files | Depends on |
|---|---|---|---|
| U1 | Project scaffold | `pyproject.toml`, `src/ldf/` | none |
| U2 | Literature review | `docs/research/literature-review.md` | none |
| U3 | Methodology note with proofs | `docs/research/methodology.md` | U2 |
| U4 | Claim simulator | `src/ldf/features/simulator/`, `docs/research/simulation-parameters.md` | U1 |
| U5 | Valuation snapshots, triangles and account histories | `src/ldf/features/snapshots/` | U4 |
| U6 | Book development and status calibration | `src/ldf/features/development/` | U1, U3 |
| U7 | Estimators | `src/ldf/features/estimators/` | U3, U6 |
| U8 | Study harness and findings | `src/ldf/features/study/`, `docs/research/simulation-findings.md` | U5, U7 |
| U9 | Numerical checks of the proved results | `tests/theory/` | U5, U7 |
| U10 | Calculator computation and input contract | `src/ldf/features/calculator/` | U8, U9 |
| U11 | Calculator page, export and guide | `src/ldf/features/calculator/app.py`, `docs/calculator-guide.md` | U10 |

### U1. Project scaffold

- **Goal:** A `uv` project that installs, runs tests and lints, with the feature-first layout in place.
- **Requirements:** Supports all.
- **Dependencies:** none.
- **Files:** `pyproject.toml`, `uv.lock`, `.gitignore`, `README.md`, `src/ldf/__init__.py`, `src/ldf/shared/__init__.py`, `src/ldf/shared/types.py`.
- **Approach:** Follow KTD9 and KTD11. `src/ldf/shared/types.py` holds the triangle and account-row types every feature uses. Ignore the study's raw results folder in `.gitignore`.
- **Execution note:** This is packaging. Prefer an install and import check over unit coverage.
- **Test scenarios:** Test expectation: none -- scaffolding with no behavior.
- **Verification:** A fresh clone installs from the lock file, and the test and lint commands in the Verification Contract run clean.

### U2. Literature review

- **Goal:** A checked account of the published work and the gap this project fills.
- **Requirements:** R1.
- **Dependencies:** none.
- **Files:** `docs/research/literature-review.md`.
- **Approach:**
  1. Start from the Appendix map and group it as the map does.
  2. Read in full every mapped source that bears on the gap: development on known claims only, the split of reported and unreported development, conditioning on open or closed counts, and credibility between one risk and a collective. Read the primary source for every result U3 will rely on. Record page or equation references.
  3. Search again for the individual-risk sources the Appendix lists as not located.
  4. Mark each entry as read in full, read in part, or abstract only. Carry the citation corrections in the Appendix.
  5. State the gap as this review finds it. Planning found no source that adjusts a book factor by an account's open-claim share and none that proves sub-portfolio bias, on abstracts for most sources.
  6. Record the documented failure modes of conditioning on open counts.
- **Test scenarios:** Test expectation: none -- a document.
- **Verification:** Every source cited in `docs/research/methodology.md`, and every source bearing on the gap, appears here marked as read, with a reference a reader can follow. Sources that could not be read are listed as such, and the gap statement says what it rests on.

### U3. Methodology note with proofs

- **Goal:** The model, the estimator and proofs of P1 through P9, written so an actuary can check them.
- **Requirements:** R2, R3.
- **Dependencies:** U2.
- **Files:** `docs/research/methodology.md`.
- **Approach:**
  1. State A1 through A4 and the notation from High-Level Technical Design.
  2. Prove each result by the route in the results table, citing the published theorem each proof rests on.
  3. Derive the estimator, the calibration and the count credibility as corollaries (KTD1, KTD2, KTD4).
  4. Define how the per-step coefficients of `status-regression` chain into the to-ultimate `d`, `c` and `r` that KTD1 needs.
  5. State what each assumption excludes in practice, using the failure modes from U2.
  6. Include one worked example on a 3 by 3 book small enough to check by hand, and the two-claim example that separates the per-dollar and per-claim forms of P4. U6 and U9 reuse both as fixtures.
- **Execution note:** Write the note before U6 and U7 so the code implements the note's formulas and not the reverse.
- **Test scenarios:** Test expectation: none here. U9 checks every result.
- **Verification:** Each of P1 through P9 has a statement, its assumptions and a complete proof. AE1 and AE2 follow from P2 and P4 by a stated argument. The worked examples' numbers reproduce by hand.

### U4. Claim simulator

- **Goal:** A seeded simulator that writes one transaction log for a book of accounts, with each claim's true ultimate, from parameters fixed in a committed document.
- **Requirements:** R5.
- **Dependencies:** U1.
- **Files:** `src/ldf/features/simulator/__init__.py`, `src/ldf/features/simulator/scenario.py`, `src/ldf/features/simulator/event_log.py`, `src/ldf/features/simulator/tests/test_event_log.py`, `src/ldf/features/simulator/tests/test_scenarios.py`, `docs/research/simulation-parameters.md`.
- **Approach:** Follow KTD5. The log has one row per event with claim, account, time, event type, incurred, outstanding and cumulative paid. Every scenario in the scenarios table is a parameter set, not a code path. The parameter document fixes, for each scenario and strength:
  1. Severity distribution and its coefficient of variation.
  2. Reporting pattern and open share by age.
  3. Mean and spread of development per open claim by age, and whether it adds to or scales with current incurred.
  4. The split of development between known and unreported claims.
  5. The share of claims closed without payment.
  6. Whether settlement delay follows absolute size or size relative to the account's mean.
  7. Closure lag, reopening probability, account relativities and exposure measurement error.

  The document also lists every scored run with the KTD6 cells marked, and states `sO`, `sC` and the sign of the P3 coefficient by age for S0.
- **Test scenarios:**
  - The same scenario and master seed give an identical log, and a different seed gives a different one.
  - Mean claim counts by account-year match the Poisson mean within Monte Carlo tolerance over many replicates.
  - At every event, incurred is at least cumulative paid and outstanding is non-negative. At final closure, incurred equals cumulative paid.
  - Event times are ordered: occurrence, then report, then closure. Every reopening follows a closure and ends in another.
  - With reopening probability 0, no reopen event exists. With a positive probability, the reopened share matches it within tolerance.
  - In S0, settlement delay rises with claim size.
  - An account-year with no claims produces no rows and no error.
  - Each claim's true ultimate equals its final cumulative paid.
  - A large S0 book meets the S0 targets table within its stated tolerances.
  - In S3b a slow account's claims close later than a fast account's, while their incurred paths up to final value have the same timing.
  - In T0 a claim's remaining development is uncorrelated with its current incurred within each status class.
- **Verification:** A book of 80 accounts and 10 accident years simulates to ultimate fast enough for the replicate count in KTD12, the parameter document is committed, and the tests pass.

### U5. Valuation snapshots, triangles and account histories

- **Goal:** Turn a transaction log into the claim-snapshot database, the three book triangles and the per-account histories.
- **Requirements:** R5, R6.
- **Dependencies:** U4.
- **Files:** `src/ldf/features/snapshots/__init__.py`, `src/ldf/features/snapshots/valuation.py`, `src/ldf/features/snapshots/aggregate.py`, `src/ldf/features/snapshots/claim_parameters.py`, `src/ldf/features/snapshots/tests/test_valuation.py`, `src/ldf/features/snapshots/tests/test_aggregate.py`, `src/ldf/features/snapshots/tests/test_claim_parameters.py`.
- **Approach:** A snapshot row gives one claim's status and incurred value at one annual valuation date. Triangles and account histories are sums over snapshots. Account exposure is written with the scenario's measurement error. The claim-parameter module measures, by age, the share open, `sO` and `sC`, mean remaining development per open and per closed claim, mean ultimate of unreported claims, and mean ultimate by case-reserve band for `oracle-case`. It measures them from the separate calibration run in KTD12: book-wide, and per account on a grid of relativity settings by simulating a stated number of claims at each setting.
- **Test scenarios:**
  - A hand-built log of four claims gives the expected status and incurred at three valuation dates, covering unreported, open, closed and reopened.
  - Every book triangle cell equals the sum of the account histories for that accident year and age.
  - Reported counts never fall along a row, and open never exceeds reported.
  - At ultimate, open is zero and incurred equals the sum of true ultimates.
  - A claim reported exactly on a valuation date counts as reported at that date.
  - Claim-level parameters measured on the hand-built log equal the values computed by hand.
  - Parameters measured on the calibration run do not change when the scored books change.
  - The snapshot table reads back unchanged after being written to disk.
- **Verification:** For a simulated book, the triangles and account histories reconcile to the snapshots and the snapshots reconcile to the log.

### U6. Book development and status calibration

- **Goal:** From three triangles, produce everything an estimator needs: factors, reporting pattern, severities and development per open claim.
- **Requirements:** R2, R9, R10.
- **Dependencies:** U1, U3.
- **Files:** `src/ldf/features/development/__init__.py`, `src/ldf/features/development/factors.py`, `src/ldf/features/development/calibration.py`, `src/ldf/features/development/tests/test_factors.py`, `src/ldf/features/development/tests/test_calibration.py`.
- **Approach:** Volume-weighted all-year age-to-age factors with a tail input. The calibration follows KTD2 and KTD3 and returns diagnostics: open-count support per age, pooled ages, and the diagonal difference by accident year.
- **Test scenarios:**
  - Fitted factors on a published sample triangle equal `chainladder`'s volume-weighted factors to ten decimal places.
  - For every age column, the calibrated `d` reproduces the column total: reported incurred plus the three components, with unreported counts set to the projected `N_i - n_ij`, sums to the book's chain-ladder ultimates.
  - The 3 by 3 worked example from `docs/research/methodology.md` reproduces its `d` values.
  - An `r` large enough to make `d` negative returns the negative value with a warning and no floor.
  - An `r` with `(1 - F(j)) * r(j)` above 1 is rejected.
  - An age with zero book open claims pools with the adjacent earlier age, is flagged, and reports its residual as unallocated.
  - An age with fewer than 10 book open claims pools and is flagged.
  - A tail factor above 1 raises every age-to-ultimate factor and `d` recomputes.
  - Triangles with different labels are rejected, naming the first mismatch.
  - A blank inside the observed region is rejected, and a zero is accepted.
- **Verification:** On the worked example and the sample triangle, every calibration output matches its hand value, and the diagnostics list the open-count support for every age. U8 compares calibrated values with claim-level values on simulated books.

### U7. Estimators

- **Goal:** Every entry in the candidates table behind one interface.
- **Requirements:** R3, R7, R9.
- **Dependencies:** U3, U6.
- **Files:** `src/ldf/features/estimators/__init__.py`, `src/ldf/features/estimators/interface.py`, `src/ldf/features/estimators/status.py`, `src/ldf/features/estimators/counts.py`, `src/ldf/features/estimators/benchmarks.py`, `src/ldf/features/estimators/oracle.py`, `src/ldf/features/estimators/tests/test_status.py`, `src/ldf/features/estimators/tests/test_counts.py`, `src/ldf/features/estimators/tests/test_benchmarks.py`.
- **Approach:** Follow KTD1, KTD4 and KTD7. Each result carries the ultimate loss, the ultimate count, the component split and any fallback used. Ceiling candidates take claim-level parameters as a separate input that the calculator never has. The pooling rule for `status-regression` at ages with few accident years is tuned on the calibration run, not on scored books.
- **Test scenarios:**
  - Covers AE1. Ten reported, zero open, `c = 0`: open-claim development is 0 and the loss factor equals 1 plus unreported cost over reported incurred.
  - Covers AE2. Open counts of 2 and 6, all else equal: the second ultimate is higher by 4 times `d * S`.
  - Covers AE3. Zero reported claims with positive exposure: positive ultimates, factors not available.
  - Covers AE4. Account rows that partition a book column, with exposure-share unreported counts, sum to the book's chain-ladder ultimates for that column.
  - `known-count` and `status` return the same ultimate when the account's open share equals the book's.
  - On the two-claim example from the methodology note, `open-dollar` returns the true factor of 1.333 for an all-open account and `open-ratio` returns 1.5.
  - `theisen-hybrid` matches a hand calculation from Theisen's formula on a two-row example.
  - The account relativity tends to 1 as `K` grows and to reported over expected reported as `K` falls to 0.
  - Without exposure the pooled formula is used and the result records the fallback.
  - No exposure and no reported claims in any year: zero unreported claims and a warning.
  - Every entry returns finite numbers for `n = 0`, `I = 0`, `O = n`, `O = 0` and an age above the last triangle age.
  - A negative ultimate is floored at zero and flagged.
  - Bornhuetter-Ferguson, Benktander and Cape Cod match hand calculations on a two-row example.
  - A ceiling candidate refuses to run without claim-level parameters.
- **Verification:** All entries run on fixture account rows without error, and the candidates and benchmarks run from triangles and account rows alone.

### U8. Study harness and findings

- **Goal:** Run the scenarios, score every candidate, apply the selection rule and write the findings.
- **Requirements:** R7.
- **Dependencies:** U5, U7.
- **Files:** `src/ldf/features/study/__init__.py`, `src/ldf/features/study/runner.py`, `src/ldf/features/study/scoring.py`, `src/ldf/features/study/selection.py`, `src/ldf/features/study/report.py`, `src/ldf/features/study/tests/test_scoring.py`, `src/ldf/features/study/tests/test_selection.py`, `src/ldf/features/study/tests/test_runner.py`, `docs/research/simulation-findings.md`, `docs/research/figures/`.
- **Approach:** Follow KTD6 and KTD12. A run is a scenario set, a replicate count and a master seed, started from the command line. The pilot runs first and sets the replicate count. The findings report, by scenario, candidate, size band and age:
  1. Bias and root-mean-square error for single years and 5-year totals, with standard errors over replicate-book means.
  2. The slope metric, with account-years of zero reported claims as their own stratum.
  3. The reducible share per cell: 1 minus the oracle's mean squared error over `book-factor`'s.
  4. Count estimators against true ultimate counts.
  5. Calibrated `F` and `d` against the claim-level values, and against the P9 limit where `r` or `c` is set wrong.
  6. Error from running at `r = 1` and `c = 0` when the truth differs, and error against `K`.
  7. The gaps between `oracle-case`, `oracle-status-account` and `oracle-status-book`.
  8. For each stress scenario, the strength at which the winner stops beating `book-factor` and `known-count`, and the `blend` weight with the lowest error.
  9. The outcome of KTD6 with and without exposure: each qualifying condition, the estimator the calculator applies in each mode, the sign of the P3 coefficient by age, and the stated limitations.
- **Test scenarios:**
  - A smoke run of two scenarios and two replicates writes identical tables when rerun from the same master seed.
  - The results folder records the scenario parameters, the master seed, the commit and the hash of the parameter document.
  - Scoring three hand-built account-years gives the expected bias and root-mean-square error.
  - The paired log ratio of two candidates and its standard error over book means match a fixed example.
  - The slope metric on a constructed table with a known linear bias returns that slope.
  - Estimators receive no true ultimates. Scoring joins the truth after estimation.
  - Size bands come from simulator parameters, not realized counts.
  - On synthetic results tables the selection rule picks the expected candidate, resolves a tie set by the stated order, falls back to the best benchmark when no candidate qualifies, and reports that nothing beats `book-factor` when that is so.
  - A candidate whose slope is larger than `known-count`'s by less than three standard errors in a qualifying scenario other than S0 still qualifies.
  - Selection reads only the selection half of the replicates.
- **Verification:** The pilot meets its precision target or raises the replicate count, the full suite completes on the local machine, the findings regenerate from the results folder, and the document names the estimator the calculator applies in each mode or states that nothing beats `book-factor`.

### U9. Numerical checks of the proved results

- **Goal:** Confirm each of P1 through P9 independently of the proofs, with checks that can fail.
- **Requirements:** R4.
- **Dependencies:** U5, U7.
- **Files:** `tests/theory/test_simulated_results.py`, `tests/theory/test_algebra_results.py`, `docs/research/methodology.md`.
- **Approach:** P4, P6 and P8 are algebra and are checked on deterministic fixtures. P1, P2, P3, P5, P7 and P9 are checked on simulated data from T0 unless stated. Each simulated check uses a fixed seed, the claim-level parameters from the calibration run, and a stated maximum standard error so it cannot pass for lack of power. Each has a control case that must fail. An appendix to the methodology note records each check, its scenario, its tolerance and its control.
- **Test scenarios:**
  - P1. At one fixed exposure and age, open, closed and unreported counts are pairwise uncorrelated within three standard errors, and each has variance equal to its mean. Control: under S1 the reported and unreported counts are positively correlated.
  - P2. With claim-level parameters, the mean of true ultimate minus the status estimate is zero within three standard errors in every open-count stratum. Control: under S3b the mean rises with the open count.
  - P3. The mean error of `book-factor` by open-share stratum matches the bias expression. Control: the expression without the `sO - sC` term does not match.
  - P4. On the two-claim fixture the per-dollar form returns the true factor and the per-claim form does not. With reported incurred per claim equal to the book's, both agree.
  - P5. With fixed frequency the mean unreported count is flat in the reported count. With gamma relativities it follows the credibility formula. Control: the flat relation fails under S1.
  - P6. On a fixture, account rows with exposure-share unreported counts sum to the book's column ultimates, and rows with credibility relativities differ by the stated expression.
  - P7. The mean of the product of `book-factor` minus oracle and oracle minus truth is zero within three standard errors. Control: it is not zero under S0, where development scales with current incurred.
  - P8. On a fixture, two settings of `r` and `c` give the same book column totals and different ultimates for an account with no reported claims.
  - P9. On a large book calibrated at wrong `r` and `c`, the calibrated `d` matches the limit expression within tolerance.
- **Verification:** All nine checks pass and every control fails as stated. A failing check leads to a corrected proof or a corrected assumption in the note, never a widened tolerance.

### U10. Calculator computation and input contract

- **Goal:** One entry that takes parsed book and account inputs and returns results, diagnostics and warnings, using the selected estimators.
- **Requirements:** R8, R9, R10.
- **Dependencies:** U8, U9.
- **Files:** `src/ldf/features/calculator/__init__.py`, `src/ldf/features/calculator/inputs.py`, `src/ldf/features/calculator/compute.py`, `src/ldf/features/calculator/tests/test_inputs.py`, `src/ldf/features/calculator/tests/test_compute.py`, `examples/book_triangles.xlsx`, `examples/book_incurred.csv`, `examples/book_open_counts.csv`, `examples/book_reported_counts.csv`, `examples/account_history.csv`.
- **Approach:** Triangles are wide and cumulative, accident years down and ages in months across, one CSV each or three sheets of one workbook. The entry runs the estimator `docs/research/simulation-findings.md` names for each mode, with or without exposure, and exposes only the optional inputs those estimators need. Each result names the estimator in force and carries the stated limitations from KTD6. Behavior for each input condition follows the calculator input handling table. Example files come from a fixed-seed S0 simulation.
- **Test scenarios:**
  - Covers AE3 through the calculator entry. AE1 and AE2 hold through the entry in each mode where the status estimator is in force.
  - In a mode where a benchmark is in force, the result says that no open-claim adjustment qualified.
  - The example files produce the same ultimates as the study's estimator on the same simulated account.
  - Each row of the calculator input handling table has one test asserting its block or its warning.
  - Supplying exposure switches the estimator to the with-exposure winner, and the result names the estimator used.
  - The 5-year total factor equals total ultimate over total reported, not an average of yearly factors.
  - The component split sums to the ultimate for every row.
  - A workbook with three sheets and three separate CSV files give identical results.
  - One to ten account rows are accepted, and a duplicate year is rejected.
- **Verification:** Every condition in the input handling table is tested, and the example files run end to end.

### U11. Calculator page, export and guide

- **Goal:** A local page where the actuary uploads the triangles, enters the account rows and reads or exports the results.
- **Requirements:** R8, R10.
- **Dependencies:** U10.
- **Files:** `src/ldf/features/calculator/app.py`, `src/ldf/features/calculator/tests/test_app.py`, `docs/calculator-guide.md`, `README.md`.
- **Approach:** The page calls the U10 entry and holds no arithmetic. It shows the fitted factors and the calibration table with support per age before the account results, and prints every assumption in force with the results. The export is one workbook holding inputs, calibration, results and warnings. The guide explains each input and output and summarizes when the adjustment is unreliable, linking to the findings.
- **Execution note:** This is interface wiring. Use a headless page test if Streamlit's test harness supports file upload, otherwise a launch check with the example files.
- **Test scenarios:**
  - Loading the example files shows a results table whose numbers equal the U10 entry's output.
  - A file that fails validation shows the blocking message with the cell it names, and no results.
  - Changing `r`, `c` or `K` on the page changes the results and the assumptions printed with them.
  - The exported workbook contains the inputs, the calibration table, the results and the warnings shown on the page.
- **Verification:** The page launches locally, runs the example files, and exports a workbook that reproduces what was on screen.

---

## Verification Contract

U1 establishes these commands. The repository has none today.

| Gate | Command or check | Applies to |
|---|---|---|
| Install | `uv sync` from a fresh clone | all units |
| Tests | `uv run pytest` | U4 through U11 |
| Lint and format | `uv run ruff check .` and `uv run ruff format --check .` | all code units |
| Theory | The checks in `tests/theory/` pass and their controls fail as stated | U9 |
| Study smoke | A two-scenario, two-replicate run reruns to identical tables | U8 |
| Pilot | The 100-book S0 pilot meets the precision target in KTD12 or raises the replicate count | U8 |
| Full study | The full scenario suite completes and the findings regenerate from its results | U8 |
| Calculator | The page runs the example files and matches the computation entry | U10, U11 |

---

## Definition of Done

- `docs/research/literature-review.md`, `docs/research/methodology.md`, `docs/research/simulation-parameters.md` and `docs/research/simulation-findings.md` exist and agree with each other on notation and on the selected estimators.
- Every result P1 through P9 has a proof in the methodology note and a passing check with a failing control.
- The findings show the outcome of KTD6 with and without exposure and list the stated limitations.
- If the calculator is in scope, it runs the example files, names the estimator in force, satisfies AE3, satisfies AE1, AE2 and AE4 where the status estimator is in force, and handles every row of the input handling table as written.
- All gates in the Verification Contract pass.
- No real book or account data is in the repository.
- Code from candidates or approaches that were tried and dropped is removed, apart from candidates the findings report on.

| Unit | Done when |
|---|---|
| U1 | A fresh clone installs and the test and lint commands run |
| U2 | Every source the methodology cites is marked as read, with references |
| U3 | P1 through P9 are proved and the worked examples check by hand |
| U4 | The log is reproducible from a seed, S0 meets its targets, and the parameter document is committed |
| U5 | Triangles and account histories reconcile to snapshots and to the log |
| U6 | The column balance holds and factors match `chainladder` |
| U7 | All entries run through one interface and AE1 through AE4 pass |
| U8 | The pilot and full suite have run, findings are written, and the selection rule has an outcome |
| U9 | All nine checks pass and all controls fail |
| U10 | Every input condition is tested and the example files run |
| U11 | The page runs locally and its export reproduces the screen |

---

## Appendix

### Literature map

Status: **read** means the body was read during planning, **part** means opening sections, **abstract** means the bibliographic record and abstract only.

| Source | What it gives | Status |
|---|---|---|
| Theisen (1990), "Individual Risk Loss Development", CAS DPP. https://www.casact.org/sites/default/files/database/dpp_dpp90_90dpp281.pdf | Book factors applied to one risk, with reported-claim development on known losses and unreported development on expected losses | read |
| Lindholm and Zakrisson (2022), "A collective reserving model with claim openness", ASTIN Bulletin 52(1). https://www.cambridge.org/core/product/068A08620123B24400194ACB3F837207/core-reader | Payments linear in open counts, with closing and reopening, fitted from aggregate counts | read |
| Friedland (2010), "Estimating Unpaid Claims Using Basic Techniques", ch. 12. https://www.casact.org/library/studynotes/Friedland_estimating.pdf | Case outstanding development technique and its stated limits | read |
| Murphy and McLennan (2006), "A Method for Projecting Individual Large Claims", CAS Forum. https://www.casact.org/sites/default/files/database/forum_06fforum_209.pdf | Unreported large claims driven by exposure, not reported counts | read |
| Schlemmer and Tarkowski (2013), "Reserving in Two Steps", CAS E-Forum. https://www.casact.org/pubs/forum/13fforum/15-Schlemmer-Tarkowski.pdf | Separate triangles for development on known claims and for newly reported claims | part |
| Brosius (1993), "Loss Development Using Credibility", CAS study note. https://casact.org/sites/default/files/database/studynotes_brosius6.pdf | Least-squares line between the multiplicative and additive methods | part |
| Korn (2015), "A Frequency-Severity Stochastic Approach to Loss Development", CAS E-Forum. https://www.casact.org/pubs/forum/15spforum/korn.pdf | Claim-level model that conditions open claims on time open | part |
| Taylor and Xu (2016), "An Empirical Investigation of the Value of Claim Closure Count Information to Loss Reserving", Variance 10(1). https://www.casact.org/sites/default/files/2021-07/Empirical-Investigation-Taylor-Xu.pdf | Count-based models help when closure rates change and add little when counts are erratic | part |
| Bladt and Pittarello (2025), "Individual claims reserving using the Aalen-Johansen estimator", ASTIN Bulletin 55(1). https://www.cambridge.org/core/product/38EE623E8A2056A238CFDE0D385A8792/core-reader | Open claims as right-censored observations, no reopening | part |
| Richman and Wuthrich (2026), "From Chain-Ladder to Individual Claims Reserving", arXiv 2602.15385. https://arxiv.org/html/2602.15385v1 | Open or closed status as a covariate that chain ladder cannot use | part |
| Badescu, Lin and Tang, "A Marked Cox Model for IBNR Claims", arXiv 1512.06273. https://ar5iv.labs.arxiv.org/html/1512.06273 | Reported and unreported counts are dependent when the claim rate is random | part |
| Norberg (1993), "Prediction of Outstanding Liabilities in Non-Life Insurance", ASTIN Bulletin 23(1). https://www.casact.org/library/astin/vol23no1/95.pdf | Settled, reported and unreported claims as independent marked Poisson processes | abstract |
| Hesselager (1994), "A Markov Model for Loss Reserving", ASTIN Bulletin 24(2). https://www.casact.org/library/astin/vol24no2/183.pdf | Claim status as a Markov chain with reserve formulas | abstract |
| Wahl, Lindholm and Verrall (2019), "The collective reserving model", Insurance: Mathematics and Economics 87. https://econpapers.repec.org/RePEc:eee:insuma:v:87:y:2019:i:c:p:34-50 | Aggregate reserve estimators derived from a claim-level Poisson model | abstract |
| Schnieper (1991), "Separating True IBNR and IBNER Claims", ASTIN Bulletin 21(1). https://www.casact.org/library/astin/vol21no1/111.pdf | Incremental split into new claims and change on known claims | abstract |
| Liu and Verrall (2009), "Predictive Distributions for Reserves Which Separate True IBNR and IBNER Claims", ASTIN Bulletin 39(1) | Uncertainty for the Schnieper split | abstract |
| Verrall, Nielsen and Jessen (2010), "Prediction of RBNS and IBNR Claims Using Claim Amounts and Claim Counts", ASTIN Bulletin 40(2). https://openaccess.city.ac.uk/id/eprint/3807/ | Count triangle used to split reported from unreported liabilities | abstract |
| Martinez-Miranda, Nielsen and Verrall (2012), "Double Chain Ladder", ASTIN Bulletin 42(1). https://openaccess.city.ac.uk/id/eprint/3805/ | Chain ladder on counts and payments together | abstract |
| Quarg and Mack (2004), "Munich Chain Ladder". https://www.casact.org/sites/default/files/2021-07/Munich-Chain-Ladder-Quarg-Mack.pdf | Development conditioned on the paid-to-incurred ratio, the nearest structural analogue | abstract |
| Berquist and Sherman (1977), "Loss Reserve Adequacy Testing", PCAS 64. https://casact.org/sites/default/files/database/proceed_proceed77_77123.pdf | Open counts move with closure speed and reserving practice | abstract |
| Adler and Kline (1988), "Evaluating Bodily Injury Liabilities Using a Claims Closure Model", CAS DPP. https://casact.org/sites/default/files/database/dpp_dpp88_88dpp001.pdf | Claims open at later ages are a more severe selected set | abstract |
| Fisher and Lange (1973), "Loss Reserve Testing: A Report Year Approach", PCAS 60. https://www.casact.org/pubs/proceed/proceed73/73189.pdf | Development on known claims only | abstract |
| Gisler and Wuthrich (2008), "Credibility for the Chain Ladder Reserving Method", ASTIN Bulletin 38(2) | Shrinking one triangle's factors toward a collective | abstract |
| Robbin (1986), "A Bayesian Credibility Formula for IBNR Counts", PCAS 73. https://www.casact.org/sites/default/files/database/proceed_proceed86_86129.pdf | Credibility for unreported claim counts | abstract |
| Bornhuetter and Ferguson (1972), "The Actuary and IBNR", PCAS 59. https://www.casact.org/pubs/proceed/proceed72/72181.pdf | Unreported losses from an expected ultimate, independent of reported | abstract |
| Hurlimann (2009), "Credible Loss Ratio Claims Reserves", ASTIN Bulletin 39(1). https://www.casact.org/sites/default/files/2021-03/7_Hurlimann.pdf | Optimal weights between chain ladder and Bornhuetter-Ferguson | abstract |
| Charpentier and Pigeon (2016), "Macro vs. Micro Methods in Non-Life Claims Reserving", Risks 4(2). https://mdpi.com/2227-9091/4/2/12 | Aggregate and claim-level Poisson models coincide, so any gain must come from status information | abstract |
| Huang, Wu and Zhou (2016), "Asymptotic behaviors of stochastic reserving: aggregate versus individual models", EJOR 249(2) | Variance ordering of individual, Bornhuetter-Ferguson and chain-ladder estimators | abstract |
| Okine, Frees and Shi (2022), "Joint model prediction and application to individual-level loss reserving", ASTIN Bulletin 52(1) | Payment history predicts settlement, against independence assumptions | abstract |
| Bettonville and others (2021), "Matrix calculation for ultimate and 1-year risk in the semi-Markov individual loss reserving model", Scandinavian Actuarial Journal | Moments of ultimate given claim state, from claim-level data | abstract |
| Avanzi, Taylor, Wang and Wong (2021), SynthETIC, arXiv 2008.05693; Avanzi, Taylor and Wang, SPLICE, arXiv 2109.04058 | Simulator design: size drives timing, major and minor case revisions | part |
| Gabrielli and Wuthrich (2018), "An Individual Claims History Simulation Machine", Risks 6(2). https://www.mdpi.com/2227-9091/6/2/29 | Reopening as a transition after closure | abstract |

Corrections found while checking citations:

- Adler and Kline is a 1988 Discussion Paper Program paper titled "Evaluating Bodily Injury Liabilities Using a Claims Closure Model". No 1978 version was found.
- Murphy and McLennan (2006) project known and unreported large claims separately. They do not develop open claims only.
- Sherman and Diss, "Estimating the Workers Compensation Tail", is PCAS 2005, with an earlier Forum version in Fall 2004.

Not located: Benktander (1976), Mack (2000) on the Benktander method, Hachemeister (1980), and any NCCI source on individual-risk loss development.
