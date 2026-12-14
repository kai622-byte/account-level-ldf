# Corrections and addenda

The [original protocol](simulation-parameters.md) and [generated findings](simulation-findings.md) are preserved. These notes do not change the original results, rule or calculator selection. The protocol still has SHA-256 `39d5df0651583d91fcb9cd8c9ad0e3445c39e6cd703974e6e4034130cdf9ae2e`.

## 13 December 2026

The [revised paper](../paper/paper.pdf) incorporates the corrections below. The [previous GitHub edition](https://github.com/kai622-byte/account-level-ldf/blob/b3c99acc30078c820f313e2988873a40546f224d/docs/paper/paper.pdf) remains available for comparison. Proposition numbers here follow the paper.

### What the proofs establish

- **Propositions 2 and 6.** At true parameters the adjustment estimates expected remaining development given the open and closed counts. Adding observed incurred gives a conditionally unbiased estimate of ultimate. A3 suffices for the stronger conditional mean given incurred as well. With shared frequency, condition on all years' status counts.
- **Propositions 3 and 4.** The open-share coefficient governs the effect of changing the mix at fixed count. Total bias also includes the reported-count term. The revised proof distinguishes the contribution of positive-count accounts from the mean conditional on a positive count and covers a zero threshold denominator.
- **Propositions 5 and 11.** A mixed column weights open counts by the corresponding accident year's severity. Exact calibration concerns the raw, unpooled column with positive support and allocations summing to projected unreported counts. Fitted credibility can change the mean discrepancy. See the two-account counterexample in P6 of the [methodology](methodology.md).
- **Propositions 7 to 10.** The revised text states moment and denominator conditions, gives the covariance term in the cost of blending, and distinguishes unrestricted from convex weights. The [detailed proof](adjustment-proof.md) and the paper distinguish algebra checked in Lean from assumptions about claims and fitted parameters.
- **Propositions 12 and 13.** The column total alone cannot separate the three loads. A unique least-squares split requires rank three. The earlier universal claim about its limiting distribution is withdrawn. The revised text specifies the conditions for the large-portfolio calibration limit.

### What the evidence establishes

The original 35.82% improvement over the portfolio factor without exposure was measured on the selection half. The reduction on the reporting half was 30.58%. Both are geometric comparisons of normalized mean squared errors. The revised paper also identifies the pilot reuse, corrects the description of the closed-form standard errors and compares statutory data for the same accident year across valuations.

A [separate replication](replication/report.md) repeated all 11 qualifying scenarios on 32 new master seeds. The rule chose `status` in 27 runs, tuned severity in one and the open-dollar fallback in four. Tuned severity's average advantage over `status` was below 0.2% and the paired intervals included zero. In S2-high, a scenario with persistent variation in expected **ultimate** loss per claim, it reduced test error by 7.19% without exposure and 7.20% with exposure. Its observable input is **reported incurred** per reported claim relative to the portfolio. This subgroup result is exploratory.

The fallback is ranked by error alone. In all three runs triggered by the S13 slope check, the fallback also failed that check on the selection sample. The rule was left intact so its original behavior can be evaluated. The calculator continues to use `status`.

## 11 December 2026

### Correction 1. The tail factors the study used

*Document: simulation-parameters.md, section "True tail factors beyond 120 months".*

The sentence "The study's tail factor for each run is the value in this table" is wrong. The table gives the tails measured on one book per run with seed 20261210, as the note's conventions say. The study used the tails measured on each run's own calibration book, which has a different seed. That is what the protocol section of the same note prescribes ("the scenario's true tail factors for incurred and counts (measured on the calibration run)"), what each run's `manifest.json` records as `tail_incurred` and `tail_count`, and what section 2 of the findings lists. For the baseline the study used 1.0021 and 1.00051 where the table states 1.0019 and 1.00044.

| Run | Incurred tail, stated | Incurred tail, used | Count tail, stated | Count tail, used |
|---|---|---|---|---|
| S0 | 1.0019 | 1.0021 | 1.00044 | 1.00051 |
| S14 | 1.0034 | 1.0034 | 1.00044 | 1.00044 |
| S13 | 0.9999 | 1.0007 | 1.00044 | 1.00051 |
| S1-low | 1.0025 | 1.0025 | 1.00043 | 1.00052 |
| S1-high | 1.0019 | 1.0019 | 1.00045 | 1.00055 |
| S2-low | 1.0019 | 1.0029 | 1.00044 | 1.00052 |
| S2-high | 1.0018 | 1.0023 | 1.00044 | 1.00041 |
| S7-low | 1.0055 | 1.0056 | 1.00077 | 1.00079 |
| S7-high | 1.0150 | 1.0189 | 1.00203 | 1.00209 |
| S8-low | 1.0023 | 1.0023 | 1.00044 | 1.00050 |
| S8-high | 1.0030 | 1.0025 | 1.00044 | 1.00050 |
| S3a-low | 1.0019 | 1.0035 | 1.00044 | 1.00051 |
| S3a-high | 1.0032 | 1.0106 | 1.00044 | 1.00048 |
| S3b-low | 1.0019 | 1.0028 | 1.00044 | 1.00047 |
| S3b-high | 1.0019 | 1.0026 | 1.00044 | 1.00052 |
| S11-low | 1.0019 | 1.0024 | 1.00044 | 1.00050 |
| S11-high | 1.0019 | 1.0032 | 1.00044 | 1.00048 |
| S4 | 1.0027 | 1.0034 | 1.00044 | 1.00047 |
| S5 | 0.9981 | 0.9987 | 1.00044 | 1.00044 |
| S6 | 1.0015 | 1.0021 | 1.00044 | 1.00046 |
| S12 | 1.0017 | 1.0020 | 1.00044 | 1.00051 |
| S9 | 1.0023 | 1.0026 | 1.00042 | 1.00044 |
| S10 | 1.0000 | 1.0000 | 1.00000 | 1.00000 |
| S15 | 1.0025 | 1.0030 | 1.00044 | 1.00048 |
| S0-spread-low | 1.0021 | 1.0023 | 1.00044 | 1.00044 |
| S0-spread-high | 1.0020 | 1.0028 | 1.00044 | 1.00048 |
| S0-exposure-error | 1.0019 | 1.0022 | 1.00044 | 1.00051 |

Stated values are the table's; used values are the manifests'. No result changes: the stored results were computed with the used values. Only the sentence describing the table is wrong.

### Correction 2. S3b-high in the findings' stress table

*Document: simulation-findings.md, sections 1 and 12.*

Section 1 lists the stress run S3b-high among the stated limitations: there the selected estimator still beats the book factor, $-0.519$ $(0.073)$, but is worse than `known-count` by $+0.033$ $(0.004)$. In the table of section 12 the column "Stated limitation" says "no" for S3b-high.

The two are computed from different tests. The column applies the protocol's test for stress runs, whether the winner is worse than `book-factor` by more than three standard errors, which S3b-high does not meet. The entry in section 1 comes from a second test, whether the winner is worse than `known-count` by more than three standard errors, which was added to the list of limitations when the findings were written and has no column in the table.

S3b-high is a stated limitation, as section 1, the calculator guide and the calculator's output say. The column in section 12 should be read as "worse than the book factor by more than three standard errors". No number changes.

### Note 3. The gain and account size

*Document: simulation-findings.md, "Reading the results".*

The findings read the baseline's reporting-half values, 14%, 14%, 23% and 34% of the book factor's mean squared error removed in bands 2, 5, 10 and 25, as "the gain grows with account size within the small bands". Step 7(f) of [adjustment-proof.md](adjustment-proof.md), added today, shows that with known parameters the share removed does not depend on the account's size. With the true parameters and all 1,000 books the stored values are 21%, 35%, 27% and 52% against 41% in closed form, with standard errors too large to show a trend ([closed-form.md](../paper/tables/closed-form.md)). The stored numbers stand. The reading that the gain grows with size is not supported.

### Addendum 4. Checks of the closed form

`uv run ldf-paper closed-form` checks steps 7 and 8 of the proof numerically. It was written after the protocol and after the study's results were seen, and it takes no part in the selection. It simulates the theory scenario T0 and the baseline S0 afresh, with seeds of its own (`MOMENT_SEED` 20261213 for the class moments, `ACCOUNT_SEED` 20261214 for the test accounts); T0 was never a scored run, so the study stored no T0 results to compare with. It also reads the stored results of S0, S2-low and S2-high without changing them.

### Addendum 5. Scenario R1, fitted to a real book

A scenario named R1 was added to the simulator's registry with the role `post-protocol`. It is the baseline with twelve parameters refitted, and the share of claims closed without payment reset, so that the reporting pattern, the open share and the case-incurred factors by age match the other liability occurrence triangle of The Travelers Indemnity Company's statutory statements for 2022 to 2025. The fit, its tolerances, how close it came and the scores are in [real-book/fitted-scenario.md](real-book/fitted-scenario.md); the fitted values are in [real-book/fitted-scenario.json](real-book/fitted-scenario.json).

- R1 was built after the protocol was fixed and after the study's results were seen.
- It is not a qualifying, stress or sensitivity run, it is not in the run list `RUN_ORDER`, the selection never reads it, and the report command does not include it. The 27 scored runs and their stored results are untouched.
- Its replicate books use the study's seeding scheme with a run index of their own (101), so no R1 book shares a random stream with a scored book. Its results are stored apart from the study's, under `results/fitted/`.
- It uses the same scoring code, the same estimators and settings, and tails from its own calibration book, as every scored run did.
- The targets come from a triangle whose claim counts are not on the basis of its loss amounts ([real-book/reconciliation.md](real-book/reconciliation.md)); the simulator's are. The fit matches three curves, not a claim process.

### Note 6. Portfolio and book

The paper, the methodology, the proof, the literature review, the calculator and its guide now say portfolio where they said book. The protocol and the findings are not reworded. The protocol's SHA-256 is recorded in every run's manifest and has to keep matching the file, and the findings are what the report command writes, which was left as it stood; the report still reproduces the committed findings byte for byte. In those two documents, and in the notes above, book means portfolio, and the estimators `book-factor` and `oracle-status-book` are the ones the other documents show as `portfolio-factor` and `oracle-status-portfolio`. The code's identifiers, command names and file names also keep book. No number, rule or result changes.
