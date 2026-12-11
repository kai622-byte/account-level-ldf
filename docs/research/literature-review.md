# Literature review: adjusting a portfolio loss development factor for one account

Checked against primary sources in December 2026. This review records what the published work says, where it says it, and how far each statement was checked. It ends with the gap this project fills and what that statement rests on.

## 1. What this review tests

Notation, used throughout:

| Symbol | Meaning |
|---|---|
| `j` | development age |
| `n` | account's reported claim count at age `j` |
| `O`, `C = n - O` | account's open and closed claim counts at age `j` |
| `I` | account's reported incurred at age `j` |
| `F(j)` | portfolio share of ultimate claim counts reported by age `j` |
| `S` | portfolio ultimate severity for the accident year |
| `f(j)` | portfolio age-to-ultimate factor on reported incurred |
| `d(j)`, `c(j)` | development per open claim and per closed claim, in units of `S` |
| `r(j)` | relative severity of claims reported after age `j`, in units of `S` |
| `M` | account's expected unreported count, from exposure with gamma-Poisson credibility |

The project's estimator is

`ultimate = I + d(j) S O + c(j) S C + r(j) S M`,

with `d`, `c` and `r` calibrated so that each age column of the portfolio's reported incurred, open count and reported count triangles balances against chain-ladder ultimates. The portfolio factor instead gives `ultimate = f(j) I`.

Planning stated the gap in three parts. This review tests each one:

1. Theisen (1990) applies portfolio factors to an individual risk and splits development into reported-claim (IBNER) and not-yet-reported (IBNYR) parts, but drives the reported part by the risk's known losses, not its open claims.
2. Lindholm and Zakrisson (2022) make expected future payments linear in the open claim count, but for a whole portfolio and for payments, not incurred.
3. No located source adjusts a portfolio factor by an account's open-claim share, and none proves when the portfolio factor is biased for a small account.

## 2. How the review was done

- Started from the planning literature map and its sources section. Re-opened the primary source for every result the methodology note relies on and for every mapped source that bears on the gap. Most planning entries had been checked at abstract level only.
- Searched again for the sources the map lists as not located: Benktander (1976), Mack (2000) on the Benktander method, Hachemeister (1980), and any NCCI source on individual-risk loss development. The search also turned up practitioner and NCCI material on developing open claims only, which the map did not have (sections 3 and 5).
- Status labels:
  - **read in full**: the body of the paper was read. Appendix proofs and numerical exhibits may only have been skimmed, and the entry says so.
  - **read in part**: the sections named in the entry were read.
  - **abstract only**: only the abstract, preface or bibliographic record was seen.
  - **not read**: the source was not opened in this review, or could not be. The entry gives the reason.
  - **not located**: no copy was found.
- Most CAS and ASTIN PDFs carry an OCR text layer. That includes Theisen (1990), Norberg (1993) and Schnieper (1991), which planning had treated as image-only scans. Quotations and equation numbers were checked against that text. Where the OCR mangles a formula, the pointer names the equation number and the formula is restated from the surrounding text.
- Printed page numbers are used where the source has them. Where it does not (core-reader HTML, some author versions), the pointer is an equation or section number, or a PDF page number marked "PDF p.".

## 3. Portfolio factors applied to one risk

**Theisen (1990), "Individual Risk Loss Development."** CAS Discussion Paper Program, pp. 281-316. https://www.casact.org/sites/default/files/database/dpp_dpp90_90dpp281.pdf. *Read in full* during planning. In this review, eqs 7-12 (pp. 284-287), eqs 16-18 (p. 294) and Tables 3-4 (pp. 288-289) were re-read, and the whole text layer was searched.

- Theisen compares two ISO individual-risk plans. The known-loss method gives `IBNR = (LDFk - 1) KL` (eq 2, p. 283). The expected-loss method gives `IBNR = LDFe EL` with `LDFe = (LDFk - 1)/LDFk` (eqs 3 and 5, p. 283).
- He splits IBNR into IBNER plus IBNYR (eq 7, p. 284). `Pk(t)` is the portfolio share of development that comes from known claims (eq 8, p. 286). The hybrid is `IBNR = (LDFk - 1) Pk KL + LDFe (1 - Pk) EL` (eqs 9-11, pp. 286-287).
- `Pk` comes from portfolio triangles grouped by report-date interval: `Pk(t) = (LDFk(0.t,*/t) - 1)/(LDFk(0.*,*/t) - 1)` (eq 18, p. 294). Table 2 (p. 286) tabulates 0.610, 0.709 and 0.787 at 21, 33 and 45 months for premises and operations.
- In project notation the reported-claim part is `(f(j) - 1) Pk(j) I` and the unreported part is `(1 - 1/f(j))(1 - Pk(j)) EL`. The reported-claim part scales with the account's incurred, not with its open and closed counts.
- The words open, closed and outstanding do not occur anywhere in the text layer. Claim counts are never an input.
- Theisen notes that `Pk` "will be influenced by claim reserving practices" (p. 286).
- His 40-risk example (Tables 3-4, pp. 288-289) shows the three methods agree in aggregate but allocate IBNR very differently across risks. He argues, without proof, that the aggregate assumptions "will not be valid for an individual risk" (p. 289). This is the closest published statement of the project's concern. It is an illustration, not a result.

**ISO individual-risk plans.** Known here only through Theisen (pp. 281-283). The Composite Rating Plan develops the risk's known losses. The GL Experience Rating Plan develops expected losses. The manuals themselves were *not read* (not openly available).

**Evans (2014), "The Recent Review and Changes to the National Council on Compensation Insurance's Individual Risk Experience Rating Plan."** CAS E-Forum, Winter 2014. https://casact.org/sites/default/files/database/forum_14wforum_evans_recent_review.pdf. *Read in part*: abstract, section 3.4 and conclusions.

- This is the NCCI source on individual-risk development the map lacked.
- The NCCI plan compares the risk's actual losses, taken undeveloped, with expected losses set at the immature level of the experience period. It does this by "de-developing" ultimate expected losses to first, second and third report (section 3.4, p. 25; Figure 14, p. 26).
- So the NCCI plan never applies a development factor to the risk's own losses, open or closed. It is the expected-loss route that Theisen calls `IBNRe`.
- The NCCI Experience Rating Plan Manual itself was *not read* (proprietary).

**Friedland (2010), "Estimating Unpaid Claims Using Basic Techniques," ch. 12.** Version 3, July 30, 2010. https://www.casact.org/library/studynotes/Friedland_estimating.pdf. *Read in full* (pp. 265-269).

- Approach 2 applies industry-benchmark reported and paid factors to a single self-insurer's case outstanding. The case outstanding factor is `(reported CDF - 1) x paid CDF / (paid CDF - reported CDF) + 1` (p. 269).
- This review checked the algebra. With reported CDF `R` and paid CDF `P`, the factor equals `R(P - 1)/(P - R)`, the ratio of total unpaid to case outstanding when ultimate equals `P` times paid and `R` times reported.
- So a portfolio factor is applied to one entity through its outstanding dollars, with IBNYR folded in. An entity with no case outstanding gets no IBNR at all.
- Friedland states the key assumption: "claims activity related to IBNR is related consistently to claims already reported" (p. 265). She says this "does not hold true for many P&C lines" (p. 267). She adds that the derived factors are "highly leveraged" for immature years and that large claims in the case outstanding distort results (p. 269).

