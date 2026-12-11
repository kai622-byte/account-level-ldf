module

public import Mathlib

@[expose] public section

namespace Ldf

/-- Expected reported incurred of an account-year given `O` open and `C` closed claims:
`sO` per open claim and `sC` per closed claim. -/
def condIncurred (sO sC O C : ℝ) : ℝ :=
  O * sO + C * sC

/-- Expected ultimate of an account-year given `O` open and `C` closed claims (step 2):
reported incurred, plus `d * S` per open claim, `c * S` per closed claim and `r * S` per
expected unreported claim, of which there are `M`. -/
def condUltimate (S sO sC d c r M O C : ℝ) : ℝ :=
  condIncurred sO sC O C + d * S * O + c * S * C + r * S * M

/-- The coefficient of the open-share term in the book factor's bias,
`(d - c) * S - (f - 1) * (sO - sC)`. -/
def biasCoefficient (S sO sC d c f : ℝ) : ℝ :=
  (d - c) * S - (f - 1) * (sO - sC)

section

variable {pO pC pU S sO sC d c r f : ℝ}

/-- The book's excess `f - 1` on expected reported incurred equals the expected remaining
development, per ultimate claim. -/
theorem book_excess_balance
    (hS : S = pO * (sO + d * S) + pC * (sC + c * S) + pU * (r * S))
    (hf : f * (pO * sO + pC * sC) = S) :
    (f - 1) * (pO * sO + pC * sC) = (pO * d + pC * c + pU * r) * S := by
  linear_combination hf + hS

/-- At an age with nothing unreported and no closed-claim development, the book factor
balances the book's open development: expected ultimate `f * E[I]` is expected incurred
plus `d * S` per expected open claim (the hypothesis of the open-ratio rule, step 4). -/
theorem book_balance_no_unreported {lam : ℝ}
    (hS : S = pO * (sO + d * S) + pC * (sC + 0 * S) + 0 * (r * S))
    (hf : f * (pO * sO + pC * sC) = S) :
    f * (lam * (pO * sO + pC * sC)) = lam * (pO * sO + pC * sC) + d * S * (lam * pO) := by
  linear_combination lam * hf + lam * hS

/-- **Bias of the book factor per reported claim (step 3b).** `hS` is the law of total
expectation for the ultimate severity over the three statuses and `hf` defines the book
factor as expected ultimate over expected reported incurred. Then for an account-year with
`O` open and `C` closed claims, `O + C ≠ 0`, and expected ultimate count `lam`, the
expected error of the book factor per reported claim is the open-share term plus the
unreported term. -/
theorem book_factor_bias_per_claim {lam O C : ℝ}
    (hsum : pO + pC + pU = 1)
    (hS : S = pO * (sO + d * S) + pC * (sC + c * S) + pU * (r * S))
    (hf : f * (pO * sO + pC * sC) = S)
    (hF : pO + pC ≠ 0) (hn : O + C ≠ 0) :
    (f * condIncurred sO sC O C - condUltimate S sO sC d c r (lam * pU) O C) / (O + C) =
      biasCoefficient S sO sC d c f * (pO / (pO + pC) - O / (O + C)) +
        r * S * ((1 - (pO + pC)) / (pO + pC)) * (1 - lam * (pO + pC) / (O + C)) := by
  have hU : pU = 1 - (pO + pC) := by linarith
  have key := book_excess_balance hS hf
  subst hU
  unfold condUltimate condIncurred biasCoefficient
  field_simp
  linear_combination (O + C) * key

/-- **Zero on average (step 3a).** The expected error of the book factor given the counts
is affine in the open and closed counts, so its mean over account-years is its value at
the expected counts `lam * pO` and `lam * pC`, and that value is zero. -/
theorem book_factor_bias_total_at_expected_counts {lam : ℝ}
    (hS : S = pO * (sO + d * S) + pC * (sC + c * S) + pU * (r * S))
    (hf : f * (pO * sO + pC * sC) = S) :
    f * condIncurred sO sC (lam * pO) (lam * pC) -
        condUltimate S sO sC d c r (lam * pU) (lam * pO) (lam * pC) = 0 := by
  have key := book_excess_balance hS hf
  unfold condUltimate condIncurred
  linear_combination lam * key

