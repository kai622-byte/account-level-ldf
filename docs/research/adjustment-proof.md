# Proof of the account-level adjustment, with a Lean 4 check

This document proves one finding from start to finish. It can be read without [methodology.md](methodology.md); it uses that note's notation, and its steps 1 to 6 correspond to the note's results P1 to P5 and to section 13 of [simulation-findings.md](simulation-findings.md).

**The finding.** A book's age-to-ultimate factor, fitted on triangles that aggregate tens of accounts, is unbiased over all accounts but biased for one account once that account's own claim status is known. For an account-year at age $j$ with reported incurred $I$, $O$ open claims and $C$ closed claims, the account-level estimate is

$$
\hat U \;=\; I \;+\; d(j)\,S\,O \;+\; c(j)\,S\,C \;+\; r(j)\,S\,M .
$$

**How it is checked.** Every step has a complete proof on paper below. Part of each step is also checked by the Lean 4 proof assistant against the Mathlib library. The Lean check covers the count identities and the algebra: the Poisson thinning identity, the conditional mean of the unreported count, the binomial law, mean and variance of the open share, the bias identity, the open-ratio identity and its counterexample, the gamma-Poisson posterior mean from the gamma integral, its credibility form and limits, and the sign of the bias coefficient. The Lean check does not cover the statements about individual claim paths: that the claims in a class are independent draws from that class, and the conditional expectations of dollar amounts built on it. Those rest on the paper proofs here and on one cited theorem. Section 9 gives the exact boundary, theorem by theorem. The finding as a whole is therefore proved on paper, with its count-level and algebraic parts machine-checked; it is not machine-checked end to end.

## 1. Setting

Fix one accident year and one valuation age $j$. A *claim* is a pair $Z = (T, \xi)$: an occurrence time $T$ in the accident year and a path $\xi$ giving the claim's report delay, its status over time, its incurred over time and its ultimate. From $Z$ one reads, at age $j$:

- its **class**: open (reported and open), closed (reported and closed) or unreported. Every claim is in exactly one;
- its reported incurred $I_\text{claim}$, which is zero for an unreported claim;
- its ultimate $X$ and its remaining development $D = X - I_\text{claim}$.

For one account-year, $N$ is the ultimate claim count and $Z_1, \dots, Z_N$ are its claims. $O$, $C$ and $N^U$ are the numbers of open, closed and unreported claims, $n = O + C$ the reported count, $I = \sum_l I_{\text{claim},l}$ the reported incurred and $U = \sum_l X_l$ the ultimate loss.

### Notation

| Symbol | Definition |
|---|---|
| $Q$ | the distribution of one claim $Z$ |
| $p_O, p_C, p_U$ | probability under $Q$ that a claim is open, closed, unreported at age $j$; $p_O + p_C + p_U = 1$ |
| $Q_O, Q_C, Q_U$ | $Q$ conditioned on the class (the "class law"), defined when the class has positive probability |
| $F = p_O + p_C$ | share of ultimate counts reported by age $j$ |
| $o_\text{book} = p_O / F$ | expected open share of reported claims |
| $o = O/n$ | the account-year's own open share |
| $S = \mathbb{E}[X]$ | expected ultimate severity |
| $s_O, s_C$ | $\mathbb{E}[I_\text{claim} \mid \text{open}]$, $\mathbb{E}[I_\text{claim} \mid \text{closed}]$ |
| $d$, $c$ | $\mathbb{E}[D \mid \text{open}]/S$, $\mathbb{E}[D \mid \text{closed}]/S$ |
| $r$ | $\mathbb{E}[X \mid \text{unreported}]/S$ |
| $\Lambda$ | expected ultimate count of the account-year |
| $\bar n = \Lambda F$ | expected reported count |
| $M$ | expected count of claims not yet reported, given what is known |
| $f$ | $\mathbb{E}[U]/\mathbb{E}[I]$, the book factor |
| $\pi(k; \lambda)$ | the Poisson probability $e^{-\lambda}\lambda^k / k!$ |

All of these depend on the age $j$; the argument is written for one age and the dependence is not shown.

### Assumptions

- **A0 (finite means).** $\mathbb{E}|X| < \infty$ and $\mathbb{E}|I_\text{claim}| < \infty$ under $Q$, and $\mathbb{E}[I_\text{claim}] > 0$.
- **A1 (arrivals).** The claims of an account-year occur as a Poisson process in time over the accident year, with finite mean measure $\mu$ of total mass $\Lambda > 0$. $\mu$ is proportional to the account-year's exposure and has the same shape within the year for every account. Different account-years are independent.
- **A2 (claim paths).** Given the occurrence times, the paths are independent, the path of a claim occurring at $t$ being drawn from a distribution $P(t, \cdot)$ that is the same for every account.
- **A3 (no development signal in the current incurred).** Within the open class and within the closed class, $\mathbb{E}[D \mid \text{class}, I_\text{claim}] = \mathbb{E}[D \mid \text{class}]$.
- **A4 (account frequency).** Each account has one frequency relativity $\Theta$, gamma distributed with mean 1 and shape $K$ (so rate $K$ and variance $1/K$), the same in all its accident years and independent of the claim paths. Given $\Theta$, A1 holds with $\Lambda$ replaced by $\Theta\Lambda$, and the account's years are independent.

Steps 1 to 4 and 6 use A0 to A2 with $\Lambda$ known, and A3 only where stated. Step 5 replaces the known $\Lambda$ by A4.

### The working form of A1 and A2

Every proof below starts from this consequence of A1 and A2:

> **(M)** $N$ is Poisson with mean $\Lambda$, and given $N$ the claims $Z_1, \dots, Z_N$ are independent with the common distribution $Q(dt, d\xi) = \Lambda^{-1}\mu(dt)\,P(t, d\xi)$.

(M) follows from A1 and A2 by one published theorem: a Poisson process with finite mean measure $\mu$, $0 < \mu(\text{year}) < \infty$, has the distribution of a *mixed binomial process*, a Poisson number of independent points with distribution $\mu/\Lambda$ (Last and Penrose 2017, Proposition 3.8, p. 23; the definition is their Definition 3.4, pp. 20-21; Norberg 1993, Theorem 1, p. 101, states the same for the marked claims process). Attaching to each point an independent path drawn from $P(t,\cdot)$, as A2 says, makes the pairs $(T_l, \xi_l)$ independent with distribution $Q$. A reader who prefers to assume (M) directly, "Poisson claim count, independent identically distributed claims", needs no point-process theory at all for what follows.

Under (M) the book, being a union of independent account-years, satisfies (M) too, with the sum of the accounts' $\Lambda$ and the same $Q$. So $Q$ and everything defined from it ($p$, $F$, $S$, $s_O$, $s_C$, $d$, $c$, $r$, $f$) are book quantities and apply to every account.

**Scope.** The proof treats these book quantities as known. A book of tens of accounts estimates them from its triangles with an error that this document does not treat; the methodology note's P6, P8 and P9 do.

## 2. Step 1: thinning

**Theorem 1.** Assume (M). Let $a, b, m \ge 0$ be integers and list the claims of each class in the order of their index $l$. For measurable sets $G_O$ of $a$-tuples of open claims, $G_C$ of $b$-tuples of closed claims and $G_U$ of $m$-tuples of unreported claims,

$$
\mathbb{P}\big(O = a,\ C = b,\ N^U = m,\ \text{open claims} \in G_O,\ \text{closed} \in G_C,\ \text{unreported} \in G_U\big)
= \pi(a; \Lambda p_O)\,\pi(b; \Lambda p_C)\,\pi(m; \Lambda p_U)\; Q_O^{\otimes a}(G_O)\, Q_C^{\otimes b}(G_C)\, Q_U^{\otimes m}(G_U). \tag{1.1}
$$

Consequently:

