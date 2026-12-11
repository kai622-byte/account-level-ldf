# Methodology: developing one account with portfolio factors by claim status

This note states the model, the estimator and the results it rests on, with proofs written to be checked by hand. The code in `src/ldf/features/development` and `src/ldf/features/estimators` implements the formulas given here; where code and note disagree, the note governs. The literature behind each step, and what each source does and does not establish, is in [literature-review.md](literature-review.md). Simulation settings are in [simulation-parameters.md](simulation-parameters.md) and results in [simulation-findings.md](simulation-findings.md).

## 1. Summary

A portfolio's age-to-ultimate factor $f(j)$ is an average over the portfolio's mix of claims at age $j$: some closed, some open, some not yet reported. Applied to one account it loads the account with the portfolio's average open-claim development whatever the account's own mix. The estimator studied here splits the remaining development of an account-year into three parts and prices each from the portfolio:

$$
\hat U \;=\; I \;+\; d(j)\,S\,O \;+\; c(j)\,S\,C \;+\; r(j)\,S\,M, \qquad \hat N \;=\; n + M .
$$

$O$ and $C$ are the account's open and closed counts, $I$ its reported incurred, $M$ its expected count of claims not yet reported, and $S$ the portfolio's ultimate severity for the accident year. $d$, $c$ and $r$ are development per open claim, development per closed claim and the severity of late reports, all in units of $S$. $d$ is calibrated on the portfolio's three triangles so that the portfolio's own cells return the portfolio's chain-ladder ultimates; $c$ and $r$ are stated assumptions (default 0 and 1). $M$ comes from exposure with gamma-Poisson credibility, or from the account's pooled reported counts when no exposure is supplied.

The results proved below (P1 to P9) establish that, under Poisson arrivals and identically distributed claim paths, the estimator is the expected ultimate given the account's open and closed counts (P2); that the portfolio factor is unbiased on average but biased given those counts, by an amount whose sign is set by a coefficient that can be computed (P3); that the user's open-ratio rule is the special case of the estimator per dollar of incurred and only approximately per claim (P4); that the unreported count should not scale with the reported count when frequency is known, and is a credibility blend when it is not (P5); that the calibration preserves the portfolio (P6); that the status estimator's squared error is never larger than the portfolio factor's when development does not depend on the current incurred within a status class (P7); that the column balance cannot separate $d$, $c$ and $r$ (P8); and where the calibrated $d$ goes when $c$, $r$ or the tail is set wrong (P9).

## 2. Setting and notation

### 2.1 The portfolio

Accident years $i = 1, \dots, m$ and valuation ages $j_1 < j_2 < \dots < j_m$ in months (12, 24, ..., 120 in the study). The portfolio supplies three cumulative triangles, observed for cells with $i + k \le m + 1$, where $k$ indexes the age $j_k$:

| Symbol | Meaning |
|---|---|
| $I_{ik}$ | reported incurred loss (paid plus case outstanding) |
| $O_{ik}$ | open claim count |
| $n_{ik}$ | reported claim count, every claim ever reported, including those closed without payment |
| $C_{ik} = n_{ik} - O_{ik}$ | closed claim count |
| $E_i$ | portfolio exposure for the accident year (optional) |

**Chain ladder.** Volume-weighted all-year age-to-age factors on incurred, $\phi_k = \sum_{i \le m-k} I_{i,k+1} \big/ \sum_{i \le m-k} I_{ik}$, a tail factor $t_I$ (default 1), and age-to-ultimate factors $f(j_k) = t_I \prod_{l \ge k} \phi_l$. The same on reported counts with tail $t_N$ gives count age-to-ultimate factors $g(j_k)$ and the share of ultimate counts reported by age $j_k$, $F(j_k) = 1/g(j_k)$. With $k_i = m + 1 - i$ the latest age of accident year $i$, the chain-ladder ultimates are

$$
U_i = I_{i k_i}\, f(j_{k_i}), \qquad N_i = n_{i k_i}\, g(j_{k_i}), \qquad S_i = U_i / N_i .
$$

$S_i$ is the portfolio's ultimate severity for accident year $i$. Expressing development in units of $S_i$ carries severity trend between accident years without a separate trend input.

### 2.2 The account

One account supplies, for each of its accident years $y$ (one to ten rows, five typical), the age $j_y$ at its valuation, reported incurred $I_y$, reported count $n_y$, open count $O_y$ and optionally exposure $E_y$. The account's accident years must be accident years of the portfolio, and its ages must be ages of the portfolio's grid (or above the last one).

### 2.3 Claim-level quantities

Consider one accident year and one age $j$. Every claim that will ever occur in the accident year is, at age $j$, in exactly one class: **open** (reported and open), **closed** (reported and closed), or **unreported**. For a claim, let $X$ be its ultimate (final cumulative paid), $I_\text{claim}(j)$ its incurred at age $j$ (zero if unreported) and $D = X - I_\text{claim}(j)$ its remaining development. Let $S = \mathbb{E}[X]$ be the expected ultimate severity of a claim of the accident year. Define