/-- The book factor's excess is the expected remaining development as a share of the
expected ultimate: `f - 1 = f * (pO * d + pC * c + pU * r)`. Needs positive expected
reported incurred so that `f` is defined. -/
theorem book_excess_share
    (hS : S = pO * (sO + d * S) + pC * (sC + c * S) + pU * (r * S))
    (hf : f * (pO * sO + pC * sC) = S)
    (hE : pO * sO + pC * sC ≠ 0) :
    f - 1 = f * (pO * d + pC * c + pU * r) := by
  apply mul_left_cancel₀ hE
  linear_combination (1 - (pO * d + pC * c + pU * r)) * hf + hS

/-- **Closed form of the bias coefficient (step 6).** With `F = pO + pC`,
`(d - c) * S - (f - 1) * (sO - sC) = f * (sC * (d * F + r * (1 - F)) - sO * (c * F + r * (1 - F)))`. -/
theorem biasCoefficient_closed_form
    (hsum : pO + pC + pU = 1)
    (hS : S = pO * (sO + d * S) + pC * (sC + c * S) + pU * (r * S))
    (hf : f * (pO * sO + pC * sC) = S)
    (hE : pO * sO + pC * sC ≠ 0) :
    biasCoefficient S sO sC d c f =
      f * (sC * (d * (pO + pC) + r * (1 - (pO + pC))) -
        sO * (c * (pO + pC) + r * (1 - (pO + pC)))) := by
  have hq := book_excess_share hS hf hE
  have hU : pU = 1 - (pO + pC) := by linarith
  unfold biasCoefficient
  rw [hq, ← hf, hU]
  ring

/-- **Sign reversal (step 6).** With `f > 0`, `sC > 0` and a positive load
`c * F + r * (1 - F)`, the coefficient is negative exactly when open claims carry more than
`(d * F + r * (1 - F)) / (c * F + r * (1 - F))` times the incurred of closed claims. -/
theorem biasCoefficient_neg_iff
    (hsum : pO + pC + pU = 1)
    (hS : S = pO * (sO + d * S) + pC * (sC + c * S) + pU * (r * S))
    (hf : f * (pO * sO + pC * sC) = S)
    (hE : pO * sO + pC * sC ≠ 0)
    (hfpos : 0 < f) (hsC : 0 < sC)
    (hden : 0 < c * (pO + pC) + r * (1 - (pO + pC))) :
    biasCoefficient S sO sC d c f < 0 ↔
      (d * (pO + pC) + r * (1 - (pO + pC))) / (c * (pO + pC) + r * (1 - (pO + pC))) <
        sO / sC := by
  rw [biasCoefficient_closed_form hsum hS hf hE, div_lt_div_iff₀ hden hsC]
  constructor
  · intro h
    by_contra hcon
    exact absurd h (not_lt.mpr (mul_nonneg hfpos.le (by linarith)))
  · intro h
    apply mul_neg_of_pos_of_neg hfpos
    linarith

