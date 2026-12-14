# How often the account-level LDF estimator wins

**Keep the standard claim-status adjustment as the calculator default. Review the fallback rule before using it to select another default.** The same procedure selected the standard adjustment in 27 of 32 fresh runs. A severity adjustment tuned separately for each scenario more often produced the smallest error on unseen accounts, but its average advantage was under 0.2%. Using one fixed severity setting across all scenarios increased error by about 0.29%.

The earlier review correctly identified a change of winner with a different random seed. This larger study narrows that concern. The default was selected most of the time, and the potential average improvement from switching among the tested methods was small. A stronger case for severity adjustment emerged in a particular kind of portfolio.

[Interactive comparison](comparison.html) · [Individual decisions](seeds.csv) · [Reproduction guide](README.md)

## What won

The rule made the same decision for each seed with and without exposure data. The rightmost columns show which estimate had the lowest primary error on the separate test portfolios, regardless of qualification. These numbers describe 32 paired runs.

| Method | Rule selected | 95% interval for selection frequency | Lowest test error without exposure | Lowest test error with exposure |
|---|---:|---:|---:|---:|
| Standard status adjustment | 27/32 (84.4%) | 68.2–93.1% | 8 | 7 |
| Tuned status-severity | 1/32 (3.1%) | 0.6–15.7% | 24 | 25 |
| Open-dollar fallback | 4/32 (12.5%) | 5.0–28.1% | 0 | 0 |
| 75% blend | 0/32 | 0–10.7% | 0 | 0 |
| All remaining distinct estimates | 0/32 | 0–10.7% | 0 | 0 |

The standard row includes its exact tie with status-regression in the two test columns. Regression was never selected separately. All 352 scenario calibrations in both modes chose a ten-year minimum. No step in a ten-year triangle has ten observed year-to-year transitions. The regression estimate fell back to standard, with exact equality checked for every scored portfolio.

**Why the rankings differ.** Even before the independent test, severity had the lowest numerical error in 23 selection samples. Standard and severity both qualified in 19. In 18 of those 19, severity scored better, but its lead was inside the paper's 0.02 log-unit tie margin. The rule deliberately preferred standard. Standard alone with its regression equivalent qualified eight times, severity alone qualified once, and no candidate qualified four times. The selection frequency therefore measures how often the protocol would choose a method. It cannot establish how often that method predicts best.

## What choosing another method would cost

Each entry is the change in held-out normalized mean squared error (MSE) from **always using standard**. Negative values favor switching. Parentheses give the 95% interval for the average change. The last column counts runs with lower MSE than standard, in the same order as the two exposure columns.

| Alternative | Without exposure | With exposure | Better in 32 runs |
|---|---:|---:|---:|
| Severity tuned for each scenario | −0.17% (−0.39 to +0.06) | −0.18% (−0.41 to +0.05) | 24 / 25 |
| Severity fixed at the published S0 setting of 300 | +0.29% (+0.21 to +0.38) | +0.29% (+0.21 to +0.37) | 2 / 2 |
| Published rule, using each run’s selection | +0.14% (−0.01 to +0.29) | +0.15% (−0.01 to +0.31) | 1 / 1 |
| Open-dollar | +1.21% (+1.19 to +1.23) | +1.29% (+1.27 to +1.31) | 0 / 0 |
| 75% blend | +1.82% (+1.61 to +2.04) | +1.84% (+1.62 to +2.06) | 1 / 0 |
| Known-count | +2.75% (+2.71 to +2.78) | +2.75% (+2.72 to +2.78) | 0 / 0 |
| Traditional portfolio LDF | +48.89% (+47.81 to +49.98) | +49.01% (+47.93 to +50.10) | 0 / 0 |

**Using the traditional factor as denominator**, the standard adjustment reduced MSE by **32.84% without exposure and 32.89% with exposure**. Versus known-count the incremental reduction was 2.67% in each mode. Versus the 75% blend it was 1.79% and 1.81%. This last comparison now favors the full adjustment across the qualifying mix, although the study did not search over every possible blend weight.

**Reading the small severity advantage.** Keeping standard instead of using scenario-specific severity cost an estimated 0.17% and 0.18% in the two modes. Both intervals include zero. Without exposure, severity won 24 times but lost by as much as 1.79% in a single run. Pooling books across seeds inside each cell before taking ratios reduced its average advantage to 0.06% and 0.08%. Even choosing the best tested method after seeing each test sample would lower MSE by only 0.33% and 0.34% on average. This hindsight comparison is optimistic and limited to the tested methods.

Choosing the lowest selection-sample error without any safeguards reduced test MSE by 0.27% and 0.29% versus standard. That diagnostic ignores the separate goal of limiting systematic bias. It does not establish that the safeguards should be removed.

## Where severity helped

The strongest result was in S2-high. Accounts differ in their expected ultimate loss per claim. The latent account multiplier has a coefficient of variation of 0.50. The estimator sees only reported incurred per reported claim relative to the portfolio at matching years and ages. It shrinks that ratio toward one using the number of reports. In this scenario, the simulator also makes settlement and case adequacy depend on size relative to the account's mean. The tuned severity adjustment reduced test MSE by **7.19% without exposure and 7.20% with exposure**, beating standard in 31 of 32 runs in each mode. Even the fixed setting reduced MSE by about 5.45% in both modes, winning all 32 comparisons.