1. $O$, $C$ and $N^U$ are independent Poisson variables with means $\Lambda p_O$, $\Lambda p_C$ and $\Lambda p_U$.
2. Given the three counts, the claims in each class are independent draws from that class's law, and the three classes are independent of one another.
3. The unreported count together with the unreported claims is independent of the open and closed counts together with the open and closed claims.
4. Given $n = O + C \ge 1$, $O$ is binomial with $n$ trials and probability $o_\text{book}$.

(If a class has probability zero it is empty with probability one, and the statements about it are vacuous.)

**Proof.** *The count identity.* For any real $\Lambda$ and any $p_O + p_C + p_U = 1$,

$$
\pi(a + b + m; \Lambda)\,\frac{(a+b+m)!}{a!\,b!\,m!}\,p_O^a\,p_C^b\,p_U^m \;=\; \pi(a; \Lambda p_O)\,\pi(b; \Lambda p_C)\,\pi(m; \Lambda p_U), \tag{1.2}
$$

because the factorial $(a+b+m)!$ cancels, $e^{-\Lambda} = e^{-\Lambda p_O} e^{-\Lambda p_C} e^{-\Lambda p_U}$, and $\Lambda^{a+b+m} p_O^a p_C^b p_U^m = (\Lambda p_O)^a (\Lambda p_C)^b (\Lambda p_U)^m$.

*Rectangles.* Write $k = a + b + m$ and take first $G_O = B_1 \times \dots \times B_a$ with each $B_i$ a set of open claims, and likewise $G_C = B'_1 \times \dots \times B'_b$, $G_U = B''_1 \times \dots \times B''_m$. Fix a labelling of the indices $1, \dots, k$ by classes with $a$ labels "open", $b$ "closed" and $m$ "unreported". The event that $N = k$, that each claim has the class its index is labelled with, and that the $i$-th open claim lies in $B_i$, the $i$-th closed in $B'_i$ and the $i$-th unreported in $B''_i$, asks each of the $k$ claims to lie in one prescribed set. By (M) the claims are independent with distribution $Q$ and independent of $N$, so the event has probability