/-- The same turning point decides when the coefficient is positive. -/
theorem biasCoefficient_pos_iff
    (hsum : pO + pC + pU = 1)
    (hS : S = pO * (sO + d * S) + pC * (sC + c * S) + pU * (r * S))
    (hf : f * (pO * sO + pC * sC) = S)
    (hE : pO * sO + pC * sC ≠ 0)
    (hfpos : 0 < f) (hsC : 0 < sC)
    (hden : 0 < c * (pO + pC) + r * (1 - (pO + pC))) :
    0 < biasCoefficient S sO sC d c f ↔
      sO / sC <
        (d * (pO + pC) + r * (1 - (pO + pC))) / (c * (pO + pC) + r * (1 - (pO + pC))) := by
  rw [biasCoefficient_closed_form hsum hS hf hE, div_lt_div_iff₀ hsC hden]
  constructor
  · intro h
    by_contra hcon
    have hX : sC * (d * (pO + pC) + r * (1 - (pO + pC))) -
        sO * (c * (pO + pC) + r * (1 - (pO + pC))) ≤ 0 := by linarith
    nlinarith [mul_nonneg hfpos.le (neg_nonneg.mpr hX)]
  · intro h
    apply mul_pos hfpos
    linarith

/-- **Turning point at the defaults `c = 0`, `r = 1` (step 6).** With claims still
unreported (`F < 1`), the coefficient is negative exactly when
`sO / sC > 1 + d * F / (1 - F)`. -/
theorem biasCoefficient_neg_iff_default
    (hsum : pO + pC + pU = 1)
    (hS : S = pO * (sO + d * S) + pC * (sC + 0 * S) + pU * (1 * S))
    (hf : f * (pO * sO + pC * sC) = S)
    (hE : pO * sO + pC * sC ≠ 0)
    (hfpos : 0 < f) (hsC : 0 < sC) (hF : pO + pC < 1) :
    biasCoefficient S sO sC d 0 f < 0 ↔ 1 + d * (pO + pC) / (1 - (pO + pC)) < sO / sC := by
  have hden : 0 < 0 * (pO + pC) + 1 * (1 - (pO + pC)) := by linarith
  have hne : 1 - (pO + pC) ≠ 0 := by linarith
  rw [biasCoefficient_neg_iff hsum hS hf hE hfpos hsC hden]
  have hform : (d * (pO + pC) + 1 * (1 - (pO + pC))) / (0 * (pO + pC) + 1 * (1 - (pO + pC))) =
      1 + d * (pO + pC) / (1 - (pO + pC)) := by
    have h0 : 0 * (pO + pC) + 1 * (1 - (pO + pC)) = 1 - (pO + pC) := by ring
    have h1 : d * (pO + pC) + 1 * (1 - (pO + pC)) =
        (1 - (pO + pC)) + d * (pO + pC) := by ring
    rw [h0, h1, add_div, div_self hne]
  rw [hform]

/-- The turning point written with the book factor and the book's open share, as first
derived, equals the simpler form free of both. -/
theorem turning_point_forms
    (hsum : pO + pC + pU = 1)
    (hS : S = pO * (sO + d * S) + pC * (sC + c * S) + pU * (r * S))
    (hf : f * (pO * sO + pC * sC) = S)
    (hE : pO * sO + pC * sC ≠ 0)
    (hf0 : f ≠ 0) (hF : pO + pC ≠ 0) :
    ((f - 1) + (d - c) * f * (pO + pC) * (1 - pO / (pO + pC))) /
        (r * f * (1 - (pO + pC)) + c * f * (pO + pC)) =
      (d * (pO + pC) + r * (1 - (pO + pC))) / (c * (pO + pC) + r * (1 - (pO + pC))) := by
  have hq := book_excess_share hS hf hE
  have hU : pU = 1 - (pO + pC) := by linarith
  have hshare : (pO + pC) * (1 - pO / (pO + pC)) = pC := by
    field_simp
    ring
  have hnum : (f - 1) + (d - c) * f * (pO + pC) * (1 - pO / (pO + pC)) =
      f * (d * (pO + pC) + r * (1 - (pO + pC))) := by
    rw [mul_assoc ((d - c) * f), hshare, hq, hU]
    ring
  have hdenf : r * f * (1 - (pO + pC)) + c * f * (pO + pC) =
      f * (c * (pO + pC) + r * (1 - (pO + pC))) := by ring
  rw [hnum, hdenf, mul_div_mul_left _ _ hf0]

end

end Ldf
