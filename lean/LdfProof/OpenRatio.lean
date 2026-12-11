module

public import Mathlib

@[expose] public section

namespace Ldf

/-- The account-level estimate: reported incurred, plus `d * S` per open claim, `c * S` per
closed claim and `r * S` per expected unreported claim. -/
def statusEstimate {K : Type*} [Field K] (I S d c r O C M : K) : K :=
  I + d * S * O + c * S * C + r * S * M

/-- The open-ratio rule per dollar: the book's excess times the ratio of open claims per
dollar of reported incurred, account (`O / I`) to book (`OB / IB`). -/
def perDollarFactor {K : Type*} [Field K] (f O I OB IB : K) : K :=
  1 + (f - 1) * ((O / I) / (OB / IB))

/-- The open-ratio rule per claim: the book's excess times the ratio of open shares,
account (`O / n`) to book (`OB / nB`). -/
def perClaimFactor {K : Type*} [Field K] (f O n OB nB : K) : K :=
  1 + (f - 1) * ((O / n) / (OB / nB))

section

variable {K : Type*} [Field K]

/-- **No open claims (step 4).** With no open claims and no closed-claim development, the
estimate is the reported incurred plus the unreported cost. -/
theorem statusEstimate_no_open (I S d r C M : K) :
    statusEstimate I S d 0 r 0 C M = I + r * S * M := by
  simp [statusEstimate]

/-- With no open claims and `c = 0` the factor is one plus unreported cost over reported
incurred. -/
theorem statusFactor_no_open {I : K} (hI : I ≠ 0) (S d r C M : K) :
    statusEstimate I S d 0 r 0 C M / I = 1 + r * S * M / I := by
  rw [statusEstimate_no_open]
  field_simp

/-- **More open claims (step 4).** At a given reported incurred, reported count and
unreported count, `k` more claims open instead of closed raise the estimate by
`(d - c) * S * k`. -/
theorem statusEstimate_open_shift (I S d c r O C M k : K) :
    statusEstimate I S d c r (O + k) (C - k) M - statusEstimate I S d c r O C M =
      (d - c) * S * k := by
  simp only [statusEstimate]
  ring

/-- **Open-ratio rule per dollar (step 4).** At an age with nothing unreported (`M = 0`)
and `c = 0`, if the book's factor balances the book's open development,
`f * IB = IB + d * S * OB`, then the account factor is the per-dollar rule. -/
theorem open_ratio_rule_per_dollar {f d S r O C I OB IB : K}
    (hbook : f * IB = IB + d * S * OB)
    (hI : I ≠ 0) (hOB : OB ≠ 0) :
    statusEstimate I S d 0 r O C 0 / I = perDollarFactor f O I OB IB := by
  have hdS : d * S = (f - 1) * IB / OB := by
    field_simp
    linear_combination -hbook
  simp only [statusEstimate, perDollarFactor, zero_mul, mul_zero, add_zero]
  rw [hdS]
  field_simp

/-- The per-claim rule equals the per-dollar rule exactly when the account's reported
incurred per claim equals the book's, for an account with an open claim and a book factor
other than 1. -/
theorem perClaim_eq_perDollar_iff {f O n I OB nB IB : K}
    (hf : f ≠ 1) (hO : O ≠ 0) (hn : n ≠ 0) (hI : I ≠ 0)
    (hOB : OB ≠ 0) (hnB : nB ≠ 0) :
    perClaimFactor f O n OB nB = perDollarFactor f O I OB IB ↔ I / n = IB / nB := by
  have hf' : f - 1 ≠ 0 := sub_ne_zero.mpr hf
  unfold perClaimFactor perDollarFactor
  rw [add_right_inj, mul_right_inj' hf', div_eq_div_iff hn hnB]
  constructor
  · intro h
    field_simp at h
    linear_combination h
  · intro h
    field_simp
    linear_combination h

end

/-- **Two-claim counterexample (step 4).** Closed claims sit at 1; open claims sit at 3 and
develop to 4; half the book's claims are open. The book factor is 5/4. An account of `k`
open claims has true factor 4/3; the per-dollar rule returns 4/3 and the per-claim rule
3/2. -/
theorem two_claim_counterexample :
    let closedIncurred : ℚ := 1
    let openIncurred : ℚ := 3
    let openUltimate : ℚ := 4
    let f : ℚ := (closedIncurred + openUltimate) / (closedIncurred + openIncurred)
    f = 5 / 4 ∧
      ∀ k : ℚ, k ≠ 0 →
        k * openUltimate / (k * openIncurred) = 4 / 3 ∧
        perDollarFactor f k (k * openIncurred) 1 (closedIncurred + openIncurred) = 4 / 3 ∧
        perClaimFactor f k k 1 2 = 3 / 2 := by
  refine ⟨by norm_num, fun k hk => ⟨?_, ?_, ?_⟩⟩
  · field_simp
  · simp only [perDollarFactor]
    field_simp
    norm_num
  · simp only [perClaimFactor]
    field_simp
    norm_num

/-- The two rules disagree on that account: 4/3 is not 3/2. -/
theorem two_claim_rules_differ :
    perDollarFactor (5 / 4 : ℚ) 1 3 1 4 = 4 / 3 ∧ perClaimFactor (5 / 4 : ℚ) 1 1 1 2 = 3 / 2 ∧
      perDollarFactor (5 / 4 : ℚ) 1 3 1 4 ≠ perClaimFactor (5 / 4 : ℚ) 1 1 1 2 := by
  norm_num [perDollarFactor, perClaimFactor]

end Ldf