**Bradley (2011), "Common Mistakes Using Loss Development Factors."** SIGMA Actuarial Consulting Group. https://www.sigmaactuary.com/2011/07/06/common-mistakes-using-loss-development-factors/. *Read in full* (short article).

- Bradley names as a common mistake "applying an incurred loss development factor to only the open case reserves or a few selected open claims." Portfolio incurred factors "have already been inherently lowered by the lack of development on closed claims."
- She also says "claims that are still open after many months often tend to be the more severe claims, with development much higher and often later than the average claim."
- This is practitioner evidence that actuaries do adjust for open claims informally, and that the naive way (portfolio incurred factor applied to open claims only) is wrong. The project's `d(j)` is calibrated per open claim against the portfolio, which is not the naive version. The warning about severity among long-open claims is a failure mode (section 9).

**CAS Seminar on Reinsurance 2017, session C-24 decks.** "Size of Loss Trend Matters" (https://www.casact.org/sites/default/files/presentation/reinsure_2017_presentations_c-24_1.pdf) and Amstislavskiy, "Trend in Excess Layers" (…c-24_2.pdf). *Not read*: both URLs now redirect to the CAS home page, and the Wayback Machine holds no copy.

- A search-engine summary attributes to them an "open claim multiplier", `Open Claim Ult LDF = (Ult LDF - 1) x Open Claim Multiplier + 1`, applied to open claims only, with a check for off-balance. The multiplier is reportedly taken as the reciprocal of one minus the share paid on closed claims.
- This could not be verified and is not relied on. If accurate, it is a claim-level device for trending individual large claims in excess layers, not an account adjustment.

## 4. Separating development on known claims from unreported claims

**Bornhuetter and Ferguson (1972), "The Actuary and IBNR."** PCAS 59, pp. 181-195. https://www.casact.org/pubs/proceed/proceed72/72181.pdf. *Read in part*: pp. 182-188 and Exhibit B.

- IBNR in the broad sense includes development on known claims (p. 182).
- The IBNR factor `1 - 1/LDF` is applied to expected losses rather than case incurred (p. 186; Exhibit B, p. 194).
- They recommend separate reviews for business "known or thought to be different" (p. 188).

**Fisher and Lange (1973), "Loss Reserve Testing: A Report Year Approach."** PCAS 60, pp. 189-207. https://www.casact.org/pubs/proceed/proceed73/73189.pdf. *Read in full*.

- This is more than "development on known claims only", as the map has it. It is a count-driven method.
- Each report year's case count is frozen at year end (p. 191). The reserve for known cases follows from the open count, disposal rates by age of claim, and average closing cost by age of claim (pp. 197-200).
- Average closing cost rises with time to settlement: "claims settled three years after the year in which they were reported are substantially different from the claims settled, say, in the first year" (p. 193).
- The test is applied to a whole line or to subdivisions that are "a unique reserving problem" (p. 190). It is a portfolio-level method.

**Schnieper (1991), "Separating True IBNR and IBNER Claims."** ASTIN Bulletin 21(1), pp. 111-127. https://www.casact.org/library/astin/vol21no1/111.pdf. *Read in full*. The map had this as abstract only.

- Incremental claims split into amounts on new claims (`N`, true IBNR) and decreases on claims already known (`D`, IBNER) (eqs 2.1.1-2.1.2, p. 112).
- Assumption (A1): `E[N_ij | H] = E_i lambda_j`. New-claim amounts are driven by exposure `E_i`, not by past history.
- Assumption (A2): `E[D_ij | H] = X_{i,j-1} delta_j`. IBNER is proportional to the previous reported amount (p. 114).
- The reserve is "a component for IBNER claims and a component for IBNR claims the former depending on the claims observed so far and the latter on the exposure" (eq 2.2.6, p. 117). It nests chain ladder and Bornhuetter-Ferguson (eq 2.2.9, p. 118).
- On p. 114 Schnieper adds: "If we knew whether individual claims are open or closed it might be preferable to replace the X_ij's in (A2) by the corresponding total claims amount pertaining to open claims." This is the only located published suggestion to drive IBNER by open claims. It is a portfolio-level remark, on amounts not counts, and he does not develop it.
- The claim-number version uses Poisson new claims and binomial drop-outs (assumptions A1'' and A2'', p. 121).
- Assumption (A3), independence across accident years, can fail when "a new claims manager arriving on the scene may have an impact across claims cohorts" (p. 115).

**Schlemmer and Tarkowski (2013), "Reserving in Two Steps: Total IBNR = Pure IBNR + IBNER."** CAS E-Forum, Fall 2013, pp. 1-19. https://www.casact.org/pubs/forum/13fforum/15-Schlemmer-Tarkowski.pdf. *Read in full*.

- They build separate triangles for claims known at each age (section 2, pp. 3-10). Their "development curve" factors could be applied "even to individual claims" (p. 10).
- Pure IBNR counts and amounts are projected per unit of exposure (Exhibits 13-17, pp. 11-13).
- They caution that late-reported claims "might have different characteristics or be a different mix" and suggest checking "the difference in severity between early-reported claims and late-reported claims" (pp. 13-14). This supports a separate `r(j)`.
- Motivation: a law change moved pure IBNR only, and a court ruling moved IBNER only (p. 2).
- Open counts are not used.

**Murphy and McLennan (2006), "A Method for Projecting Individual Large Claims."** CAS Forum, Fall 2006, pp. 205-236. https://www.casact.org/sites/default/files/database/forum_06fforum_209.pdf. *Read in full* during planning. Sections 3.2-3.4 and p. 215 were re-read here.

- Known large claims are developed by resampling historical individual factors, and each claim's development is conditioned on its status: "we therefore simulate chain ladder factors for open claims from historic claims which were open at the same point in development", while closed claims are resampled from closed claims to allow reopening (p. 208).
- Unreported large-claim counts come from exposure, not from reported counts. If an origin period "has twice as many large claims per unit of exposure reported in development year one as the historical average", it is not intuitive "that it will have twice the number ... ultimately" (p. 212).
- The severity of IBNR large claims is sampled from claims that became large in the same development period, which allows severity to vary by report lag (p. 212).
- The authors note that "changes to internal case estimation procedures ... affect all open claims" (p. 215).

**Verrall, Nielsen and Jessen (2010), "Prediction of RBNS and IBNR Claims Using Claim Amounts and Claim Counts."** ASTIN Bulletin 40(2), pp. 871-887. Author version: https://openaccess.city.ac.uk/id/eprint/3807/1/VNJ.pdf. *Read in part*: abstract and introduction.

- A paid triangle plus a reported-count triangle gives separate RBNS and IBNR forecasts. Open counts and case reserves are not used, and the authors argue case estimates are "not real data" (author version, PDF p. 5).

**Martinez-Miranda, Nielsen and Verrall (2012), "Double Chain Ladder."** ASTIN Bulletin 42(1), pp. 59-76. Author version: https://openaccess.city.ac.uk/id/eprint/3805/1/DCLpaper.pdf. *Read in part*: abstract and introduction.

- Chain ladder is run on counts and on payments, splitting RBNS from IBNR. With chain-ladder counts the method reproduces chain ladder on paid.

**Liu and Verrall (2009), "Predictive Distributions for Reserves Which Separate True IBNR and IBNER Claims."** ASTIN Bulletin 39(1), pp. 35-60. *Not read*: not opened in this review; abstract only per planning. It gives bootstrap uncertainty for the Schnieper split.

## 5. Development conditioned on open or closed counts

Every item in this section is a portfolio-level or claim-level reserving method. None takes portfolio parameters and applies them to a sub-portfolio.

**Adler and Kline (1988), "Evaluating Bodily Injury Liabilities Using a Claims Closure Model."** CAS Discussion Paper Program 1988. https://casact.org/sites/default/files/database/dpp_dpp88_88dpp001.pdf. *Read in part*: abstract, assumptions, practical considerations and data caveats.

- The model rests on "the observation that serious claims are closed later than minor claims and thus the average amounts for which claims are closed increase as the claims age" (abstract, PDF p. 1).
- Closures at each age depend on pending claims plus remaining IBNR claims (PDF p. 3).
- Reopenings are ignored. Because closed is computed as reported minus open, a reopened claim counts as a negative closure, which distorts older ages (PDF p. 14).

**Taylor and Xu (2016), "An Empirical Investigation of the Value of Claim Closure Count Information to Loss Reserving."** Variance 10(1), pp. 75-120. https://www.casact.org/sites/default/files/2021-07/Empirical-Investigation-Taylor-Xu.pdf. *Read in part*: abstract, sections 1-2, 4.3, 5.3 and 7, and appendix D.

- The Payments Per Claim Finalized model goes back to Fisher and Lange (p. 77).
- Its reserve "depends on only" the payment-size function of operational time and the estimated number of claims remaining unclosed (p. 88).
- Claims closing at later operational time are larger (p. 86).
- Count-based models matched or beat chain ladder in about 80% of tests and beat it outright in about two-thirds. Chain ladder wins when count data are erratic or closure rates vary little over time (p. 75; section 5.3, p. 97; section 7, pp. 102-103).
- US actuaries advised the data owners that closure counts are often unreliable, partly because "the meaning of claim closure was not clear" under reinsurance (p. 76). Fewer than half of 166 company data sets were usable for this model because of count errors (p. 118).
- Reopenings show up as open counts rising faster than new reports (p. 80).

**CAS Tail Factor Working Party (2013), "The Estimation of Loss Development Tail Factors: A Summary Report."** CAS E-Forum, Fall 2013. https://www.casact.org/sites/default/files/database/forum_13fforum_02-tail-factors-working-party.pdf. *Read in part*: sections 6 and 7.1.

- Open-count methods estimate "an average cost per open count for each calendar period and [multiply] by the projected number of claims remaining open" (section 6.1, p. 59). The static mortality method is "an adaptation of the (classic) structural methods of Fisher/Lange and Adler/Kline" (p. 60).
- Development of the oldest year "may be heavily driven by whether some particularly difficult claims are left" (section 7.1, p. 64).

**Lindholm and Zakrisson (2022), "A Collective Reserving Model with Claim Openness."** ASTIN Bulletin 52(1), pp. 117-143, doi 10.1017/asb.2021.33. https://www.cambridge.org/core/product/068A08620123B24400194ACB3F837207/core-reader. *Read in full* during planning. Equations 4.4, 4.5, 5.8 and 5.9 were re-checked here against the core-reader text.

- Expected payment in period `k` is `E[X_ijk | N0] = mu_ijk lambda_ijk E[N^open_{i,j,k-1} | N0]`, linear in the open count at the start of the period (eq 4.4).
- The expected open count follows `(p - q) E[N^open_{k-1}] + q E[N_ij]`, where `p` is stay-open and `q` is reopen (eq 4.5).
- For a reported cell, expected payment is exactly linear in the open count at the valuation date and the reported count, with no intercept (eq 5.8).
- Exposure `w_i` appears only as an asymptotic device (eq 5.9, section 5.1).
- "Incurred" appears only as a verb ("claims that incurred in year i"). No case reserves or incurred amounts are used.
- Nothing addresses sub-portfolios or individual accounts.

**Hesselager (1994), "A Markov Model for Loss Reserving."** ASTIN Bulletin 24(2), pp. 183-193. https://www.casact.org/library/astin/vol24no2/183.pdf. *Read in full*.

- Claim occurrence is marked Poisson, and each claim's state (IBNR, RBNS, settled, or finer case-reserve states) is a Markov chain (assumptions (a)-(b), p. 184).
- The RBNS reserve is the sum over open claims of a state- and duration-dependent reserve `V(u | S(u))` (eq 4.6, p. 191).
- The IBNR reserve is independent of the reported-claim history, citing Norberg's Theorem 2 (eq 4.8, p. 192).
- Settlement intensities may depend on calendar time, for example on claims-department resources (Example 2, p. 185).
- This is the continuous-time version of Hachemeister (1980), which was not located (section 12).

**Korn (2015), "A Frequency-Severity Stochastic Approach to Loss Development."** CAS E-Forum, Spring 2015. https://www.casact.org/pubs/forum/15spforum/korn.pdf. *Read in part*: sections 1-4, the simulation and the conclusion.

- Aggregate data "discards ... the number of currently open claims" (p. 1).
- For IBNER the paid probability is conditioned on each open claim's time open by Bayes' formula (3.1). Pure IBNR uses the unconditional distribution (pp. 9-10).
- "More severe claims tend to be reported and settled later" (p. 11).
- In his simulation, which is built on accounts, the gain over triangle methods grows as the number of accounts per year falls (pp. 23-24).
- The model is fitted at claim level on a whole portfolio.

**NCCI excess loss factors: Corro and Tseng (2021), "NCCI's 2014 Excess Loss Factors."** Variance 14(1). https://variancejournal.org/article/27660-ncci-s-2014-excess-loss-factors.pdf. *Read in part*: sections 1-3 and the appendix B overview.

- Open claims are developed individually, with mean development higher for smaller open claims (section 3.2, PDF p. 4).
- Beyond 10th report, open claims are dispersed lognormally while closed claims are point masses (section 3.3, PDF p. 4).
- The final step: "the total developed expected loss for open claims is balanced by state, report, and claim groups to an open-only LDF ... adjusted to an open-only basis, using the empirical percentage of losses for claims that are open" (section 3.4, PDF p. 5).
- This is the nearest published relative of calibrating `d(j)`: an all-claims factor converted to an open-only factor by balancing. It is a claim-level device for excess ratio curves, weighted by the loss share on open claims rather than counts. Nothing is applied to an account.

**Richman and Wüthrich (2026), "From Chain-Ladder to Individual Claims Reserving."** arXiv 2602.15385v1. https://arxiv.org/pdf/2602.15385v1. *Read in part*: sections 2-3.

- The one-shot projection-to-ultimate estimator reproduces chain ladder (Proposition 2.2, p. 6).
- Open or closed status is a stochastic dynamic covariate, and closed claims can be reopened (pp. 8, 11).

**Bladt and Pittarello (2025), "Individual Claims Reserving Using the Aalen-Johansen Estimator."** ASTIN Bulletin 55(1), pp. 29-49. https://www.cambridge.org/core/product/38EE623E8A2056A238CFDE0D385A8792/core-reader. *Read in part*: Assumption 2 and section 3.

- Open claims are right-censored, with censoring "conditionally entirely random" (Assumption 2). Reopening is not allowed (section 3).

**Quarg and Mack (2004), "Munich Chain Ladder."** Blätter DGVFM 26(4), pp. 597-630. Reprinted in Variance 2(2) from p. 266: https://www.casact.org/sites/default/files/2021-07/Munich-Chain-Ladder-Quarg-Mack.pdf. *Abstract only*: the preface on p. 268 was read from page images, since the PDF has no text layer.

- Paid and incurred development are conditioned on their ratio. This is the structural analogue of conditioning on open over reported, within one triangle.

**Okine, Frees and Shi (2022)** (ASTIN Bulletin 52(1)) and **Bettonville et al. (2021)** (Scandinavian Actuarial Journal). *Not read*: not opened in this review; abstract only per planning. They are claim-level models of settlement and of ultimate given state.

## 6. Claim-level Poisson structure

**Norberg (1993), "Prediction of Outstanding Liabilities in Non-Life Insurance."** ASTIN Bulletin 23(1), pp. 95-115. https://www.casact.org/library/astin/vol23no1/95.pdf. *Read in part*: sections 1-7, pp. 95-112. The PDF is openly available at the CAS ASTIN link and has a usable text layer.

- Claims form a marked Poisson process "with position-dependent marking": each claim's development mark may depend on its occurrence time (eq 3.9, p. 101).
- Theorem 1 (p. 101) constructs the process as a Poisson number of independent (time, mark) pairs.
- Settled, reported-not-settled, incurred-not-reported and covered-not-incurred claims are defined by (4.1)-(4.4) (p. 102). Theorem 2 (p. 104) proves the four "component processes ... are independent" and Poisson, with intensity `w(t)` times the probability that the mark falls in the category (eq 4.13).
- The not-reported liability "is independent of" the reported information, so it is assessed from its marginal distribution (section 5C, p. 106).
- With a random intensity `w(t) Theta(t)`, reported claims carry information on the unreported ones. The best linear predictor is then an integral against the reported-claim counting process (eqs 6.4-6.7, pp. 107-108).
- Theorem 3 (p. 111) gives superposition. A portfolio made of classes is again marked Poisson, and its mark distribution is the intensity-weighted mixture of the class mark distributions (eqs 7.4-7.5). Read with the project's lens, this says the portfolio factor reflects the portfolio's mix.

**Badescu, Lin and Tang (2015), "A Marked Cox Model for IBNR Claims: Model and Theory."** arXiv 1512.06273v1. https://arxiv.org/pdf/1512.06273. *Read in part*: sections 1-4 and the statements in section 6.

- Under a Cox (random-rate) process with a hidden Markov intensity, the reported and IBNR claim processes are marked Cox processes with intensities `Lambda(t) P_U(tau - t)` and `Lambda(t)(1 - P_U(tau - t))` (Theorem 3.2, p. 9).
- Their discretely observed counts are Pascal hidden-Markov models that "share the same hidden parameter process" (Corollary 4.1, p. 11).
- Joint and marginal distributions are in Proposition 6.1 (p. 17) and Theorem 6.1 (p. 20).
- The paper does not state "reported and unreported counts are dependent" in those words. That follows because both counts depend on the shared random intensity. Given the intensity path, the process is marked Poisson, so the two counts are conditionally independent by the marking theorem; this last step is this review's inference, not a statement in the paper. Theorem 3.1 (p. 8) gives the thinning result for the Cox process itself.

**Brosius (1993), "Loss Development Using Credibility."** CAS study note dated March 30, 1993. https://casact.org/sites/default/files/database/studynotes_brosius6.pdf. *Read in full*; the appendix proofs were skimmed.

- If ultimate counts are Poisson with mean `mu` and each claim is reported by year end with probability `d`, then the expected outstanding count is `mu(1 - d)`, "not depend[ing] upon the number of claims already reported", and Bornhuetter-Ferguson is optimal (p. 8).
- Under a negative binomial (gamma-mixed Poisson), the expected outstanding count is an increasing linear function of the reported count (p. 9). The credibility weight is `Z = d/(d + p(1 - d))` (p. 14).
- The best linear predictor of ultimate from reported is Development Formula 1 (pp. 10-11). In credibility form, `Z = VHM/(VHM + EVPV)` (Development Formula 2, p. 13).

**Charpentier and Pigeon (2016), "Macro vs. Micro Methods in Non-Life Claims Reserving."** Risks 4(2):12. arXiv 1602.08773: https://arxiv.org/pdf/1602.08773. *Read in part*: section 2.

- For linear and Poisson regressions, the micro (claim-level) and macro (aggregated) fits give the same estimates and predicted totals (Propositions 2.1 and 2.3, pp. 3 and 7; Corollary 2.4, p. 8).
- So aggregation alone loses nothing. Any gain from claim-level data has to come from covariates such as claim status.

**Wahl, Lindholm and Verrall (2019), "The Collective Reserving Model."** Insurance: Mathematics and Economics 87, pp. 34-50. *Not read*: not opened in this review; abstract only per planning.

## 7. Credibility between one risk and a collective

**Bühlmann (1967), "Experience Rating and Credibility."** ASTIN Bulletin 4(3), pp. 199-207. https://www.casact.org/library/astin/vol4no3/199.pdf. *Read in full*.

- The posterior mean minimizes expected squared deviation among all functions of the data, and equals the conditional expectation (section 4, pp. 204-205).
- The best linear approximation gives `b = n/(n + k)` with `k = E[sigma^2(theta)]/Var[mu(theta)]`, with no distributional assumption (section 5, pp. 205-207).

**Mayerson (1964), "A Bayesian View of Credibility."** PCAS 51, pp. 85-104. https://www.casact.org/sites/default/files/database/proceed_proceed64_64085.pdf. *Read in part*: pp. 85-91 and 99-101.

- In "The Gamma-Poisson" section (pp. 99-101), a Poisson count `d` on exposure `n` with a gamma prior (shape `r`, rate `a`) on the frequency `h` has posterior mean `E(H | d) = (d + r)/(n + a) = Z d/n + (1 - Z) m`, with `Z = n/(n + a)` and `a = m/sigma^2`.
- Conjugacy is stated on p. 91.

**Jewell (1974), "Credible Means are Exact Bayesian for Exponential Families."** ASTIN Bulletin 8(1), pp. 77-90. https://www.casact.org/library/astin/vol8no1/77.pdf. *Read in part*: pp. 77-81.

- Bailey and Mayerson showed that linear credibility is exactly Bayes for gamma-Poisson and similar pairs. Bühlmann showed it is the least-squares linear estimator in general (p. 78).
- Jewell extends exactness to the simple exponential family with its natural conjugate prior (eqs 6-8, p. 79).

**Robbin (1986), "A Bayesian Credibility Formula for IBNR Counts."** PCAS 73. The CAS PDF runs pp. 129-164: https://www.casact.org/sites/default/files/database/proceed_proceed86_86129.pdf. *Read in part*: sections I-III and the start of IV, pp. 129-140.

- Counts reported in each period are conditionally independent Poisson (II.1, p. 131). Mixed-Poisson moments are given in II.3 (p. 132).
- The least-squares linear estimator `Y* = E(Y) + C(X, Y') V(X)^-1 (X - E(X))` is III.1 (p. 137).
- The IBNR count is a credibility mix of the pegged, LDF and Bornhuetter-Ferguson estimates (III.5, p. 138). With no parameter uncertainty the formula reduces to Bornhuetter-Ferguson. With uncertainty about counts only, it is a mix of LDF and Bornhuetter-Ferguson (p. 138).
- The application takes Poisson means `B_i w_i p_j` from exposures `B_i` (section IV, pp. 139-140).

**Mack (2000), "Credible Claims Reserves: The Benktander Method."** ASTIN Bulletin 30(2), pp. 333-347. https://www.casact.org/library/astin/vol30no2/333.pdf. *Read in part*: sections 1-3, pp. 333-340. The map listed this as not located; it is openly available.

- Benktander's reserve is `R_GB = q_k U_BF`, where `U_BF` is the Bornhuetter-Ferguson ultimate and `q_k = 1 - p_k` (p. 335).
- Iterating Bornhuetter-Ferguson leads to chain ladder (Theorem 1, p. 336).
- The optimal credibility factor `c*` is Theorem 2 (eq 1, p. 338). Mean squared errors under the model `E(C_k/U | U) = p_k` are Theorems 3-4 (p. 339).

**Hürlimann (2009), "Credible Loss Ratio Claims Reserves: The Benktander, Neuhaus and Mack Methods Revisited."** ASTIN Bulletin 39(1). https://www.casact.org/sites/default/files/2021-03/7_Hurlimann.pdf. *Abstract only*. It gives optimal credibility weights between the chain-ladder and loss-ratio reserves.

**Gisler and Wüthrich (2008), "Credibility for the Chain Ladder Reserving Method."** ASTIN Bulletin 38(2), pp. 565-600. https://resolve.cambridge.org/core/services/aop-cambridge-core/content/view/29D90D2C45C7A4F947AC57FAD66F51E4/S0515036100015294a.pdf/credibility-for-the-chain-ladder-reserving-method.pdf. *Read in part*: sections 1-4 and the statement of Theorem 6.4.

- In the Bayes chain ladder model (Model Assumptions 3.1, p. 570), the credibility estimator of an age-to-age factor is `F_j^Cred = alpha_j F_j-hat + (1 - alpha_j) f_j`. It weights a specific triangle's chain-ladder factor against a collective factor (Theorem 4.3, p. 577).
- The estimator is exact Bayes for exponential dispersion families with conjugate priors (Theorem 6.4, p. 587).
- It shrinks one triangle's factors toward the collective. It needs the account's own triangle and does not use claim status.

**Shi and Hartman (2014), "Credibility in Loss Reserving."** CAS E-Forum, Summer 2014. https://www.casact.org/pubs/forum/14sumforumv2/Shi_Hartman.pdf. *Abstract only*. It is a hierarchical model that borrows from peer companies.

**Benktander (1976).** *Not located* (section 12).

**Theisen's credibility.** The ISO experience-mod credibility is tabular, in proportion to the square root of subject premium (Theisen p. 293). It is separate from `Pk`.

## 8. Closed forms for the benchmarks

**Chain ladder.**

- Mack (1993), "Distribution-Free Calculation of the Standard Error of Chain Ladder Reserve Estimates," ASTIN Bulletin 23(2), pp. 213-225. https://www.casact.org/library/astin/vol23no2/213.pdf. *Read in part*: sections 1-3, pp. 213-217.
  - Assumption (1) is `E(C_{i,k+1} | C_i1, ..., C_ik) = C_ik f_k` (p. 214).
  - The estimator `f_k-hat` is the `C_ik`-weighted mean of the individual link ratios (defined p. 214, so described p. 217).
  - Theorem 1 gives `E(C_iI | D) = C_{i,I+1-i} f_{I+1-i} ... f_{I-1}` (p. 215). Theorem 2: the `f_k-hat` are unbiased and uncorrelated (pp. 215-216).
  - Assumption (2), independence of accident years, "can be distorted by certain calendar year effects like major changes in claims handling or in case reserving" (p. 215).
- Friedland ch. 7: key assumptions (p. 84) and the volume-weighted average, "the sum of the claims for the specific number of years divided by the sum of the claims for the same years at the previous age" (p. 87).

**Bornhuetter-Ferguson.** Friedland ch. 9: `ultimate = actual reported + expected claims x % unreported`, with % unreported `= 1 - 1/CDF` (pp. 153-154). The key assumption is that "claims reported to date contain no informational value as to the amount of claims yet-to-be reported" (p. 152). Original: Bornhuetter and Ferguson (1972), p. 186 and Exhibit B.

**Benktander.** Friedland ch. 9: an iterated Bornhuetter-Ferguson, whose expected claims are the first Bornhuetter-Ferguson ultimate (pp. 160-161). Closed form and theory in Mack (2000), pp. 335-340.

**Cape Cod.** Friedland ch. 10: the expected claim ratio is total reported divided by total "used-up premium" (premium times % reported). Ultimate is then reported plus expected unreported, as in Bornhuetter-Ferguson (pp. 174-176). Schnieper (1991) derives it as a re-weighting of chain-ladder burning costs by "used exposure" (p. 124).

**Case outstanding development.** Friedland ch. 12, p. 269 (section 3).

**Theisen hybrid.** Eq 11, p. 287 (section 3).

## 9. Documented failure modes of conditioning on open counts

Each row names what goes wrong, which part of the project's estimator it threatens, and where it is documented. The methodology note can use the third column to say what each assumption excludes in practice.

| Failure mode | Effect on the open/closed adjustment | Assumption it breaks | Where documented |
|---|---|---|---|
| Change in settlement (closure) speed | Open counts move without any change in what remains to be paid. A faster-closing account shows fewer open claims at age `j` that are, on average, larger. | The account's open claims carry the portfolio's development per open claim, `d(j)` | Berquist and Sherman (1977): settlement-rate adjustment pp. 133-134; conclusions p. 143. Friedland ch. 13, p. 288. Fisher and Lange (1973): speed-up in disposal rates, p. 197. Taylor and Xu (2016): pp. 75, 102. Hesselager (1994): settlement rate tied to calendar time, Example 2, p. 185 |
| Change or difference in case-reserve adequacy | Incurred per open claim shifts. Calibrated `d(j)` and `c(j)` inherit the portfolio's past adequacy, and an account handled by a different office or adjuster may differ. | `d(j)` and `c(j)` are common to the account and the portfolio, and stable over the calibration years | Berquist and Sherman (1977): case reserve per open claim against paid per closed claim, p. 132. Friedland ch. 13, pp. 285-287. Theisen (1990): `Pk` "influenced by claim reserving practices", p. 286. Murphy and McLennan (2006), p. 215 |
| Selection: claims open at later ages are the more severe ones | Development per open claim rises with age and with time open. An account whose few open claims are atypical (one large claim, or only small ones) departs from `d(j)`. | One `d(j)` per age, not dependent on the size or duration of the open claim | Adler and Kline (1988): abstract. Fisher and Lange (1973): p. 193. Taylor and Xu (2016): p. 86. Korn (2015): p. 11. Corro and Tseng (2021): section 3.2. Tail Factor Working Party (2013): section 7.1, p. 64. Bradley (2011) |
| Reopened claims | Closed claims develop. Counting closed as reported minus open turns a reopening into a negative closure. | `c(j)` captures all development on closed claims, and the open count is a clean status count | Fisher and Lange (1973): p. 202. Adler and Kline (1988): PDF p. 14. Lindholm and Zakrisson (2022): eq 4.5. Taylor and Xu (2016): p. 80. Murphy and McLennan (2006): p. 208. Corro and Tseng (2021): section 3.4. Richman and Wüthrich (2026): p. 11 |
| Definition of "closed" and quality of count data | Closing rules (for example a property-damage claim held open until the related bodily-injury claim closes), claim-file thresholds for small claims, and reinsurance all change what a count means. | The portfolio's and the account's counts are recorded the same way | Berquist and Sherman (1977): use exposures in place of counts when counts are questionable, p. 128; small-claim file rules, p. 131; closing-guideline questions, p. 180. Taylor and Xu (2016): pp. 76, 118. Korn (2015): closed without payment, pp. 8-9 |
| Random claim rate | Reported and unreported counts become dependent, so the account's reported count does carry information on `M`. | `M` taken from exposure alone. The gamma-Poisson credibility step is the published remedy | Norberg (1993): section 6, pp. 106-109. Badescu, Lin and Tang (2015): Corollary 4.1, p. 11. Brosius (1993): pp. 9, 14. Robbin (1986): p. 138 |
| Severity depends on report lag | Late reports are not average claims. | `r(j)` is a portfolio quantity, the same for the account | Murphy and McLennan (2006): p. 212. Schlemmer and Tarkowski (2013): pp. 13-14. Korn (2015): p. 11. Norberg (1993): section 8, where large claims are reported more promptly in the example |
| Account severity or mix differs from the portfolio's | `S` and `d(j)` are portfolio averages, and the portfolio's mark distribution is a mixture over classes. | `S` (portfolio severity for the accident year) applies to the account | Norberg (1993): Theorem 3, p. 111. Berquist and Sherman (1977): subdivide by size of risk, p. 129; review large risks separately, p. 177. Bornhuetter and Ferguson (1972): p. 188 |
| Calendar-year shocks to all open claims | Law changes, court rulings and claims-department changes move every open claim together. | Claims develop independently; calibration columns are stable | Mack (1993): p. 215. Schnieper (1991): p. 115. Murphy and McLennan (2006): p. 215. Schlemmer and Tarkowski (2013): p. 2 |
| Counts add little when closure rates are stable | If the account's closure pattern matches the portfolio's, the adjustment cannot help. Taylor and Xu test variation over time within one portfolio, not between an account and the portfolio. | none (limits the expected gain) | Taylor and Xu (2016): section 7, p. 102 |

Berquist and Sherman's case adjustment is itself an open-count calculation: adjusted reported equals adjusted average case outstanding times open count, plus paid (Friedland ch. 13, p. 286). Their paid adjustment restates closed counts at selected disposal rates (Friedland p. 288).

## 10. The gap as this review finds it

All three planning claims hold, with two qualifications.

1. **Theisen.** Confirmed. The reported-claim part is `(f(j) - 1) Pk(j) I`, driven by the risk's known losses, with a portfolio-level `Pk`. Claim counts and status do not appear (eqs 8-11, pp. 286-287; whole text searched).
2. **Lindholm and Zakrisson.** Confirmed. Payments are linear in open and reported counts (eqs 4.4 and 5.8). The model is fitted to a whole portfolio, uses no incurred amounts, takes unreported claims from the reported-count triangle, and says nothing about sub-portfolios.
3. **No account-level open-claim adjustment and no bias proof.** Confirmed within what was searched, with two qualifications:
   - The idea that development on known claims should be driven by open claims is published at portfolio or claim level. Schnieper (1991, p. 114) suggests it in one sentence for IBNER amounts. Fisher and Lange (1973), Adler and Kline (1988), the Payments Per Claim Finalized model (Taylor and Xu 2016) and Lindholm and Zakrisson (2022) reserve from open counts for a whole portfolio. NCCI converts all-claims factors to an "open-only LDF" by balancing, for claim-level excess ratio curves (Corro and Tseng 2021, section 3.4). A practitioner note (Bradley 2011) warns against the naive version, and two seminar decks that may describe an "open claim multiplier" could not be read.
   - Theisen (1990, pp. 288-289) shows by example that portfolio factors agree in aggregate but misallocate IBNR across risks, and asserts the aggregate assumptions "will not be valid for an individual risk". He gives no proof and no condition.

The gap, stated as this review finds it: no located source adjusts a portfolio age-to-ultimate factor for one account using that account's open and closed claim counts. None takes the account's unreported claims from its exposure with credibility rather than from its reported count. None states or proves when applying the portfolio factor to a small account is biased given the account's claim status. Individual-risk rating practice (the ISO plans via Theisen, the NCCI plan via Evans 2014) develops either the risk's known losses or its expected losses, never its open claims. Every method that conditions on open counts is fitted to and applied to a whole portfolio, or works claim by claim.

What the statement rests on. Forty sources bear on the gap: applying portfolio factors to one risk, development on known claims only, the split between reported and unreported development, conditioning on open or closed counts, and credibility between one risk and a collective.

| Status | Count | Sources |
|---|---|---|
| Read in full | 11 | Theisen; Lindholm and Zakrisson; Friedland ch. 12; Schnieper; Fisher and Lange; Schlemmer and Tarkowski; Murphy and McLennan; Brosius; Hesselager; Bühlmann (1967); Bradley |
| Read in part | 18 | Bornhuetter and Ferguson; Evans; Verrall, Nielsen and Jessen; Double Chain Ladder; Norberg; Adler and Kline; Taylor and Xu; Korn (2015); Tail Factor Working Party; Corro and Tseng; Richman and Wüthrich; Bladt and Pittarello; Berquist and Sherman; Gisler and Wüthrich; Robbin; Mack (2000); Mayerson; Jewell |
| Abstract only | 3 | Quarg and Mack; Hürlimann; Shi and Hartman |
| Not read | 5 | Liu and Verrall; Wahl, Lindholm and Verrall; Okine, Frees and Shi; Bettonville et al.; the two seminar decks |
| Not located | 3 | Benktander (1976); Hachemeister (1980); the NCCI and ISO plan manuals |

The statement would be overturned by a source that applies status-conditioned portfolio development to a sub-portfolio. The likeliest places not searched:

- textbooks not opened: Taylor (2000), "Loss Reserving: An Actuarial Perspective"; Wüthrich and Merz (2008); Bühlmann and Gisler (2005)
- rating bureau manuals (ISO, NCCI)
- Casualty Loss Reserve Seminar and reinsurance seminar decks beyond the two found
- IFoA (GIRO) working-party papers
- non-English journals (Blätter DGVFM, Scandinavian and French sources)

The search covered CAS publications (Proceedings, Forum and E-Forum, Discussion Papers, Variance, study notes), ASTIN Bulletin, arXiv and open web search.

## 11. Pointers for results the methodology note relies on

| Result | Source and pointer | Primary source opened |
|---|---|---|
| Marking theorem, marks may depend on the point's position (occurrence time) | Last and Penrose, *Lectures on the Poisson Process*, authors' version of 21 Aug 2017, https://stoch.math.kit.edu/img/Last/lastpenrose2017.pdf: K-marking with a kernel `K(x, .)` depending on location, Definition 5.3, p. 40; marking theorem, Theorem 5.6, p. 42; classes of a K-marking are independent Poisson processes, Theorem 5.8, p. 43; thinning, Corollary 5.9, p. 44; superposition, Theorem 3.3, p. 20 | Yes (Kingman 1993 not opened) |
| Settled, open (RBNS) and unreported claims as independent Poisson processes | Norberg (1993): position-dependent marking, eq 3.9, p. 101; categories, eqs 4.1-4.4, p. 102; Theorem 2, p. 104; not-reported liability independent of reported information, section 5C, p. 106. Hesselager (1994): eq 4.8, p. 192 | Yes |
| Gamma-Poisson conjugacy and the credibility formula for a claim frequency | Mayerson (1964), pp. 99-101: posterior mean `(d + r)/(n + a)` given `d` claims, `Z = n/(n + a)`, `a = m/sigma^2`. Bühlmann (1967), section 5, pp. 205-207. Jewell (1974), p. 78 and eqs 6-8, p. 79 | Yes (Bühlmann and Gisler 2005 not opened) |
| Credibility for IBNR counts | Robbin (1986): III.1, p. 137; III.5, p. 138. Brosius (1993): Poisson-binomial p. 8, negative binomial pp. 9 and 14, Development Formula 2 p. 13 | Yes |
| Random rate makes reported and unreported counts dependent | Badescu, Lin and Tang (2015): Theorem 3.2, p. 9; Corollary 4.1, p. 11; Proposition 6.1, p. 17. Norberg (1993): section 6, pp. 106-109 | Yes |
| Conditional expectation as L2 projection; orthogonality: `X` minus its conditional expectation given `F` is orthogonal to every `Z` in `L2(F)` | Durrett, *Probability: Theory and Examples*, version 5 (11 Jan 2019), https://services.math.duke.edu/~rtd/PTE/PTE5_011119.pdf: Theorem 4.1.15 and proof, p. 213. Bühlmann (1967), pp. 204-205 | Yes |
| Theisen hybrid and `Pk` | Theisen (1990): eqs 8-11, pp. 286-287; Table 2, p. 286; eq 18, p. 294 | Yes (text layer spot-checked; full read in planning) |
| Payments linear in open count | Lindholm and Zakrisson (2022): eqs 4.4, 4.5, 5.8 | Yes (core-reader text) |
| Case outstanding development technique | Friedland ch. 12: assumption p. 265; limits pp. 267, 269; factor p. 269 | Yes |
| Bornhuetter-Ferguson, Benktander, Cape Cod closed forms | Friedland ch. 9, pp. 152-154 and 160-161; ch. 10, pp. 174-176. Mack (2000), pp. 335-339 | Yes |
| Volume-weighted chain-ladder factors | Mack (1993): eq 1, p. 214; Theorems 1-2, pp. 215-216; eq 3 and the weighted-mean statement, p. 217. Friedland ch. 7, p. 87 | Yes |
| Unreported large claims from exposure | Murphy and McLennan (2006), section 3.3.1, p. 212 | Yes |
| Separating true IBNR and IBNER | Schnieper (1991): (A1)-(A2) and the open-claim remark, p. 114; eq 2.2.6, p. 117; eq 2.2.9, p. 118 | Yes |

## 12. Source register

Entries in the order of the sections above. Sources that bear on the gap are marked ✱.

| Source | URL | Status | Pointers used |
|---|---|---|---|
| ✱ Theisen (1990) | https://www.casact.org/sites/default/files/database/dpp_dpp90_90dpp281.pdf | read in full | eqs 1-12, pp. 283-287; Tables 3-4, pp. 288-289; eq 18, p. 294 |
| ✱ Evans (2014), NCCI experience rating | https://casact.org/sites/default/files/database/forum_14wforum_evans_recent_review.pdf | read in part | section 3.4, p. 25; Figure 14, p. 26 |
| ✱ Friedland (2010), ch. 12 | https://www.casact.org/library/studynotes/Friedland_estimating.pdf | read in full | pp. 265-269 |
| Friedland (2010), chs. 7, 9, 10, 13 | same | read in part | pp. 84, 87, 152-161, 174-176, 283-288 |
| ✱ Bradley (2011) | https://www.sigmaactuary.com/2011/07/06/common-mistakes-using-loss-development-factors/ | read in full | "Applying Incurred Factors Only to Case Reserves or Individual Claims" |
| ✱ CAS Seminar on Reinsurance 2017, C-24 decks | https://www.casact.org/sites/default/files/presentation/reinsure_2017_presentations_c-24_1.pdf, …c-24_2.pdf | not read (URLs redirect to CAS home page; no archived copy) | none |
| ✱ Bornhuetter and Ferguson (1972) | https://www.casact.org/pubs/proceed/proceed72/72181.pdf | read in part | pp. 182, 186, 188; Exhibit B, p. 194 |
| ✱ Fisher and Lange (1973) | https://www.casact.org/pubs/proceed/proceed73/73189.pdf | read in full | pp. 190-202 |
| ✱ Schnieper (1991) | https://www.casact.org/library/astin/vol21no1/111.pdf | read in full | pp. 112-118, 121, 124 |
| ✱ Schlemmer and Tarkowski (2013) | https://www.casact.org/pubs/forum/13fforum/15-Schlemmer-Tarkowski.pdf | read in full | pp. 2, 10-14 |
| ✱ Murphy and McLennan (2006) | https://www.casact.org/sites/default/files/database/forum_06fforum_209.pdf | read in full | pp. 208, 212, 215 |
| ✱ Verrall, Nielsen and Jessen (2010) | https://openaccess.city.ac.uk/id/eprint/3807/1/VNJ.pdf | read in part | abstract; author version PDF p. 5 |
| ✱ Martinez-Miranda, Nielsen and Verrall (2012) | https://openaccess.city.ac.uk/id/eprint/3805/1/DCLpaper.pdf | read in part | abstract; introduction |
| ✱ Liu and Verrall (2009) | https://resolve.cambridge.org/core/journals/astin-bulletin-journal-of-the-iaa/article/predictive-distributions-for-reserves-which-separate-true-ibnr-and-ibner-claims/D9A56ACDB2306A3818E20B476A07D398 | not read (not opened in this review) | none |
| ✱ Adler and Kline (1988) | https://casact.org/sites/default/files/database/dpp_dpp88_88dpp001.pdf | read in part | PDF pp. 1, 3, 14 |
| ✱ Taylor and Xu (2016) | https://www.casact.org/sites/default/files/2021-07/Empirical-Investigation-Taylor-Xu.pdf | read in part | pp. 75-77, 80, 86, 88, 97, 102-103, 118 |
| ✱ CAS Tail Factor Working Party (2013) | https://www.casact.org/sites/default/files/database/forum_13fforum_02-tail-factors-working-party.pdf | read in part | sections 6.1-6.2, pp. 59-60; section 7.1, p. 64 |
| ✱ Lindholm and Zakrisson (2022) | https://www.cambridge.org/core/product/068A08620123B24400194ACB3F837207/core-reader | read in full | eqs 3.2, 4.4, 4.5, 5.8, 5.9 |
| ✱ Hesselager (1994) | https://www.casact.org/library/astin/vol24no2/183.pdf | read in full | pp. 184-185, eq 4.6 p. 191, eq 4.8 p. 192 |
| ✱ Korn (2015) | https://www.casact.org/pubs/forum/15spforum/korn.pdf | read in part | pp. 1, 8-11, 18, 23-24 |
| ✱ Corro and Tseng (2021), NCCI excess loss factors | https://variancejournal.org/article/27660-ncci-s-2014-excess-loss-factors.pdf | read in part | sections 3.2-3.4, PDF pp. 4-5 |
| ✱ Richman and Wüthrich (2026) | https://arxiv.org/pdf/2602.15385v1 | read in part | Proposition 2.2, p. 6; pp. 8, 11 |
| ✱ Bladt and Pittarello (2025) | https://www.cambridge.org/core/product/38EE623E8A2056A238CFDE0D385A8792/core-reader | read in part | Assumption 2; section 3 |
| ✱ Quarg and Mack (2004) | https://www.casact.org/sites/default/files/2021-07/Munich-Chain-Ladder-Quarg-Mack.pdf | abstract only (preface, Variance reprint p. 268) | none |
| ✱ Okine, Frees and Shi (2022) | DOI 10.1017/asb.2021.28 | not read (not opened in this review) | none |
| ✱ Bettonville et al. (2021) | DOI 10.1080/03461238.2020.1848912 | not read (not opened in this review) | none |
| ✱ Norberg (1993) | https://www.casact.org/library/astin/vol23no1/95.pdf | read in part (sections 1-7) | eq 3.9 and Theorem 1, p. 101; p. 102; Theorem 2, p. 104; p. 106; pp. 106-109; Theorem 3, p. 111 |
| Badescu, Lin and Tang (2015) | https://arxiv.org/pdf/1512.06273 | read in part | Theorems 3.1-3.2, pp. 8-9; Corollary 4.1, p. 11; Proposition 6.1, p. 17; Theorem 6.1, p. 20 |
| ✱ Brosius (1993) | https://casact.org/sites/default/files/database/studynotes_brosius6.pdf | read in full (appendix proofs skimmed) | pp. 2-4, 8-16 |
| Charpentier and Pigeon (2016) | https://arxiv.org/pdf/1602.08773 | read in part | Propositions 2.1 and 2.3, Corollary 2.4, pp. 3-8 |
| ✱ Wahl, Lindholm and Verrall (2019) | https://econpapers.repec.org/RePEc:eee:insuma:v:87:y:2019:i:c:p:34-50 | not read (not opened in this review) | none |
| ✱ Bühlmann (1967) | https://www.casact.org/library/astin/vol4no3/199.pdf | read in full | pp. 204-207 |
| ✱ Mayerson (1964) | https://www.casact.org/sites/default/files/database/proceed_proceed64_64085.pdf | read in part | p. 91; pp. 99-101 |
| ✱ Jewell (1974) | https://www.casact.org/library/astin/vol8no1/77.pdf | read in part | pp. 78-79 |
| ✱ Robbin (1986) | https://www.casact.org/sites/default/files/database/proceed_proceed86_86129.pdf | read in part | pp. 131-140 |
| ✱ Mack (2000) | https://www.casact.org/library/astin/vol30no2/333.pdf | read in part | pp. 333-340 |
| ✱ Hürlimann (2009) | https://www.casact.org/sites/default/files/2021-03/7_Hurlimann.pdf | abstract only | none |
| ✱ Gisler and Wüthrich (2008) | https://resolve.cambridge.org/core/services/aop-cambridge-core/content/view/29D90D2C45C7A4F947AC57FAD66F51E4/S0515036100015294a.pdf/credibility-for-the-chain-ladder-reserving-method.pdf | read in part | Model Assumptions 3.1, p. 570; Theorem 4.3, p. 577; Theorem 6.4, p. 587 |
| ✱ Shi and Hartman (2014) | https://www.casact.org/pubs/forum/14sumforumv2/Shi_Hartman.pdf | abstract only | none |
| Mack (1993) | https://www.casact.org/library/astin/vol23no2/213.pdf | read in part | pp. 213-217 |
| ✱ Berquist and Sherman (1977) | https://casact.org/sites/default/files/database/proceed_proceed77_77123.pdf | read in part (sections I-III, conclusions, data appendix) | pp. 128-136, 143, 177-180 |
| Last and Penrose (2017 version) | https://stoch.math.kit.edu/img/Last/lastpenrose2017.pdf | read in part (sections 3.1, 5.1-5.3) | pp. 20, 40-44 |
| Durrett, PTE version 5 | https://services.math.duke.edu/~rtd/PTE/PTE5_011119.pdf | read in part | Theorem 4.1.15, p. 213 |
| Gabrielli and Wüthrich (2018) | https://www.mdpi.com/2227-9091/6/2/29 | abstract only | none |
| Avanzi, Taylor, Wang and Wong (2021), SynthETIC; Avanzi, Taylor and Wang, SPLICE | arXiv 2008.05693; arXiv 2109.04058 | not read in this review (planning read in part) | none |
| Huang, Wu and Zhou (2016) | DOI 10.1016/j.ejor.2015.09.039 | not read (abstract per planning) | none |
| Sherman and Diss (2005) | https://casact.org/sites/default/files/database/proceed_proceed05_05589.pdf | not read | none |
| ✱ Benktander (1976), "An Approach to Credibility in Calculating IBNR for Casualty Excess Reinsurance," *The Actuarial Review*, April 1976, p. 7 (citation from Mack 2000's reference list) | none | not located | Method known through Mack (2000), pp. 333-335, and Friedland pp. 160-161 |
| ✱ Hachemeister (1980), "A Stochastic Model for Loss Reserving," Transactions of the 21st International Congress of Actuaries, vol. 1, pp. 185-194 (citation from Hesselager 1994's reference list) | none | not located | Content known through Hesselager (1994), pp. 183-186 |
| ✱ NCCI Experience Rating Plan Manual; ISO rating plan manuals | proprietary | not located (no open copy) | Known through Evans (2014) and Theisen (1990) |
| Kingman (1993), *Poisson Processes*; Bühlmann and Gisler (2005), *A Course in Credibility Theory* | portfolios | not read (no open copy; Last and Penrose, Mayerson, Bühlmann and Jewell used instead) | none |

## 13. Citation corrections

Carried from the planning literature map:

- Adler and Kline is a 1988 Discussion Paper Program paper titled "Evaluating Bodily Injury Liabilities Using a Claims Closure Model". No 1978 version was found. Re-checked against the PDF title page.
- Murphy and McLennan (2006) project known and unreported large claims separately; they do not develop open claims only. Re-checked. Added in this review: they do condition each known claim's simulated development on its open or closed status (p. 208). The PDF lists Murphy first; the CAS abstract page lists McLennan first.
- Sherman and Diss, "Estimating the Workers Compensation Tail", is PCAS 2005, with an earlier Forum version in Fall 2004. Not re-checked in this review.

Found in this review:

- Mack (2000) is located: ASTIN Bulletin 30(2), pp. 333-347, open at the CAS ASTIN link. Its reference list gives Benktander (1976) as *The Actuarial Review*, April 1976, p. 7. The original still was not found.
- Hachemeister (1980) is cited by Hesselager (1994) as "Proceedings, ICA 1980, 185-194". It was not found.
- Schnieper (1991) and Norberg (1993) are openly readable at the CAS ASTIN links, with text layers. Planning had both at abstract level and treated Norberg's PDF as image-only.
- Fisher and Lange (1973) is an open-count reserving method for known cases, not only a "development on known claims" method.
- The tail factor summary report is by the CAS Tail Factor Working Party, co-chaired by Steven C. Herman and Mark R. Shapland. Planning notes had listed Shapland, Ashab, Boor and Halpert as authors.
- "NCCI's 2014 Excess Loss Factors" is by Corro and Tseng, Variance 14(1), 2021.
- The Quarg and Mack PDF at the CAS link is the Variance 2(2) reprint, which starts on p. 266. The original is Blätter DGVFM 26(4), 2004, pp. 597-630.
- Friedland ch. 12 runs pp. 265-269 in Version 3, not pp. 264-269.
- Lindholm and Zakrisson: DOI 10.1017/asb.2021.33, pp. 117-143.
- Badescu, Lin and Tang: arXiv v1 is dated 19 December 2015; no journal version was confirmed. The paper states that reported and IBNR counts share one hidden parameter process (Corollary 4.1). That they are therefore dependent is an inference, not the paper's own sentence.