In an exploratory sensitivity check excluding only S2-high, tuned severity increased error by 0.57% and 0.55% across the remaining ten scenarios. Without exposure, its average change by expected claims per year ranged from +0.19% at two claims to −0.76% at 25 claims. These results support testing severity adjustment on held-out account histories with persistent differences in claim size. The simulation alone cannot identify such accounts in a live portfolio.

## Why the five switches matter

The [five changes from standard](switches.csv) were identical in both modes.

- **Two runs missed the three-standard-error cutoff against the 75% blend.** One chose severity and reduced test MSE by about 0.44%. One chose open-dollar and increased test MSE by 1.26% without exposure and 1.34% with exposure.
- **Three runs failed the slope check in S13.** This scenario models case reserves that are adequate on average from report. The check asks whether signed error varies more with the account's relative open-claim count than under known-count. All candidates failed and the protocol chose open-dollar, which allocates all projected development to open claims.

**The fallback can fail the same check that eliminated the candidates.** The selector ranks fallback benchmarks by MSE alone. In all three S13 cases, open-dollar's absolute slope also exceeded known-count's by more than three paired standard errors in the selection sample. On the separate test samples, the standard method's absolute slope was smaller than known-count's in all three. Open-dollar's was larger.

| S13 trigger seed | Standard | Known-count | Open-dollar |
|---|---:|---:|---:|
| 965518046 | 0.095 | 0.151 | 3.672 |
| 1614636767 | 0.240 | 0.326 | 3.779 |
| 2015218996 | 0.578 | 0.625 | 4.203 |

These are held-out absolute slopes without exposure, in percentage points of expected ultimate per one-unit increase in the open ratio. Lower values indicate less systematic variation in signed error. The [post hoc slope comparison](slope-check.csv) includes both modes and both halves. All four open-dollar switches increased overall held-out MSE by 1.13% to 1.37% relative to standard.

This behavior follows the written rule. For a future protocol, evaluate the same bias criteria for any fallback before recommending it. If none passes, report that outcome explicitly. Freeze the revised rule before testing it on new data. Retain the current study as evidence about the published rule.

## Design and uncertainty

The [design](protocol.md) and [32 master seeds](design.py) were fixed before scoring. The two earlier seeds, 20261210 and 98630173, were excluded. The study repeats [the published protocol](https://github.com/kai622-byte/account-level-ldf/blob/b3c99acc30078c820f313e2988873a40546f224d/docs/research/simulation-parameters.md#L496-L526) on all 11 qualifying scenarios, including both strengths where specified. Each seed and scenario gets new tail calibration, 200 tuning portfolios on their own streams, and 1,000 scored portfolios split by even and odd index. The 352,000 scored portfolios comprise 176,000 for selection and 176,000 for testing. Tuning used 70,400 additional portfolios. Both exposure modes use the same data. There are 32 independent repetitions per mode.

For each account, divide the error in its five-year total by its expected loss at portfolio rates. Within each scenario and size band, average the squared errors within portfolios and then across portfolios. Size bands are 2, 5, 10 and 25 expected claims per year. For method A against B, take the mean of the 44 log MSE ratios within each seed. The percentage comparison is 100 times the exponential of the mean across seeds minus 100. Thus each cell and each seed has equal weight. The percentages measure changes in normalized squared error. They do not estimate dollar savings on reserves.

The selection intervals are 95% Wilson intervals for the probability of selection in another run of this design. Performance intervals are paired, two-sided 95% Student t intervals on 32 log differences, transformed back to percentages. They describe Monte Carlo uncertainty under this simulator. The scenario mix, claim process, exposure assumptions and calibration design are held fixed. The intervals make no adjustment for multiple comparisons. Subgroups and the follow-up on slope failures are exploratory.

The [selector](https://github.com/kai622-byte/account-level-ldf/blob/b3c99acc30078c820f313e2988873a40546f224d/src/ldf/features/study/selection.py#L58-L123) uses the even books only. Each candidate must pass the S0 bias and slope checks, pass the other slope checks and beat every same-input benchmark by more than three paired standard errors. Qualifiers within 0.02 log units of the best enter a tie, with standard first, severity second and regression third. If none qualifies, the benchmark with the lowest score wins. All performance comparisons in this report use the odd books. The same freshly calibrated tails and tuned settings carry across the two halves within each replication.

## Verification and scope

The replication used the original simulator, estimators and selector, with a faster annual aggregation step. All 66 archived comparison portfolios reproduced their account errors exactly. The first new S0 calibration and its full 200-book tuning grid reproduced the project settings with a maximum MSE difference below 1e-15. The standard snapshot and aggregation path was used to replay one even and one odd portfolio per seed and scenario, 704 in total. The largest absolute difference in normalized account error was 7.11 × 10⁻¹⁵. For each decision, independent calculations checked the scores and paired standard errors against every eligible benchmark. The study and estimator test suites had 52 passes and three intentional skips for truth-only estimators.

This is a simulation replication conditional on the paper’s qualifying scenarios. Its conclusions do not extend to untested portfolios, real account outcomes or the separate stress scenarios. No thresholds or estimator settings were revised in response to these results. The original protocol and calculator remain unchanged. The revised paper reports this supplementary study separately.

[Reproduction guide and data dictionary](README.md) · [All selection counts](selection.csv) · [All held-out comparisons](heldout.csv) · [Every method pair](pairwise.csv) · [Results by seed](seeds.csv) · [Scenarios and account sizes](groups.csv)