$$
\pi(k; \Lambda) \prod_{i} Q(B_i) \prod_i Q(B'_i) \prod_i Q(B''_i)
= \pi(k; \Lambda)\; p_O^a\, p_C^b\, p_U^m \prod_i Q_O(B_i) \prod_i Q_C(B'_i) \prod_i Q_U(B''_i),
$$

using $Q(B) = p_O\, Q_O(B)$ for a set $B$ of open claims and the same for the other classes. This does not depend on the labelling. Different labellings give disjoint events, there are $k!/(a!\,b!\,m!)$ of them, and their union is the event in (1.1). Summing and applying (1.2) gives (1.1) for rectangles.

*General sets.* Both sides of (1.1) are finite measures in $(G_O, G_C, G_U)$ on the product space of tuples. They agree on rectangles, which are closed under intersection and generate the product σ-field, so they agree on all measurable sets (uniqueness of measures on a π-system).

*Consequences.* Taking the $G$'s to be everything in (1.1) gives the joint probability of the counts as a product of three Poisson probabilities, which is consequence 1. Dividing (1.1) by that product gives the conditional law of the claims given the counts as the product $Q_O^{\otimes a} \otimes Q_C^{\otimes b} \otimes Q_U^{\otimes m}$, which is consequence 2. The right side of (1.1) is a function of $(a, b, G_O, G_C)$ times a function of $(m, G_U)$, which is consequence 3. For consequence 4, $n = O + C$ is Poisson with mean $\Lambda F$ as a sum of independent Poisson variables, and

$$
\frac{\pi(a; \Lambda p_O)\,\pi(b; \Lambda p_C)}{\pi(a + b; \Lambda F)} = \binom{a+b}{a}\, o_\text{book}^{\,a}\,(1 - o_\text{book})^{b}. \qquad \square
$$

**Published theorem.** The general statement, for Poisson processes on any space and marks whose law may depend on the point, is the marking theorem with the restriction theorem: a position-dependent marking of a Poisson process is a Poisson process on the product space (Last and Penrose 2017, Definition 5.3, p. 40, and Theorem 5.6, p. 42), and its restrictions to disjoint sets are independent Poisson processes (Theorem 5.2, p. 39, and Theorem 5.8, p. 43). Norberg (1993, Theorem 2, p. 104) states it for exactly this split of claims into settled, reported-not-settled and not-reported. The proof above does not use these; it needs only (M). The count identity (1.2) is the computation in Last and Penrose's proof of their Proposition 3.5 (p. 21).

**Lean.** Identity (1.2) is `Ldf.poisson_thinning_three`, restated on Mathlib's Poisson measure in `Ldf.poisson_thinning_three_measure`, and for any finite number of classes in `Ldf.poisson_thinning`. The binomial identity of consequence 4 is `Ldf.open_given_reported_binomial`. The passage from (M) to (1.1), that is the counting of labellings, the extension from rectangles and the three independence consequences, is **paper proof only**: it is a statement about probability measures on a general space of claim paths. Neither it nor the cited step from A1 and A2 to (M) was formalized; Mathlib at this version has the Poisson distribution on the natural numbers but no Poisson point processes, so the marking theorem would have to be built from nothing.

## 3. Step 2: the conditional expectation

**Theorem 2.** Assume A0 and (M), with $\Lambda$ known. Then

$$
\mathbb{E}[U - I \mid O, C] \;=\; d\,S\,O + c\,S\,C + r\,S\,M, \qquad M = \Lambda\,p_U = \Lambda(1 - F).
$$

In particular $\mathbb{E}[N^U \mid O, C] = \Lambda(1-F)$: the expected unreported count does not depend on the reported counts.

**Proof.** Split the remaining development by class:

$$
U - I = \sum_{\text{open}} D_l + \sum_{\text{closed}} D_l + \sum_{\text{unreported}} X_l .
$$

Condition on $O = a$, $C = b$. By consequence 2 of Theorem 1 the open claims are $a$ independent draws from $Q_O$, so the first sum has conditional mean $a\,\mathbb{E}[D \mid \text{open}] = dS\,a$; likewise the second has conditional mean $cS\,b$. By consequence 3 the third sum is independent of $(O, C)$, so its conditional mean is its mean. Given $N^U = m$ it is a sum of $m$ draws from $Q_U$ with mean $m\,rS$ (consequence 2), and $N^U$ is Poisson with mean $\Lambda p_U$ (consequence 1), so the mean is $\Lambda p_U\, rS = rSM$. A0 makes every expectation finite. $\square$

**Theorem 2′ (what is needed to condition on the incurred as well).** Assume A0 and (M) with $p_O > 0$ and $p_C > 0$. The following are equivalent.

- (i) A3 holds: $\mathbb{E}[D \mid \text{class}, I_\text{claim}] = \mathbb{E}[D \mid \text{class}]$ within the open class and within the closed class.
- (ii) $\mathbb{E}[U - I \mid O, C, I_{\text{claim},1}, \dots, I_{\text{claim},n}] = dSO + cSC + rSM$: the formula holds given the counts and every reported claim's incurred.
- (iii) $\mathbb{E}[U - I \mid O, C, I] = dSO + cSC + rSM$: the formula holds given the counts and the account-year's reported incurred.

So A3 is exactly the extra assumption: it is sufficient, and nothing weaker will do.

**Proof.** (i) ⇒ (ii). Condition on $O = a$, $C = b$. The reported claims are then independent (Theorem 1, consequence 2), so for an open claim $l$ the pair $(D_l, I_{\text{claim},l})$ is independent of the other claims' incurred values, and $\mathbb{E}[D_l \mid O, C, I_{\text{claim},1}, \dots] = \mathbb{E}[D_l \mid \text{open}, I_{\text{claim},l}] = dS$ by A3. The same holds for a closed claim with $cS$. The unreported part is independent of every reported quantity (consequence 3) and has mean $rSM$ as before.

(ii) ⇒ (iii). $I$ is a function of the individual incurred values, so the tower property applies.

(iii) ⇒ (i). The event $\{O = 1, C = 0\}$ has probability $\pi(1; \Lambda p_O)\pi(0; \Lambda p_C) > 0$. On it $I$ is the single open claim's incurred and $U - I = D_1 + \sum_\text{unreported} X_l$, where the open claim is a draw from $Q_O$ independent of the unreported part. So (iii) reads $\mathbb{E}[D \mid \text{open}, I_\text{claim}] + rSM = dS + rSM$, which is A3 for the open class. The event $\{O = 0, C = 1\}$ gives A3 for the closed class. $\square$

**What this says about the estimator.** $\hat U = I + dSO + cSC + rSM$ always satisfies $\mathbb{E}[\hat U - U \mid O, C] = 0$ (Theorem 2): it is unbiased whatever the account's open and closed counts. Under A3 it is more: $\hat U = \mathbb{E}[U \mid O, C, I]$, the best predictor of the ultimate from the counts and the reported incurred in mean square. Without A3 it stays unbiased given the counts but is no longer the conditional expectation given the incurred, because a large case reserve then carries information about development that the count does not.

**Published theorem.** The mean of a sum of a Poisson number of independent terms (Wald's identity) is used for the unreported part; it is derived above from Theorem 1 by conditioning on the count. Norberg (1993, section 5C, p. 106) states that the not-reported liability is independent of the reported information. Brosius (1993, pp. 7-8) states the count version: with Poisson claims and binomial reporting, "the expected number of outstanding claims does not depend on the number already reported".

**Lean.** The count statement, that under the joint law (1.2) the mean of the unreported count given $a$ open and $b$ closed claims is $\Lambda p_U$ for every $a$ and $b$, is `Ldf.unreported_conditional_mean`, with the two sums it divides proved to converge in `Ldf.splitJoint_hasSum_unreported_moment` and `Ldf.splitJoint_hasSum_reported`. The dollar statement of Theorem 2 and all of Theorem 2′ are **paper proof only**, for the reason given in step 1: they rest on consequence 2 of Theorem 1, the conditional law of claim paths.

## 4. Step 3: the bias of the book factor

Two identities hold under A0 and (M). By Wald's identity $\mathbb{E}[U] = \Lambda S$ and $\mathbb{E}[I] = \Lambda(p_O s_O + p_C s_C)$, so the book factor is

$$
f = \frac{S}{p_O s_O + p_C s_C}, \tag{3.1}
$$

the same for every account-year and for the book. Averaging the ultimate of one claim over its class,

$$
S = p_O (s_O + dS) + p_C (s_C + cS) + p_U\, rS . \tag{3.2}
$$

Subtracting, $(f - 1)(p_O s_O + p_C s_C) = (p_O d + p_C c + p_U r)\,S$: the book's excess over 1, applied to expected incurred, is the expected remaining development. Dividing by $F$,

$$
(f-1)\big(o_\text{book} s_O + (1 - o_\text{book}) s_C\big) = \big(o_\text{book}\, d + (1 - o_\text{book})\, c\big) S + rS\,\frac{1-F}{F}. \tag{3.3}
$$

**Theorem 3.** Assume A0 and (M), with $\Lambda$ known.

(a) $\mathbb{E}[fI - U] = 0$.

(b) For an account-year with $n = O + C > 0$,

$$
\frac{\mathbb{E}[fI - U \mid O, C]}{n} \;=\; \kappa\,\big(o_\text{book} - o\big) \;+\; rS\,\frac{1-F}{F}\Big(1 - \frac{\bar n}{n}\Big),
\qquad \kappa = (d - c)\,S - (f - 1)(s_O - s_C). \tag{3.4}
$$

(c) Given $n \ge 1$, the open share $o$ has mean $o_\text{book}$ and variance $o_\text{book}(1 - o_\text{book})/n$. So given $n$ the first term of (3.4) has mean zero and standard deviation $|\kappa| \sqrt{o_\text{book}(1 - o_\text{book})/n}$, and $\mathbb{E}[fI - U \mid n]/n$ is the second term.

**Proof.** (a) is the definition of $f$: $\mathbb{E}[fI - U] = f\,\mathbb{E}[I] - \mathbb{E}[U] = 0$.

(b) By consequence 2 of Theorem 1, $\mathbb{E}[I \mid O, C] = s_O O + s_C C$. By Theorem 2, $\mathbb{E}[U \mid O, C] = s_O O + s_C C + dSO + cSC + rSM$. Hence

$$
\mathbb{E}[fI - U \mid O, C] = (f - 1)(s_O O + s_C C) - dSO - cSC - rSM. \tag{3.5}
$$

Divide by $n$ and put $O = on$, $C = (1 - o)n$, $M = \Lambda(1-F) = \bar n (1-F)/F$:

$$
\frac{\mathbb{E}[fI - U \mid O, C]}{n} = (f-1)\big(o\, s_O + (1-o)\, s_C\big) - \big(o\, d + (1-o)\, c\big)S - rS\,\frac{1-F}{F}\,\frac{\bar n}{n}.
$$

Write $o = o_\text{book} + (o - o_\text{book})$ in the first two terms. The parts with $o_\text{book}$ combine by (3.3) into $rS(1-F)/F$. The parts with $(o - o_\text{book})$ are $(o - o_\text{book})\,[(f-1)(s_O - s_C) - (d-c)S] = \kappa\,(o_\text{book} - o)$. This is (3.4).

(c) By consequence 4 of Theorem 1, $O$ given $n$ is binomial$(n, o_\text{book})$, with mean $n\,o_\text{book}$ and variance $n\,o_\text{book}(1 - o_\text{book})$. Divide by $n$ and $n^2$. Given $n$ the second term of (3.4) is a constant. $\square$

**Zero on average, precisely.** The right side of (3.5) is linear in $(O, C)$ plus a constant and holds for every $(O, C)$, including $(0, 0)$. Its mean over account-years is therefore its value at the expected counts $(\Lambda p_O, \Lambda p_C)$, which is $\Lambda$ times the difference of the two sides of $(f-1)(p_O s_O + p_C s_C) = (p_O d + p_C c + p_U r)S$, that is zero. This is (a) again, obtained from (b). The two terms of (3.4) average out differently:

- the open-share term has mean zero given every $n \ge 1$;
- the unreported term, in dollars $rS\frac{1-F}{F}(n - \bar n)$, has mean $rSM\,\mathbb{P}(n = 0)$ over account-years with a reported claim. It is offset exactly by the account-years with no reported claim, where the book factor returns zero against an expected ultimate of $rSM$.

**Reading (3.4).** The book factor allots $(f - 1)$ of development to each dollar of reported incurred. Moving one reported claim from closed to open raises the account's expected remaining development by $(d - c)S$ and raises what the book factor allots by $(f-1)(s_O - s_C)$, because the open claim carries more incurred. $\kappa$ is the part the book factor misses. When $\kappa > 0$ the book factor overstates an account with a smaller open share than the book's and understates one with a larger share; step 6 gives the condition for the opposite sign. The standard deviation falls with $\sqrt n$: for the book, with reported counts in the thousands, the term is negligible, and for an account with ten reported claims it is not.

*Illustration.* With $F = 0.85$, $o_\text{book} = 0.45$, $f = 1.60$, $c = 0$, $r = 1$ (the generic 12-month targets of the methodology note), (3.3) gives $d = 0.588$. With open claims carrying 2.5 times the incurred of closed claims, $s_C = 0.439\,S$, $s_O = 1.097\,S$ and $\kappa = 0.588\,S - 0.6 \times 0.658\,S = 0.193\,S$. An account-year with its expected ten reported claims, none open, has expected ultimate $10\,s_C + rSM = 4.39\,S + 1.76\,S = 6.15\,S$; the book factor gives $1.6 \times 4.39\,S = 7.02\,S$, too high by $10\,\kappa\,o_\text{book} = 0.87\,S$, or 14%.

**Published theorem.** None beyond Theorem 1 and the mean and variance of the binomial distribution.

**Lean.** Identity (3.4) is `Ldf.book_factor_bias_per_claim`, proved from (3.1), (3.2), $p_O + p_C + p_U = 1$, $F \ne 0$ and $n \ne 0$, with the two conditional expectations of (3.5) as its inputs. "Zero on average" is `Ldf.book_factor_bias_total_at_expected_counts`. The binomial law of $O$ given $n$ is `Ldf.open_given_reported_binomial`; the mean and variance of the open share are `Ldf.binomial_share_mean` and `Ldf.binomial_share_variance`. **Paper proof only**: the two conditional expectations in (3.5), which are step 2 and consequence 2 of step 1; that a linear function's mean is its value at the mean; and the passage from the variance to the standard deviation of $\kappa(o_\text{book} - o)$.

## 5. Step 4: the two intuitions, and the open-ratio rule

**Corollary 4.1 (no open claims).** If $O = 0$ and $c = 0$, the development on known claims, $dSO + cSC$, is zero, $\hat U = I + rSM$, and the factor is

$$
\frac{\hat U}{I} = 1 + \frac{rSM}{I},
$$

one plus the expected cost of claims not yet reported over the reported incurred. It equals 1 only when nothing remains unreported ($M = 0$).

**Corollary 4.2 (more open claims).** Hold the reported incurred $I$, the reported count $n$ and $M$ fixed. With $k$ more claims open instead of closed,

$$
\hat U(O + k,\ C - k) - \hat U(O, C) = (d - c)\,S\,k .
$$

So at a given reported incurred the estimate rises with the open count exactly when $d > c$, which at $c = 0$ is $d > 0$. Under A3, $\hat U = \mathbb{E}[U \mid O, C, I]$ (Theorem 2′), so this is a statement about the expected ultimate itself: of two account-years with the same reported incurred and reported count, the one with $k$ more open claims has an expected ultimate higher by $(d-c)Sk$. Without A3 it is a statement about the estimator, which remains unbiased given the counts. (Holding $C$ fixed instead and adding $k$ open claims adds $dSk$, plus $rS$ times any increase in $M$ when $M$ depends on $n$ as in step 5.)

Both corollaries are read off the formula; they follow from Theorem 2.

**Theorem 4.3 (the open-ratio rule holds per dollar).** Take an age at which nothing remains unreported ($p_U = 0$, so $F = 1$ and $M = 0$) and $c = 0$. Let $I_\text{book}$ and $O_\text{book}$ be the book's expected reported incurred and expected open count at that age. Then

$$
(f - 1)\, I_\text{book} = d\,S\,O_\text{book}, \tag{4.1}
$$

and for an account-year with $I \ne 0$,

$$
\frac{\hat U}{I} - 1 \;=\; (f - 1)\,\frac{O / I}{O_\text{book} / I_\text{book}} : \tag{4.2}
$$

the account factor's excess over 1 is the book's excess times the ratio of open claims per dollar of reported incurred, account to book.

The per-claim version, $(f - 1)\,o/o_\text{book}$ with $o_\text{book} = O_\text{book}/n_\text{book}$, equals (4.2) for an account-year with an open claim, when $f \ne 1$, if and only if the account's reported incurred per reported claim equals the book's, $I/n = I_\text{book}/n_\text{book}$. (With no open claim, or $f = 1$, both versions give a factor of 1.)

**Proof.** With $p_U = 0$ and $c = 0$, (3.2) is $S = p_O s_O + p_C s_C + p_O\, dS$, and with (3.1) this is $(f-1)(p_O s_O + p_C s_C) = dS\,p_O$. Multiplying by the book's $\Lambda$ gives (4.1). Then $\hat U / I - 1 = dSO/I$ and $dS = (f-1)\,I_\text{book}/O_\text{book}$ give (4.2). For the per-claim version, $\frac{O/I}{O_\text{book}/I_\text{book}} = \frac{o}{o_\text{book}} \cdot \frac{I_\text{book}/n_\text{book}}{I/n}$, and the last ratio is 1 exactly when incurred per claim is equal. $\square$

(4.2) also holds with the book's observed column totals in place of expectations when $d$ is calibrated from the column's dollar balance, because (4.1) is then the calibration equation.

The per-claim rule fails in the cases it is meant for. By Theorem 1 the expected incurred per reported claim of an account with open share $o$ is $o\,s_O + (1-o)\,s_C$, which differs from the book's $o_\text{book}\,s_O + (1 - o_\text{book})\,s_C$ whenever $o \ne o_\text{book}$ and $s_O \ne s_C$.

**Counterexample (two claims).** Closed claims sit at 1. Open claims sit at 3 and develop to 4. Half the book's claims are open and nothing is unreported. Per pair of claims the book has incurred $1 + 3 = 4$ and ultimate $1 + 4 = 5$, so $f = 5/4$; it has one open claim per 4 of incurred and $o_\text{book} = 1/2$. An account whose $k$ claims are all open has incurred $3k$ and ultimate $4k$: its true factor is $4/3$.

- Per dollar: the account has one open claim per 3 of incurred, so (4.2) gives $1 + \tfrac14 \cdot \frac{1/3}{1/4} = \tfrac43$, the true factor.
- Per claim: $1 + \tfrac14 \cdot \frac{1}{1/2} = \tfrac32$.

The per-claim rule overstates because the account's incurred per claim, 3, exceeds the book's, 2.

**Published theorem.** None.

**Lean.** Corollary 4.1 is `Ldf.statusEstimate_no_open` and `Ldf.statusFactor_no_open`; Corollary 4.2 is `Ldf.statusEstimate_open_shift`. The balance (4.1) is `Ldf.book_balance_no_unreported`, and (4.2) from it is `Ldf.open_ratio_rule_per_dollar`. The equivalence for the per-claim version is `Ldf.perClaim_eq_perDollar_iff`. The counterexample is `Ldf.two_claim_counterexample`, in exact rational arithmetic for every $k \ne 0$, with `Ldf.two_claim_rules_differ` stating that the two rules give $4/3$ and $3/2$. **Paper proof only**: that $\hat U$ is the conditional expectation, which is step 2.

## 6. Step 5: unreported counts when the account's frequency is uncertain

Now assume A4 in place of a known $\Lambda$. The account has years $y$ at ages $j_y$, with prior expected ultimate counts $N^0_y$ (the book's frequency times the account's exposure), reported shares $F_y = F(j_y)$ and reported counts $n_y$. Write

$$
A = \sum_y N^0_y F_y, \qquad Z = \frac{A}{A + K}, \qquad g = \frac{K + \sum_y n_y}{K + A}.
$$

$A$ is the reported count the account would be expected to have at the book's frequency.

**Theorem 5.** Assume A0, A2 and A4, and $A > 0$.

(a) Given the account's reported data in all its years, $\Theta$ is gamma with shape $K + \sum_y n_y$ and rate $K + A$. Its mean is

$$
g = \frac{K + \sum_y n_y}{K + A} = Z\,\frac{\sum_y n_y}{A} + (1 - Z).
$$

The split of the reported counts into open and closed carries no information about $\Theta$.

(b) $\mathbb{E}[N^U_y \mid \text{reported data}] = g\,N^0_y\,(1 - F_y)$.

(c) $\mathbb{E}[U_y - I_y \mid \text{reported counts of all years}] = dS\,O_y + cS\,C_y + rS\,M_y$ with $M_y = g\,N^0_y\,(1 - F_y)$. Under A3 the same holds given the reported incurred as well.

(d) As $K \to \infty$: $Z \to 0$, $g \to 1$ and $M_y \to N^0_y(1 - F_y)$, the count from exposure alone, which does not depend on the reported counts. As $K \to 0$: $Z \to 1$, $g \to \sum_y n_y / A$ and $M_y \to N^0_y(1 - F_y)\sum_y n_y/A$; for a one-year account this is $n(1-F)/F$, the chain-ladder count development.

**Proof.** (a) Given $\Theta = \theta$, each year satisfies (M) with $\Lambda = \theta N^0_y$, so by Theorem 1 its open and closed counts are independent Poisson with means $\theta N^0_y p_O$ and $\theta N^0_y p_C$, and by consequence 4 their joint probability is $\pi(n_y; \theta N^0_y F_y)$ times a binomial probability that does not involve $\theta$. The years are independent given $\theta$. So the likelihood of the reported data is, as a function of $\theta$, proportional to

$$
\prod_y \pi(n_y;\ \theta N^0_y F_y) \;\propto\; \theta^{\sum_y n_y}\, e^{-\theta A}.
$$

The prior density is proportional to $\theta^{K-1} e^{-K\theta}$, so the posterior density is proportional to $\theta^{K + \sum n_y - 1} e^{-(K + A)\theta}$, a gamma density with shape $\alpha = K + \sum_y n_y$ and rate $\beta = K + A$. Its mean is the ratio of two gamma integrals,

$$
\frac{\int_0^\infty \theta \cdot \theta^{\alpha - 1} e^{-\beta\theta}\,d\theta}{\int_0^\infty \theta^{\alpha-1} e^{-\beta\theta}\,d\theta}
= \frac{\Gamma(\alpha + 1)\,\beta^{-(\alpha+1)}}{\Gamma(\alpha)\,\beta^{-\alpha}} = \frac{\alpha}{\beta},
$$

by $\int_0^\infty \theta^{\alpha-1}e^{-\beta\theta}d\theta = \Gamma(\alpha)\beta^{-\alpha}$ and $\Gamma(\alpha+1) = \alpha\Gamma(\alpha)$. Finally $Z\,\frac{\sum n_y}{A} + (1 - Z) = \frac{\sum n_y}{A + K} + \frac{K}{A + K}$.

(b) Given $\Theta = \theta$, $N^U_y$ is Poisson with mean $\theta N^0_y (1 - F_y)$ and independent of the reported data (Theorem 1, consequence 3, and independence of the years). By the tower property, $\mathbb{E}[N^U_y \mid \text{data}] = \mathbb{E}[\Theta \mid \text{data}]\,N^0_y(1 - F_y) = g\,N^0_y(1-F_y)$.

(c) Given $\Theta = \theta$, Theorem 2 applies to year $y$ with $\Lambda = \theta N^0_y$, and the other years are independent of year $y$: $\mathbb{E}[U_y - I_y \mid \Theta, \text{data}] = dSO_y + cSC_y + rS\,\Theta N^0_y(1 - F_y)$. Take the expectation given the data and use (a). Under A3 the same argument starts from Theorem 2′; the incurred values carry no information about $\Theta$ beyond the counts, because given the counts the claims' laws do not involve $\theta$ (Theorem 1, consequence 2).

(d) The limits of $g = (K + \sum n)/(K + A)$ are read off, and $M_y$ is $g$ times a constant. With one year, $A = N^0 F$ and $\frac{n}{N^0 F}\,N^0 (1-F) = n(1-F)/F$. $\square$

**Reading.** The book factor's unreported term in (3.4) vanishes when $n = \bar n$ and grows with $n$: applying $f$ to an account scales its unreported claims with its own reported count. That is the $K \to 0$ end of (d), applied one year at a time. It is right only if account frequencies are so dispersed that the account's own count deserves full weight. With frequency known, the other end, the unreported count does not move with the reported count at all (Theorem 2). $K$ is the reciprocal of the squared coefficient of variation of account frequency around the book's.

**Published theorem.** Gamma-Poisson conjugacy and the credibility form: Mayerson (1964, pp. 100-101) derives, for a gamma prior with parameters $(r, a)$ and $d$ claims in $n$ exposures, the posterior mean $(d + r)/(n + a) = Z\,d/n + (1 - Z)\,r/a$ with $Z = n/(n + a)$, by the same ratio of gamma integrals. Theorem 5(a) is that result with $r = a = K$ and $n$ replaced by $A$.

**Lean.** The posterior mean as a ratio of integrals, with the gamma prior density from Mathlib and the Poisson likelihood of each year's reported count, is `Ldf.gamma_poisson_posterior_mean`. Averaging the Poisson mean of the unreported count over that posterior, (b), is `Ldf.unreported_count_posterior_mean`. The credibility form is `Ldf.posteriorRelativity_credibility_form`. The limits are `Ldf.posteriorRelativity_tendsto_one`, `Ldf.posteriorRelativity_tendsto_own`, `Ldf.unreportedCount_tendsto_exposure` and `Ldf.unreportedCount_tendsto_own`, and the one-year case is `Ldf.own_count_single_year`. **Paper proof only**: Bayes' rule itself (that the posterior mean is that ratio of integrals), the tower-property steps in (b) and (c), and the independence statements, which come from step 1.

## 7. Step 6: the sign of the coefficient

**Theorem 6.** Assume A0 and (M). Then

$$
\kappa \;=\; f\,\Big[\, s_C\big(dF + r(1-F)\big) \;-\; s_O\big(cF + r(1-F)\big) \Big]. \tag{6.1}
$$

Let $\rho = s_O/s_C$, with $s_C > 0$ and $f > 0$. If $cF + r(1-F) > 0$,

$$
\kappa < 0 \iff \rho > \rho^*, \qquad \kappa > 0 \iff \rho < \rho^*, \qquad \rho^* = \frac{dF + r(1-F)}{cF + r(1-F)}. \tag{6.2}
$$

At the defaults $c = 0$, $r = 1$, with $F < 1$,

$$
\rho^* = 1 + \frac{dF}{1 - F}. \tag{6.3}
$$

If $cF + r(1-F) = 0$ (for example nothing unreported and $c = 0$), then $\kappa = f\,s_C\,dF$, which has the sign of $d$: there is no reversal.

**Proof.** Put $q = p_O d + p_C c + p_U r$. From (3.1) and (3.2), $S = f(p_O s_O + p_C s_C)$ and $S = (p_O s_O + p_C s_C) + qS$, so $(p_O s_O + p_C s_C)(f - 1 - fq) = 0$, and since $\mathbb{E}[I] > 0$,

$$
f - 1 = f q . \tag{6.4}
$$

Substitute $S = f(p_O s_O + p_C s_C)$ and (6.4) into $\kappa = (d - c)S - (f-1)(s_O - s_C)$:

$$
\kappa = f\,\Big[ s_O\big((d - c)p_O - q\big) + s_C\big((d-c)p_C + q\big)\Big].
$$

With $p_U = 1 - F$ and $p_O + p_C = F$: $(d-c)p_O - q = -cF - r(1-F)$ and $(d-c)p_C + q = dF + r(1-F)$. This is (6.1). Dividing the bracket by $s_C\,(cF + r(1-F)) > 0$ gives (6.2), and $c = 0$, $r = 1$ gives $\rho^* = (dF + 1 - F)/(1 - F)$, which is (6.3). $\square$

**The earlier formula, verified.** Earlier work in this project stated the turning point as

$$
\rho^* = \frac{(f - 1) + (d - c)\,fF\,(1 - o_\text{book})}{r f (1 - F) + c f F}
$$

and said it simplifies at $c = 0$, $r = 1$ to $1 + dF/(1-F)$. Both are correct. By (6.4) the numerator is $f\,[dF + r(1-F)]$ and the denominator is $f\,[cF + r(1-F)]$, so the expression equals (6.2) for every $c$ and $r$: the turning point depends on neither $f$ nor the book's open share. "In suitable units" means only that $d$, $c$ and $r$ are in units of $S$ and $\rho$ is a ratio. One caution on reading (6.2): it holds $d$ fixed, and $d$ is development per open claim relative to $S$, which itself depends on $s_O$ and $s_C$.

**Reading.** Rewrite $\kappa < 0$ as

$$
\frac{s_O}{s_C} \;>\; \frac{dS + rS\,\frac{1-F}{F}}{cS + rS\,\frac{1-F}{F}} .
$$

On the right is what an open claim needs relative to a closed one: its own development plus a per-reported-claim share of the unreported cost, $rS(1-F)/F$. On the left is what the book factor gives an open claim relative to a closed one, since it loads in proportion to incurred. The sign reverses when open claims carry more extra incurred than they have extra need. That takes open claims with large case incurred against small closed claims, for instance a book where many claims close without payment. At the generic 12-month values of step 3, $\rho^* = 1 + 0.588 \times 0.85/0.15 = 4.33$.

**Published theorem.** None.

**Lean.** (6.1) is `Ldf.biasCoefficient_closed_form`; (6.2) is `Ldf.biasCoefficient_neg_iff` and `Ldf.biasCoefficient_pos_iff`; (6.3) is `Ldf.biasCoefficient_neg_iff_default`; the equality of the earlier formula with (6.2) is `Ldf.turning_point_forms`; (6.4) is `Ldf.book_excess_share`. Nothing in this step is paper only, given (3.1) and (3.2) as hypotheses.

## 8. The chain in one paragraph

Under Poisson arrivals and identically distributed claim paths, an account-year's open, closed and unreported claims are three independent Poisson samples from the book's three class laws (step 1). So given its open and closed counts, its expected remaining development is $dS$ per open claim, $cS$ per closed claim and $rS$ per expected unreported claim, and this stays true given its reported incurred exactly when development within a class does not depend on the claim's current incurred (step 2). The book factor instead loads $(f-1)$ per dollar of incurred; the difference per reported claim is $\kappa(o_\text{book} - o)$ plus an unreported term, zero on average and of order $1/\sqrt n$ for one account (step 3). The two starting intuitions are the cases $O = 0$ and $\partial/\partial O$ of the formula, and the open-ratio rule is the formula per dollar of incurred, not per claim (step 4). When the account's frequency is uncertain, the expected unreported count is a credibility blend between the exposure count and the account's own reported count (step 5). The coefficient $\kappa$ changes sign when open claims carry more than $\rho^*$ times the incurred of closed claims (step 6).

## 9. The Lean check

### Building it

The Lean project is in [`lean/`](../../lean) at the repository root: a Lake project with Mathlib as its only dependency.

```bash
cd lean
lake exe cache get        # downloads prebuilt Mathlib; without it Lake compiles Mathlib from source
lake build                # checks every theorem
lake env lean Axioms.lean # prints the axioms each main theorem depends on
```

Versions: Lean 4.36.0 (`leanprover/lean4:v4.36.0`, commit `611c117bfaf7`), Lake 5.0.0, Mathlib `v4.36.0` (revision `fc4f59e577fe`), pinned in `lean/lean-toolchain` and `lean/lake-manifest.json`.

Result of `lake build` from an empty build directory: `Build completed successfully (18262 jobs).`, with no errors and no warnings. The job count includes Mathlib's modules, which are taken from the downloaded cache; the project's own six modules are compiled. The sources contain no `sorry`, no `admit`, no `axiom` declaration and no `native_decide`.

### Definitions the statements use

A Lean theorem says what its definitions make it say. These are all the definitions the theorems below are stated with; each is one line in the source.

| Lean definition | Meaning | File |
|---|---|---|
| `poissonMass r n` | $\pi(n; r) = e^{-r} r^n / n!$; `Ldf.poissonMass_eq_poissonMeasure` shows it is the mass of Mathlib's Poisson measure at $n$ | `Thinning.lean` |
| `splitJoint lam pO pC pU a b m` | the left side of (1.2): $\pi(a+b+m; \Lambda)$ times $\frac{(a+b+m)!}{a!\,b!\,m!}\,p_O^a p_C^b p_U^m$ | `Thinning.lean` |
| `condIncurred sO sC O C` | $O s_O + C s_C$ | `BookFactorBias.lean` |
| `condUltimate S sO sC d c r M O C` | $O s_O + C s_C + dSO + cSC + rSM$ | `BookFactorBias.lean` |
| `biasCoefficient S sO sC d c f` | $\kappa = (d - c)S - (f-1)(s_O - s_C)$ | `BookFactorBias.lean` |
| `statusEstimate I S d c r O C M` | $\hat U = I + dSO + cSC + rSM$ | `OpenRatio.lean` |
| `perDollarFactor f O I OB IB` | $1 + (f-1)\,\frac{O/I}{O_\text{book}/I_\text{book}}$ | `OpenRatio.lean` |
| `perClaimFactor f O n OB nB` | $1 + (f-1)\,\frac{O/n}{O_\text{book}/n_\text{book}}$ | `OpenRatio.lean` |
| `posteriorRelativity K A n` | $(K + n)/(K + A)$ | `Credibility.lean` |
| `unreportedCount K A n N0 F` | $\frac{K+n}{K+A}\,N^0\,(1 - F)$ | `Credibility.lean` |
| `reportedLikelihood s a n θ` | $\prod_{y \in s} \pi(n_y; \theta a_y)$ | `Credibility.lean` |

The gamma prior density is Mathlib's `ProbabilityTheory.gammaPDFReal K K θ`, which is $\frac{K^K}{\Gamma(K)}\theta^{K-1}e^{-K\theta}$ for $\theta \ge 0$.

### What each theorem says, and what it leaves out

"Distance" is what separates the Lean statement from the full mathematical claim of the step.

| Step | Lean theorem | What it says in plain words | Distance to the full claim |
|---|---|---|---|
| 1 | `Ldf.poisson_thinning_three` | For real $\Lambda$ and $p_O + p_C + p_U = 1$: the Poisson probability of $a + b + m$ at mean $\Lambda$, times the multinomial probability of the split $(a, b, m)$, equals the product of the Poisson probabilities of $a$, $b$, $m$ at means $\Lambda p_O$, $\Lambda p_C$, $\Lambda p_U$. This is (1.2). | A real-number identity. It does not say that the left side is the probability of the counts under (M) (the counting of labellings), nor that a product-form joint probability means independence; both are in the paper proof. |
| 1 | `Ldf.poisson_thinning_three_measure` | The same with each Poisson probability written as the mass Mathlib's Poisson measure `Po(r)` puts on a count, for nonnegative parameters. | As above. It ties (1.2) to Mathlib's definition of the Poisson distribution, not to a claims process. |
| 1 | `Ldf.poisson_thinning` | The same for any finite set of classes, with Mathlib's multinomial coefficient. | As above. `Ldf.multinomial_three` shows the explicit coefficient $(a+b+m)!/(a!\,b!\,m!)$ is Mathlib's. |
| 1, 3c | `Ldf.open_given_reported_binomial` | For $p_O + p_C \ne 0$: the product of the Poisson probabilities of $a$ open and $b$ closed is the Poisson probability of $a + b$ reported, mean $\Lambda F$, times the binomial probability of $a$ in $a + b$ trials at $p_O/F$. | The conditional law of $O$ given $n$ is this quotient by definition of conditional probability; that step is on paper. |
| 1 | none | The conditional law of the claims given the counts (consequences 2 and 3), and (M) from A1 and A2. | Paper proof only. Needs probability measures on a space of claim paths; (M) from A1 and A2 is the cited Proposition 3.8 of Last and Penrose. |
| 2 | `Ldf.unreported_conditional_mean` | Under the joint law (1.2), with $\Lambda p_O \ne 0$ and $\Lambda p_C \ne 0$: the sum over $m$ of $m$ times the joint probability of $(a, b, m)$, divided by the sum over $m$ of the joint probability, is $\Lambda p_U$, for every $a$ and $b$. | This is $\mathbb{E}[N^U \mid O = a, C = b] = \Lambda(1-F)$, the count part of Theorem 2 only. The dollar formula $dSO + cSC + rSM$ is paper only. |
| 2 | `Ldf.splitJoint_hasSum_reported`, `Ldf.splitJoint_hasSum_unreported_moment`, `Ldf.unreported_unconditional_mean` | The two infinite sums above converge, to the probability of $(a, b)$ and to that probability times $\Lambda p_U$; and the mean of a Poisson count with mean $\Lambda p_U$ is $\Lambda p_U$. | Support for the line above: they show the quotient is a quotient of genuine sums and that the conditional mean equals the unconditional one. |
| 2 | none | Theorem 2 in dollars and Theorem 2′ (A3 necessary and sufficient). | Paper proof only, for the reason in step 1. |
| 3a | `Ldf.book_factor_bias_total_at_expected_counts` | Given (3.1) and (3.2): the right side of (3.5), evaluated at the expected counts $\Lambda p_O$, $\Lambda p_C$, is zero. | That the mean of (3.5) over account-years is its value at the expected counts (linearity of expectation) is on paper. |
| 3b | `Ldf.book_factor_bias_per_claim` | Given $p_O + p_C + p_U = 1$, (3.2), (3.1) in the form $f\,(p_O s_O + p_C s_C) = S$, $F \ne 0$ and $O + C \ne 0$: $f$ times $(O s_O + C s_C)$ minus $(O s_O + C s_C + dSO + cSC + rS\Lambda p_U)$, divided by $O + C$, equals $\kappa\,(p_O/F - O/(O+C)) + rS\,\frac{1-F}{F}\,(1 - \Lambda F/(O + C))$. This is (3.4). | The two bracketed expressions are $\mathbb{E}[I \mid O, C]$ and $\mathbb{E}[U \mid O, C]$ by steps 1 and 2; Lean takes them as the definitions `condIncurred` and `condUltimate` and checks the algebra from there. $O$ and $C$ are real numbers in Lean, which is more general than counts. |
| 3c | `Ldf.binomial_share_mean`, `Ldf.binomial_share_variance` | For $n \ne 0$ and any real $p$: summing over $k = 0..n$ the binomial weight times $k/n$ gives $p$, and times $(k/n - p)^2$ gives $p(1-p)/n$. | The mean and variance of the open share given $n$, once the binomial law is granted. The standard deviation of $\kappa(o_\text{book} - o)$ is $\lvert\kappa\rvert$ times the square root, not stated in Lean. |
| 4 | `Ldf.statusEstimate_no_open`, `Ldf.statusFactor_no_open` | With $O = 0$ and $c = 0$ the estimate is $I + rSM$, and for $I \ne 0$ the factor is $1 + rSM/I$. | None for the formula. That the formula is the conditional expectation is step 2. |
| 4 | `Ldf.statusEstimate_open_shift` | The estimate at $(O + k, C - k)$ minus the estimate at $(O, C)$, same $I$ and $M$, is $(d - c)Sk$. | None for the formula; "rises exactly when $d > c$" is the sign of this expression for $S, k > 0$. |
| 4 | `Ldf.book_balance_no_unreported` | Given (3.1) and (3.2) with $c = 0$ and $p_U = 0$: $f$ times expected incurred equals expected incurred plus $dS$ times the expected open count. This is (4.1). | None, given (3.1) and (3.2). |
| 4 | `Ldf.open_ratio_rule_per_dollar` | Given (4.1), $I \ne 0$ and $O_\text{book} \ne 0$: the estimate with $c = 0$, $M = 0$, divided by $I$, equals $1 + (f-1)\,\frac{O/I}{O_\text{book}/I_\text{book}}$. This is (4.2). | None, given (4.1). |
| 4 | `Ldf.perClaim_eq_perDollar_iff` | For $f \ne 1$ and $O, n, I, O_\text{book}, n_\text{book}$ nonzero: the per-claim factor equals the per-dollar factor if and only if $I/n = I_\text{book}/n_\text{book}$. | None. |
| 4 | `Ldf.two_claim_counterexample`, `Ldf.two_claim_rules_differ` | With closed claims at 1 and open claims at 3 developing to 4, the book factor is $5/4$; for every $k \ne 0$ an account of $k$ open claims has ultimate over incurred $4/3$, per-dollar factor $4/3$ and per-claim factor $3/2$; and the two rules differ. Rational arithmetic. | None. |
| 5 | `Ldf.gamma_poisson_posterior_mean` | For $K > 0$ and positive expected reported counts $a_y$ over a finite set of years: the integral over $\theta > 0$ of $\theta$ times (gamma density with shape and rate $K$) times (product over years of the Poisson probability of $n_y$ at mean $\theta a_y$), divided by the same integral without the leading $\theta$, equals $(K + \sum n_y)/(K + \sum a_y)$. | That the posterior mean is this quotient is Bayes' rule, on paper. The likelihood uses each year's reported count; that the open and closed split adds a factor free of $\theta$ is `Ldf.open_given_reported_binomial` plus one line on paper. |
| 5 | `Ldf.unreported_count_posterior_mean` | Under the same hypotheses: replacing the leading $\theta$ by the mean of a Poisson count with mean $\theta N^0 (1-F)$ gives $\frac{K + \sum n_y}{K + \sum a_y}\,N^0\,(1 - F)$. | States (b) with the tower property built into its form: it averages the conditional mean of $N^U$ given $\theta$ over the posterior. That this average is $\mathbb{E}[N^U \mid \text{data}]$ is on paper. |
| 5 | `Ldf.posteriorRelativity_credibility_form` | For $A \ne 0$ and $A + K \ne 0$: $(K + n)/(K + A) = \frac{A}{A+K}\cdot\frac{n}{A} + \big(1 - \frac{A}{A+K}\big)$. | None. |
| 5 | `Ldf.posteriorRelativity_tendsto_one`, `Ldf.unreportedCount_tendsto_exposure` | As $K \to \infty$, $(K+n)/(K+A) \to 1$ and $M \to N^0(1-F)$. | None. |
| 5 | `Ldf.posteriorRelativity_tendsto_own`, `Ldf.unreportedCount_tendsto_own`, `Ldf.own_count_single_year` | For $A \ne 0$, as $K \to 0$ from above, $(K + n)/(K+A) \to n/A$ and $M \to (n/A)N^0(1-F)$; with $A = N^0 F$ this is $n(1-F)/F$. | None. |
| 5 | none | Theorem 5(c): the dollar formula with $M_y = g N^0_y(1-F_y)$. | Paper proof only: Theorem 2 given $\Theta$ and the tower property. |
| 6 | `Ldf.biasCoefficient_closed_form` | Given $p_O + p_C + p_U = 1$, (3.2), (3.1) and $p_O s_O + p_C s_C \ne 0$: $\kappa = f\,[s_C(dF + r(1-F)) - s_O(cF + r(1-F))]$. This is (6.1). | None, given (3.1) and (3.2). |
| 6 | `Ldf.biasCoefficient_neg_iff`, `Ldf.biasCoefficient_pos_iff` | With also $f > 0$, $s_C > 0$ and $cF + r(1-F) > 0$: $\kappa < 0$ if and only if $\rho^* < s_O/s_C$, and $\kappa > 0$ if and only if $s_O/s_C < \rho^*$. This is (6.2). | None. |
| 6 | `Ldf.biasCoefficient_neg_iff_default` | At $c = 0$, $r = 1$, $F < 1$: $\kappa < 0$ if and only if $1 + dF/(1-F) < s_O/s_C$. This is (6.3). | None. |
| 6 | `Ldf.turning_point_forms` | For $f \ne 0$, $F \ne 0$: the earlier formula for $\rho^*$, written with $f$ and $o_\text{book}$, equals $(dF + r(1-F))/(cF + r(1-F))$. | None. |

### Hypotheses, and whether the mathematics needs them

No statement was weakened to make it compile. These are the hypotheses the Lean theorems carry beyond the defining identities (3.1), (3.2) and $p_O + p_C + p_U = 1$.

| Theorem | Hypothesis | Needed by |
|---|---|---|
| `poisson_thinning`, `poisson_thinning_three` | none: true for all real $\Lambda$ and $p$ summing to 1 | Nothing added. Probabilities being nonnegative is not needed for the identity. |
| `poisson_thinning_three_measure` | parameters nonnegative | The formalization: Mathlib defines the Poisson measure for nonnegative rates. |
| `unreported_conditional_mean` | $\Lambda p_O \ne 0$, $\Lambda p_C \ne 0$ | The mathematics, almost: conditioning on $(a, b)$ needs that event to have positive probability. The hypothesis is slightly stronger than necessary, since with $p_O = 0$ the event $O = 0$ could still be conditioned on. |
| `open_given_reported_binomial` | $p_O + p_C \ne 0$ | The mathematics: $o_\text{book} = p_O/F$. |
| `binomial_share_mean`, `binomial_share_variance` | $n \ne 0$ | The mathematics: the share is $k/n$. |
| `book_factor_bias_per_claim` | $F \ne 0$, $O + C \ne 0$ | The mathematics: the statement divides by both. $\mathbb{E}[I] \ne 0$ is not needed because (3.1) is taken in the form $f\,(p_O s_O + p_C s_C) = S$. |
| `statusFactor_no_open`, `open_ratio_rule_per_dollar` | $I \ne 0$ in both; $O_\text{book} \ne 0$ in the second | The mathematics. |
| `perClaim_eq_perDollar_iff` | $f \ne 1$, $O \ne 0$ and nonzero denominators | The mathematics: with $f = 1$ or $O = 0$ both rules give 1 whatever the incurred per claim. |
| `posteriorRelativity_credibility_form`, `posteriorRelativity_tendsto_own` | $A \ne 0$ in both; $A + K \ne 0$ in the first | The mathematics: $n/A$ and $Z$. |
| `gamma_poisson_posterior_mean`, `unreported_count_posterior_mean` | $K > 0$; every year's $a_y > 0$ | $K > 0$: the mathematics. $a_y > 0$: the formalization; a year with no expected reported claims could be dropped. |
| `biasCoefficient_closed_form` | $p_O s_O + p_C s_C \ne 0$ | The mathematics: $f$ is defined only when expected incurred is not zero (A0). |
| `biasCoefficient_neg_iff`, `biasCoefficient_pos_iff`, `biasCoefficient_neg_iff_default` | $f > 0$, $s_C > 0$, $cF + r(1-F) > 0$ (or $F < 1$) | The mathematics: the sign argument divides by these. In the model $f > 0$ follows from $S > 0$ and A0; Lean takes it as given. |
| `turning_point_forms` | $f \ne 0$, $F \ne 0$ | The mathematics. See the note on division below for the two denominators it does not assume nonzero. |

**Division by zero in Lean.** In Lean and Mathlib $x/0 = 0$ by convention, so a formula with a division is meaningful only where its denominator is known to be nonzero. Every denominator in the theorems above is covered by a hypothesis or by the proof, with two exceptions that are harmless but worth knowing. `open_ratio_rule_per_dollar` does not assume $I_\text{book} \ne 0$: if $I_\text{book} = 0$ then (4.1) forces $dS = 0$ and both sides are 1. `turning_point_forms` does not assume its two long denominators are nonzero: they are $f$ times one another, so they vanish together and both sides are then 0. In both cases the mathematical statement needs the denominator to be nonzero, and the Lean theorem is true on a slightly larger set for a reason that carries no content.

**Infinite sums in Lean.** `∑'` returns 0 for a series that does not converge. `unreported_conditional_mean` is stated with `∑'`, and the convergence of its two series is proved separately (`splitJoint_hasSum_unreported_moment`, `splitJoint_hasSum_reported`), so the quotient is a quotient of genuine sums.

### Axioms

Output of `lake env lean Axioms.lean`. `propext`, `Classical.choice` and `Quot.sound` are the three standard axioms of Lean's logic that Mathlib uses throughout; no theorem depends on `sorryAx` or on any other axiom.

```text
'Ldf.poisson_thinning' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.poisson_thinning_three' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.poisson_thinning_three_measure' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.multinomial_three' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.poissonMass_eq_poissonMeasure' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.splitJoint_hasSum_reported' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.splitJoint_hasSum_unreported_moment' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.unreported_conditional_mean' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.unreported_unconditional_mean' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.open_given_reported_binomial' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.binomial_share_mean' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.binomial_share_variance' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.book_factor_bias_per_claim' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.book_factor_bias_total_at_expected_counts' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.book_balance_no_unreported' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.statusEstimate_no_open' depends on axioms: [propext, Quot.sound]
'Ldf.statusFactor_no_open' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.statusEstimate_open_shift' depends on axioms: [propext, Quot.sound]
'Ldf.open_ratio_rule_per_dollar' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.perClaim_eq_perDollar_iff' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.two_claim_counterexample' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.two_claim_rules_differ' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.posteriorRelativity_credibility_form' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.posteriorRelativity_tendsto_one' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.posteriorRelativity_tendsto_own' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.unreportedCount_tendsto_exposure' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.unreportedCount_tendsto_own' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.own_count_single_year' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.gamma_poisson_posterior_mean' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.unreported_count_posterior_mean' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.biasCoefficient_closed_form' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.biasCoefficient_neg_iff' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.biasCoefficient_pos_iff' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.biasCoefficient_neg_iff_default' depends on axioms: [propext, Classical.choice, Quot.sound]
'Ldf.turning_point_forms' depends on axioms: [propext, Classical.choice, Quot.sound]
```

### What is not machine-checked

- **Step 1**: that A1 and A2 give (M); that under (M) the joint law of counts and claims is (1.1); independence of the counts; the conditional law of the claims within a class.
- **Step 2**: Theorem 2 in dollars; Theorem 2′.
- **Step 3**: that the two expressions in (3.5) are the conditional expectations; linearity of expectation for "zero on average".
- **Step 5**: Bayes' rule; the tower property in (b) and (c).
- **Throughout**: nothing about estimating the book quantities from triangles.

The marking theorem for Poisson point processes in measure-theoretic generality was not formalized. Mathlib at this version defines the Poisson distribution on the natural numbers but has no Poisson point processes.

## 10. Sources

Each was opened and the cited passage read for this document.

- Last, G. and Penrose, M. (2017). *Lectures on the Poisson Process*. Authors' version of 21 August 2017, to be published by Cambridge University Press. <https://stoch.math.kit.edu/img/Last/lastpenrose2017.pdf>. Definition 3.4 (mixed binomial process), pp. 20-21; Proposition 3.5 and its proof, p. 21; Proposition 3.8, p. 23; Theorem 5.2 (restriction theorem), p. 39; Definition 5.3 (marking with a kernel), p. 40; Theorem 5.6 (marking theorem), p. 42; Theorem 5.8, p. 43.
- Norberg, R. (1993). "Prediction of Outstanding Liabilities in Non-Life Insurance." *ASTIN Bulletin* 23(1), 95-115. <https://www.casact.org/library/astin/vol23no1/95.pdf>. Theorem 1, p. 101; Theorem 2, p. 104; section 5C, p. 106.
- Mayerson, A. L. (1964). "A Bayesian View of Credibility." *PCAS* 51, 85-104. <https://www.casact.org/sites/default/files/database/proceed_proceed64_64085.pdf>. Gamma-Poisson posterior mean and its credibility form, pp. 100-101.
- Brosius, E. (1993). "Loss Development Using Credibility." CAS study note, March 1993. <https://casact.org/sites/default/files/database/studynotes_brosius6.pdf>. Poisson-binomial example and general case, pp. 7-8.
- Mathlib, the Lean mathematical library, release `v4.36.0`. <https://github.com/leanprover-community/mathlib4>. Used here: the Poisson measure (`Mathlib/Probability/Distributions/Poisson/Basic.lean`), the gamma density (`Mathlib/Probability/Distributions/Gamma.lean`), the gamma integral `Real.integral_rpow_mul_exp_neg_mul_Ioi` and `Real.Gamma_add_one` (`Mathlib/Analysis/SpecialFunctions/Gamma/Basic.lean`), and `Nat.multinomial`.