| Symbol | Definition |
|---|---|
| $p_O(j), p_C(j), p_U(j)$ | probability that a claim of the accident year is open, closed or unreported at age $j$; they sum to 1 |
| $F(j) = p_O + p_C$ | share of ultimate counts reported by $j$ |
| $o(j) = p_O / F$ | expected open share of reported claims (written $o_\text{port}$ when contrasted with an account's realized share) |
| $s_O(j), s_C(j)$ | $\mathbb{E}[I_\text{claim}(j) \mid \text{open}]$ and $\mathbb{E}[I_\text{claim}(j) \mid \text{closed}]$ |
| $d(j)$ | $\mathbb{E}[D \mid \text{open at } j] / S$ |
| $c(j)$ | $\mathbb{E}[D \mid \text{closed at } j] / S$, zero unless closed claims reopen |
| $r(j)$ | $\mathbb{E}[X \mid \text{unreported at } j] / S$ |
| $f(j)$ | $\mathbb{E}[\text{ultimate loss}] / \mathbb{E}[\text{reported incurred at } j]$ for the accident year |
| $\Lambda$ | expected ultimate claim count of an account-year |
| $M$ | expected count of claims of the account-year not yet reported at $j$ |
| $\bar n = \Lambda F(j)$ | expected reported count of the account-year |

The class probabilities and conditional means are averages over the occurrence time within the year as well as over claim paths.

## 3. Assumptions

- **A1 (arrivals).** The claims of an account-year occur as a Poisson process in time with intensity proportional to the account-year's exposure and with the same shape within the year as the portfolio's exposure. Different account-years are independent.
- **A2 (claim paths).** Each claim's path (report delay, status over time, incurred over time, ultimate) is drawn independently of all other claims and of the arrival process, from one distribution common to all claims and accounts. The path distribution may depend on the claim's occurrence time measured from the start of the accident year, but not on its account.
- **A3 (no development signal in the current incurred).** Within each status class at age $j$, a claim's remaining development is mean-independent of its current incurred: $\mathbb{E}[D \mid \text{class}, I_\text{claim}(j)] = \mathbb{E}[D \mid \text{class}]$.
- **A4 (account frequency).** Each account has one frequency relativity $\Theta$, gamma distributed with mean 1 and variance $1/K$, constant across its accident years and independent of the claim paths. Given $\Theta$, A1 holds with intensity scaled by $\Theta$.

Section 9 says what each assumption excludes in practice.

## 4. The estimator

For an account-year at age $j$ in accident year $i$:

$$
\hat U = I + d(j)\, S_i\, O + c(j)\, S_i\, C + r(j)\, S_i\, M, \qquad \hat N = n + M,
$$

$$
\text{loss factor} = \hat U / I \ \ (\text{not available when } I \le 0), \qquad \text{count factor} = \hat N / n \ \ (\text{not available when } n = 0).
$$

$d$ comes from the portfolio calibration of Section 7, $c$ and $r$ are stated assumptions, and $M$ comes from Section 8. The four terms are, in order, the reported incurred, development on open claims, development on closed claims and the not-yet-reported claims. An estimate below zero is floored at zero.

## 5. Results and proofs

### P1. Independent Poisson classes

**Statement.** Under A1 and A2, for an account-year with expected count $\Lambda$ and any age $j$, the counts of open, closed and unreported claims, $(O, C, N^U)$, are independent Poisson variables with means $\Lambda p_O(j)$, $\Lambda p_C(j)$ and $\Lambda p_U(j)$. Given the three counts, the claims in each class are independent, each distributed as a claim drawn from the class's conditional distribution, and the three classes are independent of each other. Counts in different accident years of the account are independent.

**Proof.** By A1 the occurrence times form a Poisson process on the accident year with finite mean measure $\mu$, $\mu(\text{year}) = \Lambda$. By A2 each point $u$ carries a mark, its claim path, drawn independently from a kernel $P(u, \cdot)$ that may depend on $u$. The marking theorem, with a marking kernel that may depend on the point's position (Last and Penrose 2017, Definition 5.3, p. 40, and Theorem 5.6, p. 42; Norberg 1993, eq. 3.9, p. 101), states that the marked points form a Poisson process on the product of time and mark space with mean measure $\mu(du) P(u, d\xi)$. A claim's class at age $j$ is a measurable function of its occurrence time and path, so the three classes are disjoint measurable subsets $A_O, A_C, A_U$ of the product space. The classes of a marking are independent Poisson processes (Last and Penrose 2017, Theorem 5.8, p. 43; Norberg 1993, Theorem 2, p. 104, for the settled, reported-not-settled and not-reported classes), so the counts are independent Poisson with means $\int_{A_K} \mu(du)P(u,d\xi) = \Lambda p_K(j)$. A marked Poisson process with finite mean measure is a Poisson number of independent (time, mark) pairs (Norberg 1993, Theorem 1, p. 101), so conditional on a class process having $n$ points, the points are independent with distribution $\mu(\cdot \cap A)/\mu(A)$. Applied to each $A_K$, the claims in class $K$ given its count are independent draws from the class-conditional law, and independence across classes follows from the independence of the restricted processes. Different accident years occupy disjoint time sets, so the same argument gives independence across years. $\square$

**Remark.** P1 needs the frequency to be known. If the intensity is itself random (A4), the counts are mixed Poisson and the reported and unreported counts are positively correlated: given $\Theta$ they are independent, so $\operatorname{Cov}(n, N^U) = \operatorname{Var}(\Theta)\, \Lambda^2 F(1-F) > 0$. Under a Cox process, Badescu, Lin and Tang (2015, Corollary 4.1, p. 11) show that reported and unreported counts share one random intensity, and Brosius (1993, p. 9) shows that under a negative binomial the expected outstanding count rises linearly with the reported count.

### P2. The estimator is the expected ultimate given the counts

**Statement.** Under A1 and A2, with known frequency,

$$
\mathbb{E}[U - I \mid O, C] = d\,S\,O + c\,S\,C + r\,S\,M, \qquad M = \Lambda p_U(j) = \Lambda (1 - F(j)).
$$

If A3 also holds, the same equality holds conditional on $(O, C, I)$, and indeed conditional on $O$, $C$ and every reported claim's incurred.

**Proof.** Write the remaining development of the account-year as a sum over classes:

$$
U - I = \sum_{\text{open}} D_l + \sum_{\text{closed}} D_l + \sum_{\text{unreported}} X_l .
$$

By P1, given $(O, C)$ the open claims are $O$ independent draws from the open-class law, so the expected first sum is $O\, \mathbb{E}[D \mid \text{open}] = d S O$, and likewise the second is $c S C$. The unreported count and claims are independent of $(O, C)$, so the expected third sum is $\mathbb{E}[N^U]\,\mathbb{E}[X \mid \text{unreported}] = M\, r S$ (Wald's identity for a sum with an independent count). Adding gives the first claim.

For the second, condition additionally on the reported claims' individual incurred values $I_1, \dots, I_n$. Given the counts the reported claims are independent (P1), so $\mathbb{E}[D_l \mid O, C, I_1, \dots, I_n] = \mathbb{E}[D_l \mid \text{class}_l, I_l]$, which A3 makes equal to $\mathbb{E}[D \mid \text{class}_l]$. The unreported part remains independent of every reported quantity. Hence $\mathbb{E}[U - I \mid O, C, I_1, \dots, I_n] = dSO + cSC + rSM$. Since $I = \sum_l I_l$ is a function of the individual values, the tower property gives the same expectation conditional on $(O, C, I)$. $\square$

Without A3 the first equality still holds: the estimator is unbiased given the counts, but it is no longer the best predictor given the incurred, because an open claim with a large case reserve then carries more development than one with a small reserve. The case-reserve ceiling in the study measures what that information is worth.

### P3. The portfolio factor: unbiased on average, biased given the counts

**Statement.** Under A1 and A2, with $f = f(j)$ the portfolio factor defined as a ratio of expectations:

(a) $\mathbb{E}[f I - U] = 0$ for every account-year.

(b) Given $(O, C)$ with $n = O + C > 0$ and known frequency, the bias of the portfolio factor per reported claim is

$$
\frac{\mathbb{E}[fI - U \mid O, C]}{n} = \kappa(j)\,\big(o_\text{port} - o\big) \;+\; r\,S\,\frac{1-F}{F}\Big(1 - \frac{\bar n}{n}\Big),
\qquad \kappa(j) = (d - c)\,S - (f - 1)(s_O - s_C),
$$

where $o = O/n$ is the account-year's open share.

(c) Given $n$, $o$ has mean $o_\text{port}$ and variance $o_\text{port}(1 - o_\text{port})/n$, so the first term has standard deviation $|\kappa| \sqrt{o_\text{port}(1-o_\text{port})/n}$ per reported claim.

(d) With $\rho = s_O / s_C$, $\kappa > 0$ if and only if $\rho < \rho^*$, where

$$
\rho^* = \frac{(f - 1) + (d - c)\, f F (1 - o_\text{port})}{r f (1 - F) + c f F}.
$$

**Proof.** (a) Every account-year shares the claim process of the portfolio (A2) with intensity proportional to exposure (A1), so $\mathbb{E}[U] / \mathbb{E}[I]$ is the same ratio $f$ for all of them, and $\mathbb{E}[fI - U] = f \mathbb{E}[I] - \mathbb{E}[U] = 0$.

(b) By P1, $\mathbb{E}[I \mid O, C] = s_O O + s_C C$. By P2, $\mathbb{E}[U \mid O, C] = s_O O + s_C C + dSO + cSC + rSM$. Hence

$$
\mathbb{E}[fI - U \mid O, C] = (f-1)(s_O O + s_C C) - dSO - cSC - rSM. \tag{1}
$$

Taking expectations of (1) and using (a), $0 = \Lambda[(f-1)(p_O s_O + p_C s_C) - dS p_O - cS p_C - rS p_U]$. Divide by $\Lambda F$ and use $p_O = F o_\text{port}$, $p_C = F(1 - o_\text{port})$, $p_U = 1 - F$:

$$
(f-1)\big(o_\text{port} s_O + (1 - o_\text{port}) s_C\big) = dS\,o_\text{port} + cS(1 - o_\text{port}) + rS\,\tfrac{1-F}{F}. \tag{2}
$$

Divide (1) by $n$, write $O = on$, $C = (1-o)n$, $M = \bar n (1-F)/F$, and subtract (2):

$$
\frac{\mathbb{E}[fI - U \mid O, C]}{n} = (f-1)(s_O - s_C)(o - o_\text{port}) - (d - c)S(o - o_\text{port}) + rS\tfrac{1-F}{F}\big(1 - \tfrac{\bar n}{n}\big),
$$

which is the statement.

(c) By P1, $O$ and $C$ are independent Poisson, so given their sum $n$, $O$ is binomial with $n$ trials and probability $p_O/(p_O + p_C) = o_\text{port}$.

(d) Expected reported incurred per reported claim is $o_\text{port} s_O + (1 - o_\text{port}) s_C = \mathbb{E}[I]/(\Lambda F) = S/(fF)$, using $\mathbb{E}[U] = \Lambda S$. With $s_O = \rho s_C$ this gives $s_C = S / \big(fF(o_\text{port}\rho + 1 - o_\text{port})\big)$ and $s_O - s_C = (\rho - 1)s_C$. Then $\kappa > 0$ is

$$
(d - c)\, fF\,(o_\text{port}\rho + 1 - o_\text{port}) > (f - 1)(\rho - 1)
\iff \rho\,\big[(f-1) - (d-c) fF o_\text{port}\big] < (f - 1) + (d - c) fF (1 - o_\text{port}).
$$

From (2) with $S/(fF)$ substituted, $d\,o_\text{port} + c(1 - o_\text{port}) + r(1-F)/F = (f-1)/(fF)$, so $(f-1) - (d - c) fF o_\text{port} = rf(1-F) + cfF$, which is positive whenever $r > 0$ and $F < 1$ or $c > 0$. Dividing gives the threshold. Using the same identity once more, $(f - 1) + (d - c) fF(1 - o_\text{port}) = f\,[dF + r(1-F)]$, so the threshold simplifies to

$$
\rho^* = \frac{dF + r(1 - F)}{r(1 - F) + cF}, \qquad \text{which is } 1 + \frac{dF}{1 - F} \text{ when } c = 0,\ r = 1. \qquad \square
$$

**Reading P3.** The portfolio factor allots $(f-1)$ of development to every dollar of reported incurred. An open claim holds $s_O$ dollars and a closed claim $s_C$, so the portfolio factor already gives an open claim $(f-1)(s_O - s_C)$ more development than a closed one. The true difference is $(d - c)S$. $\kappa$ is the part of the open-closed difference the portfolio factor misses. When $\kappa > 0$ the portfolio factor overstates an account with fewer open claims than the portfolio's share and understates one with more. When open claims carry so much more incurred than closed ones that $\rho > \rho^*$, $\kappa < 0$ and the direction reverses: the portfolio factor then understates a zero-open account. The first term's standard deviation falls only with $\sqrt{n}$, so it is negligible for the portfolio and material for a ten-claim account. Theisen (1990, pp. 288-289) shows by example that portfolio factors agree with other methods in aggregate while allocating IBNR very differently across risks; P3 states the condition and the direction.

At the generic targets used for the study's baseline scenario at 12 months ($F = 0.85$, $o_\text{port} = 0.45$, $f = 1.60$, $c = 0$, $r = 1$), equation (2) gives $d = \big((f-1)/f - r(1-F)\big)/(F o_\text{port}) = (0.375 - 0.15)/0.3825 = 0.588$, $d f F = 0.8$, and $\rho^* = (0.6 + 0.8 \times 0.55)/(1.6 \times 0.15) = 1.04/0.24 = 4.33$. The baseline sets $\rho$ near 2.5, so $\kappa > 0$ there; a scenario with many claims closed without payment pushes $\rho$ above 4.33 and reverses the sign.

The second term is the unreported part. Given $n$ it is positive when the account has more reported claims than expected: the portfolio factor scales unreported claims with the reported count. In dollars it is $rS\frac{1-F}{F}(n - \bar n)$, whose mean over the account-years with a reported claim is $rSM\,\mathbb{P}(n = 0)$, not zero. The account-years with no reported claim, where the portfolio factor returns zero against an expected ultimate of $rSM$, offset it exactly, and the total is the zero of (a). P5 removes it.

### P4. The open-ratio rule is the per-dollar special case

**Statement.** Take an age at which no claims remain unreported ($F(j) = 1$, so $M = 0$) and $c = 0$, and suppose the portfolio's factor satisfies the balance $(f - 1)\, I_\text{port} = d\, S\, O_\text{port}$, as the calibrated $d$ does for a single-year column and as the expectations do under A1 and A2 when $f$ is the ratio of expectations. Then for an account-year of the same accident year the estimator's factor is

$$
\frac{\hat U}{I} - 1 = (f - 1)\,\frac{O / I}{O_\text{port} / I_\text{port}},
$$

the portfolio's excess times the ratio of open claims per dollar of incurred, account to portfolio. For an account-year with an open claim, and $f \ne 1$, it equals the open-ratio rule $(f - 1)\, o / o_\text{port}$ if and only if the account's reported incurred per claim equals the portfolio's, $I/n = I_\text{port}/n_\text{port}$; with no open claim, or $f = 1$, both forms give a factor of 1 whatever the incurred per claim. (Across accident years of one column, the ratio is of severity-weighted open claims per dollar, $S O / I$.)

**Proof.** With $M = 0$ and $c = 0$, $\hat U / I - 1 = d S O / I$, and $dS = (f-1) I_\text{port}/O_\text{port}$ from the balance. Writing $O/I = o \cdot n/I$ and $O_\text{port}/I_\text{port} = o_\text{port}\, n_\text{port}/I_\text{port}$, the ratio equals $o/o_\text{port}$ times $(I_\text{port}/n_\text{port}) / (I/n)$, which is 1 exactly when incurred per claim is equal. $\square$

The rule "development in proportion to open claims" is therefore exact per dollar of incurred and approximate per claim. The two-claim example in Section 10.2 separates the two forms. The `open-dollar` benchmark implements the per-dollar form at every age, with unreported claims folded in; `open-ratio` implements the per-claim form.

### P5. Unreported counts

**Statement.** (a) Under A1 and A2 with known frequency, the expected unreported count of an account-year does not depend on its reported, open or closed counts: $\mathbb{E}[N^U \mid n, O, C] = \Lambda(1 - F(j))$.

(b) Under A1, A2 and A4, for an account with years $y$ at ages $j_y$, prior expected counts $N^0_y = q_y E_y$ (portfolio frequency $q_y$ times the account's exposure) and reported counts $n_y$,

$$
\mathbb{E}[N^U_y \mid n_1, \dots] = g\, N^0_y\, (1 - F(j_y)), \quad g = Z\,\frac{\sum_y n_y}{A} + (1 - Z), \quad A = \sum_y N^0_y F(j_y), \quad Z = \frac{A}{A + K}.
$$

The open and closed split adds nothing to this.

(c) As $K \to \infty$, $g \to 1$ and $M_y \to N^0_y(1 - F(j_y))$, the exposure-based count. As $K \to 0$, $M_y \to N^0_y (1 - F(j_y)) \sum n / A$; with level exposure across the account's years this is the pooled count $(1 - F(j_y)) \sum_y n_y / \sum_y F(j_y)$, and for a one-year account it is the chain-ladder count $n(1-F)/F$.

**Proof.** (a) is P1: $N^U$ is independent of $(O, C)$.

(b) Given $\Theta$, P1 applies with intensity scaled by $\Theta$: $O_y, C_y, N^U_y$ are independent Poisson with means $\Theta N^0_y p_K(j_y)$. The likelihood of the reported data is

$$
\prod_y \frac{(\Theta N^0_y p_O)^{O_y}}{O_y!} e^{-\Theta N^0_y p_O} \frac{(\Theta N^0_y p_C)^{C_y}}{C_y!} e^{-\Theta N^0_y p_C} \;\propto\; \Theta^{\sum_y n_y} e^{-\Theta A},
$$

which depends on the data only through $\sum_y n_y$, so the split into open and closed carries no information about $\Theta$. With the gamma prior of shape and rate $K$, the posterior is gamma with shape $K + \sum n_y$ and rate $K + A$ (gamma-Poisson conjugacy; Mayerson 1964, pp. 99-101, where the posterior mean is $(d + r)/(n + a)$ with credibility $n/(n + a)$; Jewell 1974, p. 78), with mean $(K + \sum n_y)/(K + A) = Z \sum n_y / A + (1 - Z)$. Given $\Theta$, $N^U_y$ is independent of the reported data with mean $\Theta N^0_y(1 - F(j_y))$, so by the tower property its posterior mean is $g N^0_y (1 - F(j_y))$.

(c) The limits of $Z$ are 0 and 1. With $N^0_y = N^0$ for all $y$, $A = N^0 \sum_y F(j_y)$ and $N^0_y/A = 1/\sum_y F(j_y)$. With one year, $\sum n/A \cdot N^0 (1-F) = n(1-F)/F$. $\square$

**Consequence.** Brosius (1993, p. 8) states (a) for a single count: under Poisson reporting the expected outstanding count does not depend on the number already reported. Scaling the unreported count by the account's own reported count, as the portfolio factor does, is the $K \to 0$ limit of the credibility formula applied one year at a time. It is right only when account frequencies are so dispersed that the account's own count deserves full weight. $K$ is $1/\text{CV}^2$ of account frequency around the portfolio's; the default $K = 10$ corresponds to a coefficient of variation near 32%. Without exposure the account's years are pooled, which assumes level exposure across them and applies no credibility.

### P6. The calibration preserves the portfolio

**Statement.** Fix an age $j = j_k$ and calibrate $d(j)$ by the balance of Section 7 with any $c, r$. Let account rows partition every portfolio cell of that column ($\sum_a I_{aik} = I_{ik}$, $\sum_a O_{aik} = O_{ik}$, $\sum_a n_{aik} = n_{ik}$) and give each row the unreported count $M_{aik} = w_{ai}(N_i - n_{ik})$ with $\sum_a w_{ai} = 1$ (exposure shares). Then the row estimates, each using its accident year's $S_i$, sum to the portfolio's chain-ladder ultimates for the column:

$$
\sum_{i} \sum_a \hat U_{aik} = \sum_i U_i .
$$

If instead each row's unreported count is the credibility count of P5, $M_{aik} = g_a (1 - F(j)) N_i w_{ai}$ with $q_i = N_i/E_i$ and $w_{ai} = E_{aik}/E_i$, the column total differs from $\sum_i U_i$ by

$$
\Delta = r \sum_i S_i \Big[ (1 - F(j))\, N_i \sum_a w_{ai}(g_a - 1) \;+\; \big(n_{ik} - F(j) N_i\big) \Big].
$$

Under A1, A2 and A4 with the true reporting pattern, each bracketed part has expectation zero: $\mathbb{E}[g_a] = \mathbb{E}[\Theta_a] = 1$ by the tower property, and $\mathbb{E}[n_{ik}] = F(j)\,\mathbb{E}[N_i]$ with $N_i$ the ultimate count.

**Proof.** The estimator is linear in $I$, $O$, $C$ and $M$. For each accident year, $\sum_a \hat U_{aik} = I_{ik} + d S_i O_{ik} + c S_i C_{ik} + r S_i (N_i - n_{ik})$, the estimator applied to the portfolio cell. Summing over the accident years of the column, the calibration equation (Section 7) says the total is $\sum_i U_i$. For the credibility rows, $\sum_a M_{aik} = (1 - F(j)) N_i \sum_a w_{ai} g_a$, and subtracting $N_i - n_{ik}$ and rearranging gives the bracket. $\square$

**A chain-ladder identity.** With volume-weighted factors on a triangle observed to one valuation date, every age column satisfies

$$
\sum_i N_i = g(j_k) \sum_i n_{ik}, \qquad \sum_i U_i = f(j_k) \sum_i I_{ik},
$$

summing over the accident years observed at age $j_k$. By backward induction on $k$: at the last age the accident years observed there are fully developed and $N_i = t_N\, n_{iK} = g(j_K)\, n_{iK}$. If the identity holds at age $j_{k+1}$ over the accident years observed there, then adding the one accident year whose latest age is $j_k$, and using $\sum n_{i,k+1} = \phi_k \sum n_{ik}$ over the older years and $g(j_k) = \phi_k\, g(j_{k+1})$, gives it at $j_k$. The same argument holds for incurred. So the second part of $\Delta$, $\sum_i S_i (n_{ik} - F(j) N_i)$, is a severity-weighted sum of terms that add to zero: it vanishes when the $S_i$ are equal, and it can be non-zero only when both reporting and severity differ across accident years. The identity also means the calibration's total-development term is $\sum_i (U_i - I_{ik}) = (f(j_k) - 1) \sum_i I_{ik}$.

The balance holds for each age column, not for each accident year. The difference by accident year along the latest diagonal, $I_{ik_i} + d S_i O_{ik_i} + c S_i C_{ik_i} + rS_i(N_i - n_{ik_i}) - U_i$, is shown as a diagnostic.

### P7. Squared error

**Statement.** Under A1, A2 and A3, with known frequency, let $\hat U^*$ be the estimator with the true $d, c, r$, $S$ and $M$. For any estimator $B$ computed from the account-year's reported data $(I, O, C)$ and exposure, in particular the portfolio factor $B = fI$,

$$
\mathbb{E}[(B - U)^2] = \mathbb{E}[(\hat U^* - U)^2] + \mathbb{E}[(B - \hat U^*)^2].
$$

Given the counts, the variance of the remaining development is linear in $O$, $C$ and $M$:

$$
\operatorname{Var}(U - I \mid O, C) = O\, v_O + C\, v_C + M\, \mathbb{E}[X^2 \mid \text{unreported}],
$$

with $v_O, v_C$ the variances of $D$ in the open and closed classes.

**Proof.** By P2, $\hat U^* = \mathbb{E}[U \mid \mathcal G]$ with $\mathcal G$ generated by $(O, C, I)$, and $B - \hat U^*$ is $\mathcal G$-measurable. Expanding $(B - U)^2 = (B - \hat U^*)^2 + (\hat U^* - U)^2 + 2(B - \hat U^*)(\hat U^* - U)$, the cross term has expectation $\mathbb{E}[(B - \hat U^*)\,\mathbb{E}[\hat U^* - U \mid \mathcal G]] = 0$, the orthogonality of conditional expectation in $L^2$ (Durrett 2019, Theorem 4.1.15, p. 213). For the variance, by P1 the three sums in the proof of P2 are independent given the counts; the first two are sums of $O$ and $C$ independent terms, and the third is compound Poisson with variance $\mathbb{E}[N^U]\,\mathbb{E}[X^2 \mid \text{unreported}]$. $\square$

The same holds for several years of one account together, because the years are independent and the sum of conditional expectations is the conditional expectation of the sum. (Added 11 December 2026: steps 7 and 8 of [adjustment-proof.md](adjustment-proof.md) evaluate both terms of the decomposition for the portfolio factor in closed form, show that for $B = fI$ it needs only zero covariance between current incurred and remaining development within each status class, which A3 implies, and derive the weight between the two estimates.) Without A3 the decomposition fails, because $\hat U^*$ is then not the conditional expectation given $I$; the cross term is the quantity checked numerically.

### P8. The column balance cannot separate $d$, $c$ and $r$

**Statement.** (a) For any $r(j)$ and $c(j)$ such that the portfolio's open count at $j$ is positive, the balance of Section 7 yields a $d(j)$ with which the estimator reproduces the column total. The column total therefore carries no information about $c$ and $r$ separately from $d$.

(b) Separating the three requires the accident years of the column to differ in their mix of open, closed and unreported claims, through the regression $U_i - I_{ik} = d S_i O_{ik} + c S_i C_{ik} + r S_i (N_i - n_{ik}) + \varepsilon_i$ across $i$. Under A1 and A2, when every accident year's exposure grows in proportion to $w$, the error of the separating combinations does not shrink as $w$ grows, while the error of the column total does.

**Proof.** (a) The balance is one linear equation in $d$ with coefficient $\sum_i S_i O_{ik} > 0$. For any $(c, r)$ it has the solution of Section 7, and by construction the estimator then sums to $\sum_i U_i$ over the column.

(b) Let $x_i = S_i(O_{ik}, C_{ik}, N_i - n_{ik})$ and $y_i = U_i - I_{ik}$, and write $\theta = (d, c, r)$. Under A1 and A2 each accident year's counts are Poisson with means proportional to $w$, and by the central limit theorem $x_i = w\mu + \sqrt{w}\, z_i$ and $y_i = \theta \cdot x_i + \sqrt{w}\, e_i$, where $\mu$ is the common expected mix (the same for every accident year at age $j$) and $z_i$, $e_i$ converge in distribution to non-degenerate limits not depending on $w$. The variance of $e_i$ stays bounded by P7. Write any candidate parameter as $\theta + \delta$ with $\delta = \alpha\,\mu/(|\mu|^2 \sqrt{w}) + \beta$, $\beta \perp \mu$. The least-squares residual for accident year $i$ is

$$
y_i - (\theta + \delta)\cdot x_i = \sqrt{w}\,\big[e_i - \alpha - \beta\cdot z_i\big] - \alpha\,\frac{\mu \cdot z_i}{|\mu|^2},
$$

since $\beta \cdot \mu = 0$. As $w$ grows the last term is negligible against the first, so the least-squares $(\hat\alpha, \hat\beta)$ converge in distribution to the least-squares fit of $e_i$ on $(1, z_i^\perp)$ across the accident years, a non-degenerate limit that does not depend on $w$. Hence the component $\hat\beta$ orthogonal to the common mix, which is what separates $d$, $c$ and $r$, has error of order 1 for every $w$, while the component along $\mu$, which carries the column total, has error of order $1/\sqrt{w}$. With $m$ accident years in a column the limit fit has $m$ observations, so the separation also degrades at the late ages that few accident years reach. $\square$

The open, closed and unreported mix of different accident years at one age differ only by chance, and chance shrinks in relative terms as the portfolio grows. A larger portfolio makes the balance more precise but not the split.

### P9. Where the calibrated $d$ goes when $c$, $r$ or the tail is wrong

**Statement.** Under A1 and A2 with exposure proportional to $w \to \infty$, with true values $d^*, c^*, r^*$, calibration at assumed $c, r$ and correct tails gives

$$
\hat d(j) \to d^* + (c^* - c)\,\frac{1 - o_\text{port}}{o_\text{port}} + (r^* - r)\,\frac{1 - F}{F\, o_\text{port}} .
$$

If instead the incurred tail is set to $\tau$ times the true tail (count tail correct), then

$$
\hat d(j) \to \frac{d^* p_O + (c^* - \tau c)\, p_C + (r^* - \tau r)\, p_U - (1 - \tau)}{\tau\, p_O},
$$

and with $c = c^*$, $r = r^*$ and $\tau < 1$ this is below $d^*$ at every age.

**Proof.** Under A2 every accident year shares one development pattern, so by the law of large numbers the volume-weighted chain-ladder factors converge to the true ratios of expectations, $U_i / \mathbb{E}[U_i] \to \tau$ (with $\tau = 1$ for a correct tail), $N_i/\mathbb{E}[N_i] \to 1$, $S_i \to \tau S$, and per unit of $\Lambda_i = \mathbb{E}[N_i]$, $O_{ik} \to p_O$, $C_{ik} \to p_C$, $N_i - n_{ik} \to p_U$, $I_{ik} \to S(1 - d^* p_O - c^* p_C - r^* p_U)$ (P2 averaged over the counts). Substituting into $\hat d = \sum_i [U_i - I_{ik} - c S_i C_{ik} - r S_i (N_i - n_{ik})] / \sum_i S_i O_{ik}$ and dividing by $\sum_i \Lambda_i S$:

$$
\hat d \to \frac{\tau - 1 + d^* p_O + c^* p_C + r^* p_U - \tau c\, p_C - \tau r\, p_U}{\tau p_O}.
$$

With $\tau = 1$ this is $d^* + (c^* - c)p_C/p_O + (r^* - r) p_U/p_O$, and $p_C/p_O = (1-o_\text{port})/o_\text{port}$, $p_U/p_O = (1-F)/(F o_\text{port})$. With $c = c^*$, $r = r^*$ the numerator is $\tau d^* p_O + (1-\tau) d^* p_O - (1 - \tau)(1 - c p_C - r p_U)$, so for $\tau < 1$ the limit is below $d^*$ exactly when $d^* p_O < 1 - c p_C - r p_U$, that is when $d^* p_O + c p_C + r p_U < 1$, which says the expected remaining development per ultimate claim is less than the expected ultimate, i.e. $\mathbb{E}[I] > 0$. $\square$

So reopenings ($c^* > c = 0$) or late reports more severe than assumed ($r^* > r = 1$) make the calibrated $d$ too high; the error is absorbed by $d$ and falls on accounts whose open count is out of proportion to their closed and unreported counts. A tail factor that is too low pushes $d$ down at every age.

## 6. The two stated intuitions

**No open claims.** By P2, development on known claims is $dSO + cSC$. With $O = 0$ and no closed-claim load ($c = 0$) it is zero, and the factor is $\hat U / I = 1 + rSM/I$: one plus the not-yet-reported cost over reported incurred. P4 says the same thing at an age with nothing unreported: the factor is then exactly 1. On an accident-year basis at 12 months, claims not yet reported still add to the ultimate, so "a factor of 1" holds for the known claims only.

**More open claims, higher factor.** Hold $n$ and $I$ fixed and raise $O$ by $\Delta O$, so $C$ falls by $\Delta O$. By P2 the expected ultimate rises by $(d - c) S\, \Delta O$, and so does the estimator; since $I$ is fixed the factor rises by $(d - c)S\,\Delta O / I$. This is positive exactly when $d > c$, which at the default $c = 0$ is $d > 0$. Two account-years identical except for open counts of 2 and 6 differ by $4(d-c)S$. P4 states the per-dollar form: at an age with nothing unreported, the factor's excess over 1 is proportional to open claims per dollar of incurred.

**Which way the portfolio factor errs.** By P3, across accounts at age $j$ the portfolio factor overstates accounts with fewer open claims than the portfolio's share and understates those with more when $\kappa(j) > 0$, and the reverse when $\kappa(j) < 0$. The magnitude per claim falls with the square root of the account's reported count.

## 7. Calibration on the portfolio

For each age $j = j_k$, summing over the accident years $i$ observed at that age, with $U_i$, $N_i$ and $S_i$ from Section 2.1:

$$
d(j) = \frac{\sum_i \big[ U_i - I_{ik} - c(j) S_i C_{ik} - r(j) S_i (N_i - n_{ik}) \big]}{\sum_i S_i O_{ik}} .
$$

This is the dollar balance of the column: with $N_i - n_{ik}$ as the projected unreported count of accident year $i$ at age $j$, the estimator applied to the column's portfolio cells returns $\sum_i U_i$. The weighting is the one the dollar balance requires, not the minimum-variance one.

**Thin support.** Let $\text{support}(j) = \sum_i O_{ik}$, the portfolio's open count in the column. If it is below a minimum (10 by default) the age is pooled with the adjacent earlier age, and the window extends toward earlier ages until its total support reaches the minimum or the first age is reached. The thin age's $d$ is the window's summed numerators over its summed denominators; ages with enough support keep their own $d$, so their balance is unaffected. A column inside a window with zero open claims contributes no numerator, because it has no open claims to carry development; its column residual, the numerator, is reported as unallocated. For every age the calibration reports the residual $\text{numerator} - d \times \text{denominator}$, which is zero for an age with its own $d$. The support and the pooled support are shown beside every $d$.

**Negative $d$.** $d$ is not floored. A negative value means the portfolio's case reserves at that age are, on average, redundant given the assumed $r$ and $c$, or that the assumed $r$ is too high (P9). Flooring would break the balance of P6.

**Constraints on $r$.** The not-yet-reported share of an accident year's ultimate is $r(j)(1 - F(j))$. It must not exceed 1 and must not rise with age.

**Ages above the last triangle age.** An account row older than the last age uses the last age's $d$, $F$ and the tails.

**Diagnostics.** The calibration reports, by age, $d$, its support, whether it was pooled and with which ages, and the unallocated residual; and by accident year the latest-diagonal difference of P6.

## 8. Unreported counts

For an account with rows $y$ in accident years $i_y$ at ages $j_y$:

$$
q_y = N_{i_y} / E_{i_y}, \quad N^0_y = q_y E_y, \quad A = \sum_y N^0_y F(j_y), \quad Z = \frac{A}{A + K}, \quad g = Z\,\frac{\sum_y n_y}{A} + (1 - Z), \quad M_y = g\, N^0_y\, (1 - F(j_y)).
$$

Without exposure (or when the account has exposure and the portfolio does not):

$$
M_y = (1 - F(j_y))\, \frac{\sum_y n_y}{\sum_y F(j_y)} .
$$

If there is no exposure and no reported claim in any year, $M_y = 0$ with a warning: nothing in the inputs measures the account's frequency.

## 9. What each assumption excludes in practice

The failure modes below are the documented ways conditioning on open counts goes wrong, as collected in Section 9 of the literature review. Each is matched to the assumption it breaks and to the simulation scenario that measures it ([simulation-parameters.md](simulation-parameters.md) defines the scenarios).

- **A1, Poisson arrivals proportional to exposure.** Excludes clustering of claims from one occurrence; an account whose exposure falls at a different time of year from the portfolio's (a policy-year account written late in the year has fewer claims reported at its first valuation); and exposure measured with error. A random claim rate (a Cox process) makes reported and unreported counts dependent (Norberg 1993, section 6; Badescu, Lin and Tang 2015); A4 and the credibility count of P5 are the remedy within this model. A policy-year account read as an accident year breaks the "same shape within the year" clause, and the calculator warns.
- **A2, identical claim paths across accounts and years.** This is the assumption that does the work: it makes an account's open claims exchangeable with the portfolio's open claims of the same age. It excludes:
  - *Different settlement speed.* Open counts move with closure speed without any change in what remains to be paid (Berquist and Sherman 1977, pp. 133-134; Fisher and Lange 1973, p. 197; Taylor and Xu 2016, pp. 75 and 102). An account that settles its whole claim process more slowly has open claims that are younger in their settlement and carry more development than $d(j)$; an account that only closes more slowly has open claims whose development is already complete. The study's account settlement-speed and closure-lag scenarios measure each.
  - *Different case-reserve adequacy.* Incurred per open claim shifts, and $d(j)$ inherits the portfolio's adequacy (Berquist and Sherman 1977, p. 132; Theisen 1990, p. 286; Murphy and McLennan 2006, p. 215). An account handled by a different office may differ from the portfolio. Portfolio-wide adequacy that changes over calendar time distorts both the chain ladder and the calibrated $d$.
  - *Different severity or mix.* $S$ and $d(j)$ are portfolio averages over a mixture of classes (Norberg 1993, Theorem 3, p. 111); Berquist and Sherman (1977, pp. 129 and 177) advise reviewing large risks separately.
  - *Calendar-year shocks* that move all open claims together: law changes, court rulings, claims-department changes (Mack 1993, p. 215; Schnieper 1991, p. 115; Schlemmer and Tarkowski 2013, p. 2).
  - *Counts recorded differently.* Closing rules, small-claim file thresholds and reinsurance change what an open count means (Berquist and Sherman 1977, pp. 128-131 and 180; Taylor and Xu 2016, pp. 76 and 118). Portfolio and account must count claims, including those closed without payment, the same way.
- **A3, no development signal in the current incurred.** Excludes case reserves that track final size, the usual situation, where an open claim with a large reserve carries more development than one with a small reserve. Claims open at later ages are the more severe ones (Adler and Kline 1988, abstract; Fisher and Lange 1973, p. 193; Taylor and Xu 2016, p. 86; Korn 2015, p. 11; Bradley 2011), which the estimator absorbs through $d(j)$ by age, but within an age an account with one large open claim departs from $d(j)$. P2 still holds given the counts, so the estimator remains unbiased; what is lost is efficiency, and P7 no longer orders the estimators. The study's baseline scenario deliberately violates A3, and the case-reserve ceiling measures the loss.
- **A4, one gamma frequency relativity per account.** Excludes frequency that drifts across an account's years and a dispersion of account frequencies different from the one implied by $K$.

Two further failure modes sit in the parameters rather than the assumptions:

- **Reopened claims.** Closed claims develop, and counting closed as reported minus open turns a reopening into a negative closure (Adler and Kline 1988, PDF p. 14; Taylor and Xu 2016, p. 80; Lindholm and Zakrisson 2022, eq. 4.5). The estimator carries reopening in $c(j)$; left at its default of 0 it is absorbed into $d$ in the direction P9 gives.
- **Severity that depends on report lag.** Late reports are not average claims (Murphy and McLennan 2006, p. 212; Schlemmer and Tarkowski 2013, pp. 13-14; Korn 2015, p. 11). This is $r(j)$; left at 1 when it is not, the error is absorbed into $d$ as P9 states.

Finally, Taylor and Xu (2016, section 7, p. 102) find count-based methods add little when closure rates are stable. Their comparison is over time within one portfolio; here the question is whether one account's mix differs from the portfolio's, which it does by chance even when the claim process is the same (P3).

## 10. Candidate and benchmark formulas

All estimators share one interface: they take the portfolio calibration and one account's rows and return, for each row, ultimate loss, ultimate count and the split of the ultimate into reported, development on open claims, development on closed claims and not-yet-reported claims, plus any fallback used. Notation as above; $f = f(j_y)$, $F = F(j_y)$, $S = S_{i_y}$, $o_\text{port}(j) = \sum_i O_{ik} / \sum_i n_{ik}$ the portfolio's open share in the column.

**`status`.** Section 4 with Section 7's $d$, default $c = 0$, $r = 1$, and Section 8's $M$ (credibility with exposure, pooled without). `status`, `status-severity`, `status-regression` and `known-count` all return the ultimate count $\hat N = n + M$.

**`status-severity`.** `status` with $d$, $c$ and $r$ scaled by the account's credibility-weighted severity relativity $h$:

$$
\hat U = I + h\,S\,(dO + cC + rM), \quad h = Z_s \hat h + (1 - Z_s), \quad \hat h = \frac{\sum_y I_y}{\sum_y n_y\, I_{i_y k_y} / n_{i_y k_y}}, \quad Z_s = \frac{\sum_y n_y}{\sum_y n_y + K_s}.
$$

$\hat h$ compares the account's reported incurred with what its reported counts would carry at the portfolio's incurred per reported claim in the same cell. Because open claims carry more incurred than closed ones, $\hat h$ is partly confounded with the account's open share; credibility damps the confusion for small accounts. $K_s$ is a stated assumption tuned on the calibration run.

**`status-regression`.** $d$, $c$ and $r$ fitted from the triangles' one-step changes instead of the column balance. For each step $k$ (age $j_k$ to $j_{k+1}$) and each accident year $i$ with both cells observed, with $\Delta I_{ik} = I_{i,k+1} - I_{ik}$ and $\Delta n_{ik} = n_{i,k+1} - n_{ik}$ the newly reported count, fit by least squares without intercept across accident years

$$
\frac{\Delta I_{ik}}{S_i} = \alpha_k O_{ik} + \beta_k C_{ik} + \eta_k \Delta n_{ik}, \qquad
O_{i,k+1} = \pi^{O}_k O_{ik} + \pi^{C}_k C_{ik} + \pi^{N}_k \Delta n_{ik}.
$$

By P1 these are the conditional expectations of the step given the counts: $\alpha_k$ and $\beta_k$ are the one-step incurred change per open and per closed claim, $\eta_k$ the incurred at $j_{k+1}$ of a claim reported during the step (all in units of $S$), and $\pi^O_k$, $\pi^C_k$, $\pi^N_k$ the shares of open, closed and newly reported claims that are open at $j_{k+1}$. The to-ultimate values chain backward. Let $D_O(k)$ and $D_C(k)$ be the expected remaining development of a claim open or closed at $j_k$ and $R(k)$ the expected ultimate of a claim reported during step $k$:

$$
\begin{aligned}
D_O(k) &= \alpha_k + \pi^O_k D_O(k+1) + (1 - \pi^O_k) D_C(k+1), \\
D_C(k) &= \beta_k + \pi^C_k D_O(k+1) + (1 - \pi^C_k) D_C(k+1), \\
R(k) &= \eta_k + \pi^N_k D_O(k+1) + (1 - \pi^N_k) D_C(k+1), \\
d(j_k) &= D_O(k), \quad c(j_k) = D_C(k), \\
r(j_k) &= \frac{\sum_{k \le l < b} \big(F(j_{l+1}) - F(j_l)\big)\, R(l) + \big(1 - F(j_b)\big)\, r(j_b)}{1 - F(j_k)} .
\end{aligned}
$$

The recursion treats a claim's future as depending only on its current status, which is what the triangles can see. Let $b$ be the first age whose step regression has fewer than $m_\text{min}$ accident years or a singular design (the last age if every step fits). At $b$ and every later age the recursion starts from the balance values of Section 7: $D_O = d(j)$, $D_C = c(j)$, and claims still unreported are priced at $r(j)$. The fitted open shares $\pi$ are clipped to $[0, 1]$ before chaining. $m_\text{min}$ is tuned on the calibration run. Section 8's $M$ is used unchanged. By P8 the per-step fits are imprecise and their precision does not improve with portfolio size; the study measures whether they still beat the balance.

**`known-count`.** `status` with the account's open share replaced by the portfolio's: $O \to o_\text{port}(j)\, n$ and $C \to (1 - o_\text{port}(j))\, n$:

$$
\hat U = I + S\,n\,\big[d\, o_\text{port} + c\,(1 - o_\text{port})\big] + r S M .
$$

It differs from `status` only through the account's open share, so the gap between the two isolates the open-claim adjustment. Its known-claim development equals the portfolio factor's in expectation for an account whose reported incurred per claim matches the portfolio's, so its gap to `portfolio-factor` (`book-factor` in the code) is, in that sense, the unreported part.

**`portfolio-factor`.** $\hat U = f I$, $\hat N = n/F$.

**`open-ratio`** (the user's rule per claim). $\hat U = I\,\big(1 + (f - 1)\, o / o_\text{port}(j)\big)$ with $o = O/n$ ($\hat U = I$ when $n = 0$), $\hat N = n/F$.

**`open-dollar`** (the user's rule per dollar). All of the portfolio's development at the age spread per open claim in units of severity: $\hat U = I + d_0(j)\, S\, O$ with $d_0(j) = \sum_i (U_i - I_{ik}) / \sum_i S_i O_{ik}$, the balance with $c = r = 0$ and no unreported term. $\hat N = n/F$. By P4 its factor is $1 + (f - 1)\,(SO/I)/(\sum_i S_i O_{ik} / \sum_i I_{ik})$ when the column is one accident year.

**`blend`.** $\max\{0,\; w\,(I + D_\text{status}) + (1 - w)\, f I\}$ for $w \in \{0.25, 0.5, 0.75\}$, where $D_\text{status} = dSO + cSC + rSM$ is the status development before its floor at zero, and the same weights on the counts. This differs from blending the floored status estimate only when the status estimate is negative, which needs negative development per open claim.

The following need exposure. The account-year's expected ultimate at portfolio rates is $\text{EL}_y = E_y\, U_{i_y}/E_{i_y}$ and its expected count $\text{EN}_y = E_y\, N_{i_y}/E_{i_y}$.

**`theisen-hybrid`.** Theisen's hybrid: known-loss development on reported incurred weighted by $P$, expected-loss development on unreported weighted by $1 - P$,

$$
\hat U = I + (f - 1)\,P\, I + \Big(1 - \frac{1}{f}\Big)(1 - P)\,\text{EL}, \qquad P(j) = \frac{\sum_i \big[U_i - I_{ik} - r S_i (N_i - n_{ik})\big]}{\sum_i (U_i - I_{ik})},
$$

$P$ being the portfolio's share of development at age $j$ that comes from reported claims, taken from the column balance. $\hat N = n + (1 - F)\,\text{EN}$.

**`bornhuetter-ferguson`.** $\hat U = I + (1 - 1/f)\,\text{EL}$, $\hat N = n + (1 - F)\,\text{EN}$.

**`benktander`.** $\hat U = I + (1 - 1/f)\,\hat U_\text{BF}$, $\hat N = n + (1 - F)\,\hat N_\text{BF}$.

**`cape-cod`.** The expected loss per unit of exposure is estimated from the account's own rows, $\text{ELR} = \sum_y I_y / \sum_y (E_y / f_y)$, and $\hat U = I + (1 - 1/f)\,E_y\,\text{ELR}$; likewise for counts with $\sum_y n_y / \sum_y (E_y F_y)$.

**Ceilings** (simulation only; they read claim-level truth the calculator never has):

- **`oracle-status-portfolio` (`oracle-status-book` in the code).** Section 4 with the true portfolio-wide $d^*$, $c^*$, $r^*$, $F^*$, the true expected severity $S^*$ and the true expected unreported count $M^* = \Lambda_a (1 - F^*)$, with $\Lambda_a$ the account-year's true expected count.
- **`oracle-status-account`.** The same with the account's own true $d$, $c$, $r$, $F$ and $S$, measured on a grid of the account relativities and interpolated to the account.
- **`oracle-case`.** The open claims of the calibration run at each age are split into 50 bands of equal count by current incurred. Each open claim's expected ultimate is read off the line through the bands' (mean incurred, true mean ultimate) points, extended beyond the largest band along its last segment; each closed claim is developed by $c^* S^*$ and the unreported part is $r^* S^* M^*$. Reading the line, rather than giving every claim in a band the band's mean ultimate, keeps the widest band, the top one, from assigning one ultimate to claims whose incurred differs tenfold. Its gap to `oracle-status-portfolio` measures what a case outstanding triangle could add.

## 11. Worked examples

### 11.1 A 3 by 3 portfolio

Accident years 1 to 3, ages 12, 24 and 36 months, tails 1.000, $c = 0$, $r = 1$, minimum support 1.

| Accident year | $n$ at 12, 24, 36 | $O$ at 12, 24, 36 | $I$ at 12, 24, 36 |
|---|---|---|---|
| 1 | 8, 10, 10 | 3, 1, 1 | 500, 800, 1000 |
| 2 | 8, 10 | 5, 3 | 500, 800 |
| 3 | 8 | 4 | 550 |

**Factors.** Incurred: $\phi_{12} = (800 + 800)/(500 + 500) = 1.6$, $\phi_{24} = 1000/800 = 1.25$, so $f(12) = 2.0$, $f(24) = 1.25$, $f(36) = 1.0$. Counts: $(10 + 10)/(8 + 8) = 1.25$ and $10/10 = 1$, so $F(12) = 0.8$, $F(24) = F(36) = 1$.

**Ultimates.** $U_1 = 1000$, $U_2 = 800 \times 1.25 = 1000$, $U_3 = 550 \times 2 = 1100$. $N_i = 10$ for each. $S_1 = S_2 = 100$, $S_3 = 110$.

**Age 12.** Numerator: $(1000 - 500 - 100 \times 2) + (1000 - 500 - 100 \times 2) + (1100 - 550 - 110 \times 2) = 300 + 300 + 330 = 930$. Denominator: $100 \times 3 + 100 \times 5 + 110 \times 4 = 1240$. $d(12) = 930/1240 = 0.75$. Support 12.

**Age 24.** Numerator: $(1000 - 800 - 0) + (1000 - 800 - 0) = 400$. Denominator: $100 \times 1 + 100 \times 3 = 400$. $d(24) = 1.0$. Support 4.

**Age 36.** Numerator: $1000 - 1000 - 0 = 0$. Denominator: $100 \times 1 = 100$. $d(36) = 0$. Support 1.

**Column 12 balance.** Accident year 1: $500 + 0.75 \times 100 \times 3 + 100 \times 2 = 925$; year 2: $500 + 375 + 200 = 1075$; year 3: $550 + 330 + 220 = 1100$. Total $3100 = 1000 + 1000 + 1100$. Years 1 and 2 are off by $-75$ and $+75$: the balance holds for the column, not for each year.

**Latest diagonal.** Year 1 at 36: $1000 + 0 - 1000 = 0$. Year 2 at 24: $800 + 1.0 \times 100 \times 3 - 1000 = +100$. Year 3 at 12: $550 + 330 + 220 - 1100 = 0$.

**Portfolio open shares.** $o_\text{port}(12) = 12/24 = 0.5$, $o_\text{port}(24) = 4/20 = 0.2$, $o_\text{port}(36) = 0.1$.

**Rows that partition a column.** Split year 1's 12-month cell into account A ($n = 3$, $O = 0$, $I = 150$, exposure share 0.4) and account B ($n = 5$, $O = 3$, $I = 350$, share 0.6). The cell's projected unreported count is $N_1 - n_{11} = 2$, so $M_A = 0.8$ and $M_B = 1.2$. Then $\hat U_A = 150 + 100 \times 0.8 = 230$ and $\hat U_B = 350 + 0.75 \times 100 \times 3 + 100 \times 1.2 = 695$, summing to 925, the cell's value above. Doing the same in years 2 and 3 returns the column total 3100.

**One account-year.** In accident year 3 at 12 months, a one-year account with $n = 4$, $I = 200$ and no exposure has $M = 4 \times 0.2/0.8 = 1$. With $O = 0$: $\hat U = 200 + 110 \times 1 = 310$, factor 1.55, against the portfolio factor's 400. With $O = 2$: $\hat U = 200 + 0.75 \times 110 \times 2 + 110 = 475$. With $O = 4$: $\hat U = 640$, factor 3.2. Each extra open claim adds $dS = 82.5$.

### 11.2 Two claims: per dollar against per claim

A portfolio at an age with nothing unreported has two claims: one open with incurred 300 that will develop by 100, and one closed at 100. Portfolio incurred is 400, ultimate 500, $f = 1.25$, $o_\text{port} = 0.5$, and development per open claim is $dS = 100$.

An account holds one open claim with incurred 300 ($o = 1$). Its expected ultimate is 400, factor 1.333.

- Per dollar (`open-dollar`, P4): $300 + 0.25 \times 400 \times 1/1 = 400$, factor 1.333, the true value.
- Per claim (`open-ratio`): $300 \times (1 + 0.25 \times 1/0.5) = 450$, factor 1.5.

The per-claim form overstates because the account's incurred per claim (300) exceeds the portfolio's (200). An account holding one open claim with incurred 200, equal to the portfolio's incurred per claim, gets $200 + 100 = 300$ from both forms, factor 1.5, and that is its expected ultimate under A3.

## 12. Differences from the planning formulas

The planning document gave the formulas this note proves. Three points differ or are made precise here.

1. **`known-count`.** Planning described it as `status` with the account's open share replaced by the portfolio's, "so only the unreported part differs from `book-factor`". Replacing the open share leaves the known-claim development proportional to the account's reported count, while the portfolio factor's is proportional to its reported incurred. The two agree in expectation for an account whose incurred per reported claim is the portfolio's, not exactly. The definition here follows the first half of the planning description, which also makes `known-count` and `status` coincide when the account's open share equals the portfolio's.
2. **P6 with credibility counts.** Planning said the column differs "by an amount that is zero in expectation". The difference has two parts, the credibility relativities and the departure of each older accident year's reporting from the chain-ladder pattern; both are zero in expectation, the second only when the reporting pattern is the true one. Both are stated above.
3. **P9 and the tail.** Planning said a tail factor that is too low pushes $d$ down at every age. The limit is stated and proved above; it holds for every age provided $c$ and $r$ are right, by the argument at the end of P9.

## Appendix: numerical checks

Every result is checked independently of its proof in `tests/theory/`. The algebraic results (P4, P6, P8) are checked on the fixtures of Section 11. The others are checked on simulated data with a fixed seed, claim-level parameters measured on a separate calibration portfolio at 60 times the default exposure (about one million claims), and a stated maximum standard error so a check cannot pass for lack of power. Every check has a control that must fail. A test sample of "4,000 accounts" means accounts with 10 expected claims a year over ten accident years, each account-year observed at 12 months: 40,000 independent account-years. Scenarios are those of [simulation-parameters.md](simulation-parameters.md); T0 is the scenario built to satisfy A1 to A3 exactly. A check passes when the statistic is within three standard errors of its target; a control fails when it is more than three standard errors away.

| Result | Check | Sample | Maximum standard error | Measured | Control | Control measured |
|---|---|---|---|---|---|---|
| P1 | Open, closed and unreported counts pairwise uncorrelated; variance over mean equal to 1 | T0, 4,000 accounts | 0.01 for correlations, 0.02 for dispersion | Correlations 0.009, -0.008, -0.001 (se 0.005); dispersion 0.998, 1.006, 0.992 (se 0.008) | Reported and unreported counts correlated under random frequency (S1-high) | Correlation 0.513, se 0.004 |
| P2 | Mean of true ultimate minus the estimator with true parameters is zero in every open-count stratum (0 to 6, 7 or more), and its slope on the open count is zero | T0, 4,000 accounts | 0.3 S per stratum, 0.02 for the slope | Largest stratum deviation 2.6 se (open count 1: 0.18 S, se 0.07); slope -0.010, se 0.009 | Under a closure lag (S3b-high) the error (estimate minus truth) rises with the open count | Slope 0.084 S per open claim, se 0.010 |
| P3 | Mean of $(fI - U)/n$ by open-share stratum equals the bias expression of P3, using the measured $s_O$, $s_C$, $d$, $r$, $F$ and $f$ | S0, five samples of 4,000 accounts (seeds 13 to 17), 199,955 account-years with a reported claim | 0.02 S per stratum | Stratum means -0.005, 0.012, -0.016, -0.087, -0.213 against predictions -0.011, 0.013, -0.021, -0.082, -0.223 (largest gap 1.7 se) | The same expression without the $(f - 1)(s_O - s_C)$ term | Predictions 0.123, 0.069, -0.034, -0.166, -0.387: misses by up to 18 se |
| P4 | Per-dollar rule returns the true factor; per-claim rule does not unless incurred per claim equals the portfolio's; status factor excess equals the per-dollar ratio | Two-claim fixture and three further accounts | exact | Equal to 1e-12 | Per-claim factor on the all-open account | 1.5 against the true 1.333 |
| P5 | (a) With known frequency the unreported count is flat in the reported count. (b) With gamma frequency the five-year unreported count follows the credibility formula with $K = 1/\text{CV}^2$ | (a) T0, 4,000 accounts. (b) S1-high, 4,000 accounts with five years at the study valuation | (a) 0.005 for the slope. (b) 0.07 per tercile of reported count | (a) Slope 0.001, se 0.002. (b) Tercile differences 0.001, 0.032, -0.088 (se 0.028, 0.040, 0.055) | The flat exposure-only count under S1-high | Tercile differences -1.31 and +1.45 claims in the outer terciles (se 0.03 and 0.06) |
| P6 | Rows with exposure-share unreported counts return the column's chain-ladder ultimates; credibility rows differ by the stated $\Delta$ | 3 by 3 fixture | exact | Equal to 1e-12 | Unreported counts from each row's own reported count, on a fixture whose reporting and severity differ by accident year | Column total off the portfolio's |
| P7 | Mean of (portfolio factor minus status) times (status minus truth) is zero | T0, 4,000 accounts, realized ultimates | 0.08 S² | 0.0002 S², se 0.056 | The same mean under S0, where development scales with incurred, with the truth replaced by its expectation given each reported claim's incurred (see below) | -3.55 S², se 0.10 |
| P8 | Two closed-load and late-report settings reproduce the same column totals but price an account with no reported claims differently | 3 by 3 fixture with exposure | exact | Equal totals; ultimates in ratio 1.5, the ratio of the two late-report relativities | Keeping $d$ from the first setting while changing the split | Column total off the portfolio's |
| P9 | Calibrated $d$ at the default $c = 0$, $r = 1$ equals the limit expression at 12 to 48 months | One portfolio of each of S8-high (reopenings) and S7-high (severe late reports) at 40 times the default exposure, with true values measured on the same portfolio | 0.02 absolute | Largest gap 0.014 (S7-high, 36 months) | The calibrated $d$ against the true $d^*$ | Gaps 0.07 to 0.40 |

Notes on three checks:

- **P3.** The check pools the five test samples that were examined while it was built. The first sample alone (seed 13) put the highest open-share stratum 3.1 standard errors from the prediction; four independent samples put every stratum within 2 standard errors. With heavy-tailed claims the per-stratum standard error is itself noisy, so the check pools the samples rather than choosing one.
- **P7.** With heavy-tailed claims whose development scales with incurred, the cross term computed with realized ultimates has a standard error near 1.9 S² even at 80,000 account-years, so the control could not fail. Because portfolio factor minus status is a function of the reported claims' incurred values, the cross term is unchanged when the realized ultimate is replaced by its conditional expectation given each reported claim's incurred, status and age (the tower property). The control uses that replacement, with the conditional expectation read off the 50-band line of the case-reserve ceiling measured on the calibration portfolio. The main check under T0 keeps the realized ultimate, since there the replacement would be nearly the status estimate itself. The control's standard-error cap was first set at 0.1 and failed on a standard error of 0.104 while the statistic was 34 standard errors from zero; the cap is now 0.25, a twelfth of the effect measured in exploration.
- **P9.** The calibration uses the true tail factors measured on the same portfolio, so the comparison isolates the effect of the assumed $c$ and $r$.

## References

Full citations, links, reading status and the pages used are in [literature-review.md](literature-review.md). The proofs rely on: Last and Penrose (2017, *Lectures on the Poisson Process*) and Norberg (1993) for the marking, class-independence and conditional properties of marked Poisson processes; Mayerson (1964) and Jewell (1974) for gamma-Poisson credibility, with Brosius (1993) and Robbin (1986) for its use on unreported counts; Durrett (2019, *Probability: Theory and Examples*, version 5) for the orthogonality of conditional expectation; Badescu, Lin and Tang (2015) for the dependence of reported and unreported counts under a random rate; Theisen (1990) for the reported and unreported split of development; Lindholm and Zakrisson (2022) for expected future payments linear in the open count; Mack (1993) and Friedland (2010, chapters 7, 9 and 10) for the chain-ladder, Bornhuetter-Ferguson, Benktander and Cape Cod forms, with Mack (2000) for Benktander; and the sources named in Section 9 for the failure modes.
