module

public import Mathlib
public import LdfProof.Thinning
public import LdfProof.OpenShare
public import LdfProof.BookFactorBias

@[expose] public section

open Finset

namespace Ldf

/-- The second factorial moment of a Poisson count is the square of its parameter. -/
theorem poissonMass_hasSum_pairs (r : ℝ) :
    HasSum (fun m : ℕ => (m : ℝ) * ((m : ℝ) - 1) * poissonMass r m) (r ^ 2) := by
  have h : HasSum
      (fun m : ℕ => ((m + 1 : ℕ) : ℝ) * (((m + 1 : ℕ) : ℝ) - 1) * poissonMass r (m + 1))
      (r ^ 2) := by
    have h1 := (poissonMass_hasSum_mean r).mul_left r
    convert h1 using 1
    · funext m
      have hs := poissonMass_succ r m
      push_cast at hs ⊢
      linear_combination (m : ℝ) * hs
    · ring
  simpa using
    (hasSum_nat_add_iff (f := fun m : ℕ => (m : ℝ) * ((m : ℝ) - 1) * poissonMass r m) 1).mp h

/-- **Variance of a Poisson count (step 7).** The squared deviation of a Poisson count from
its parameter has mean equal to the parameter. -/
theorem poissonMass_hasSum_variance (r : ℝ) :
    HasSum (fun m : ℕ => ((m : ℝ) - r) ^ 2 * poissonMass r m) r := by
  have h := ((poissonMass_hasSum_pairs r).add
    ((poissonMass_hasSum_mean r).mul_left (1 - 2 * r))).add
      ((poissonMass_hasSum_one r).mul_left (r ^ 2))
  convert h using 1
  · funext m
    ring
  · ring

/-- **Second moment of the book factor's conditional bias given the reported count
(step 7).** With `n ≠ 0` reported claims each open with probability `p`, the conditional
bias `n * κ * (p - k / n) + u * (n - nbar)` of step 3 has second moment
`n * κ ^ 2 * p * (1 - p) + u ^ 2 * (n - nbar) ^ 2` over the binomial law of the open
count `k`. -/
theorem bias_second_moment_given_count {n : ℕ} (hn : n ≠ 0) (p κ u nbar : ℝ) :
    ∑ k ∈ range (n + 1), (n.choose k : ℝ) * p ^ k * (1 - p) ^ (n - k) *
        ((n : ℝ) * κ * (p - (k : ℝ) / n) + u * ((n : ℝ) - nbar)) ^ 2 =
      (n : ℝ) * κ ^ 2 * (p * (1 - p)) + u ^ 2 * ((n : ℝ) - nbar) ^ 2 := by
  have hn' : (n : ℝ) ≠ 0 := Nat.cast_ne_zero.mpr hn
  have h0 := binomial_sum_one n p
  have h1 := binomial_share_mean hn p
  have h2 := binomial_share_variance hn p
  have hterm : ∀ k ∈ range (n + 1),
      (n.choose k : ℝ) * p ^ k * (1 - p) ^ (n - k) *
          ((n : ℝ) * κ * (p - (k : ℝ) / n) + u * ((n : ℝ) - nbar)) ^ 2 =
        ((n : ℝ) * κ) ^ 2 *
            ((n.choose k : ℝ) * p ^ k * (1 - p) ^ (n - k) * ((k : ℝ) / n - p) ^ 2) +
          (2 * (n : ℝ) * κ * u * ((n : ℝ) - nbar)) *
            (p * ((n.choose k : ℝ) * p ^ k * (1 - p) ^ (n - k)) -
              (n.choose k : ℝ) * p ^ k * (1 - p) ^ (n - k) * ((k : ℝ) / n)) +
          (u * ((n : ℝ) - nbar)) ^ 2 * ((n.choose k : ℝ) * p ^ k * (1 - p) ^ (n - k)) := by
    intro k _
    ring
  rw [sum_congr rfl hterm, sum_add_distrib, sum_add_distrib, ← mul_sum, ← mul_sum, ← mul_sum,
    sum_sub_distrib, ← mul_sum, h0, h1, h2]
  field_simp
  ring

/-- **Open-share and reported-count terms (step 7).** Averaging the second moment of the
conditional bias over a Poisson reported count with mean `nbar` gives
`nbar * (κ ^ 2 * p * (1 - p) + u ^ 2)`: the binomial variance of the open share and the
Poisson variance of the reported count. -/
theorem bias_second_moment (nbar p κ u : ℝ) :
    HasSum
      (fun n : ℕ =>
        ((n : ℝ) * κ ^ 2 * (p * (1 - p)) + u ^ 2 * ((n : ℝ) - nbar) ^ 2) * poissonMass nbar n)
      (nbar * (κ ^ 2 * (p * (1 - p)) + u ^ 2)) := by
  have h := ((poissonMass_hasSum_mean nbar).mul_left (κ ^ 2 * (p * (1 - p)))).add
    ((poissonMass_hasSum_variance nbar).mul_left (u ^ 2))
  convert h using 1
  · funext n
    ring
  · ring

/-- A weighted sum of two squares splits into the squared difference and the squared
weighted sum. -/
theorem weighted_square_split (pO pC aO aC : ℝ) :
    (pO + pC) * (pO * aO ^ 2 + pC * aC ^ 2) =
      (aC - aO) ^ 2 * (pO * pC) + (pO * aO + pC * aC) ^ 2 := by
  ring

section

variable {pO pC pU S sO sC d c r f : ℝ}

/-- **The squared difference in closed form, before dividing by the reported share
(step 7).** `vO` and `vC` are the variances of reported incurred per open and per closed
claim. The left side is the compound Poisson variance of the book-factor estimate less the
status estimate; the right side collects it by incurred per claim, open share and reported
count. -/
theorem squared_difference_times_reported_share {lam vO vC : ℝ}
    (hsum : pO + pC + pU = 1)
    (hS : S = pO * (sO + d * S) + pC * (sC + c * S) + pU * (r * S))
    (hf : f * (pO * sO + pC * sC) = S) :
    lam * (pO * ((f - 1) ^ 2 * vO + ((f - 1) * sO - d * S) ^ 2) +
          pC * ((f - 1) ^ 2 * vC + ((f - 1) * sC - c * S) ^ 2)) * (pO + pC) =
      lam * ((f - 1) ^ 2 * ((pO + pC) * (pO * vO + pC * vC)) +
        biasCoefficient S sO sC d c f ^ 2 * (pO * pC) +
        (r * S * (1 - (pO + pC))) ^ 2) := by
  have hU : pU = 1 - (pO + pC) := by linarith
  have key := book_excess_balance hS hf
  subst hU
  have hE : pO * ((f - 1) * sO - d * S) + pC * ((f - 1) * sC - c * S) =
      r * S * (1 - (pO + pC)) := by
    linear_combination key
  have hsplit := weighted_square_split pO pC ((f - 1) * sO - d * S) ((f - 1) * sC - c * S)
  rw [hE] at hsplit
  unfold biasCoefficient
  linear_combination lam * hsplit

/-- **The squared difference in closed form (step 7).** With `F = pO + pC ≠ 0`, the
expected squared difference between the book-factor and status estimates of an account-year
with expected ultimate count `lam` is `lam * F` times the sum of three terms: the variance
of incurred per claim times `(f - 1) ^ 2`, the squared bias coefficient times the binomial
variance of one claim's status, and the squared unreported cost per reported claim. -/
theorem squared_difference_closed_form {lam vO vC : ℝ}
    (hsum : pO + pC + pU = 1)
    (hS : S = pO * (sO + d * S) + pC * (sC + c * S) + pU * (r * S))
    (hf : f * (pO * sO + pC * sC) = S)
    (hF : pO + pC ≠ 0) :
    lam * (pO * ((f - 1) ^ 2 * vO + ((f - 1) * sO - d * S) ^ 2) +
          pC * ((f - 1) ^ 2 * vC + ((f - 1) * sC - c * S) ^ 2)) =
      lam * (pO + pC) *
        ((f - 1) ^ 2 * (pO / (pO + pC) * vO + (1 - pO / (pO + pC)) * vC) +
          biasCoefficient S sO sC d c f ^ 2 * (pO / (pO + pC) * (1 - pO / (pO + pC))) +
          (r * S * ((1 - (pO + pC)) / (pO + pC))) ^ 2) := by
  have hA := squared_difference_times_reported_share (lam := lam) (vO := vO) (vC := vC)
    hsum hS hf
  have hR : lam * (pO + pC) *
        ((f - 1) ^ 2 * (pO / (pO + pC) * vO + (1 - pO / (pO + pC)) * vC) +
          biasCoefficient S sO sC d c f ^ 2 * (pO / (pO + pC) * (1 - pO / (pO + pC))) +
          (r * S * ((1 - (pO + pC)) / (pO + pC))) ^ 2) * (pO + pC) =
      lam * ((f - 1) ^ 2 * ((pO + pC) * (pO * vO + pC * vC)) +
        biasCoefficient S sO sC d c f ^ 2 * (pO * pC) +
        (r * S * (1 - (pO + pC))) ^ 2) := by
    field_simp
    ring
  exact mul_right_cancel₀ hF (hA.trans hR.symm)

end

/-- **The status estimator's mean squared error per expected reported claim (step 7).**
`wO`, `wC` are the variances of remaining development per open and per closed claim and
`mU` the second moment of the ultimate of an unreported claim. -/
theorem status_error_per_reported {lam pO pC pU wO wC mU : ℝ}
    (hsum : pO + pC + pU = 1) (hF : pO + pC ≠ 0) :
    lam * (pO * wO + pC * wC + pU * mU) =
      lam * (pO + pC) *
        (pO / (pO + pC) * wO + (1 - pO / (pO + pC)) * wC +
          (1 - (pO + pC)) / (pO + pC) * mU) := by
  have hU : pU = 1 - (pO + pC) := by linarith
  subst hU
  field_simp
  ring

/-- Mean squared error of the blend with weight `w` on the status estimate, per expected
reported claim: `v` is the status estimator's own error, `g` the squared difference and
`χ` the covariance term of step 7. -/
def blendError (v g χ w : ℝ) : ℝ :=
  v + (1 - w) ^ 2 * g - 2 * (1 - w) * χ

/-- The blend error as its minimum plus a square. -/
theorem blendError_eq {v g χ w : ℝ} (hg : g ≠ 0) :
    blendError v g χ w = v - χ ^ 2 / g + g * (w - (1 - χ / g)) ^ 2 := by
  unfold blendError
  field_simp
  ring

/-- **The weight that minimizes the blend's mean squared error (step 8).** For `g > 0`
the weight `1 - χ / g` on the status estimate does at least as well as any other. -/
theorem blendError_min {v g χ : ℝ} (hg : 0 < g) (w : ℝ) :
    blendError v g χ (1 - χ / g) ≤ blendError v g χ w := by
  have h1 := blendError_eq (v := v) (χ := χ) (w := w) hg.ne'
  have h2 := blendError_eq (v := v) (χ := χ) (w := 1 - χ / g) hg.ne'
  have h3 : (0 : ℝ) ≤ g * (w - (1 - χ / g)) ^ 2 := by positivity
  have h4 : g * ((1 - χ / g) - (1 - χ / g)) ^ 2 = 0 := by ring
  rw [h1, h2, h4]
  linarith

/-- With no covariance term the best weight is one and a weight `w` costs
`(1 - w) ^ 2 * g`. -/
theorem blendError_no_covariance (v g w : ℝ) :
    blendError v g 0 w = blendError v g 0 1 + (1 - w) ^ 2 * g := by
  unfold blendError
  ring

/-- **Credibility form of the weight on the book factor (step 8).** With `t` the variance
of the account severity relativity, `a = (f - 1) ^ 2 * sbar ^ 2`, `b = (f - 1) ^ 2 * q` and
`lam = (f - 1) * S * (d * o * sO + c * (1 - o) * sC)`, one minus the best weight on the
status estimate is `(nbar + k0) / (nbar + k)` with `k0 = lam / a` and
`k = g / (t * a) + b / a`. -/
theorem book_factor_weight_credibility_form {g t a b lam nbar : ℝ}
    (ht : t ≠ 0) (ha : a ≠ 0) (hD : g + t * (b + a * nbar) ≠ 0) :
    1 - (g + t * (b - lam)) / (g + t * (b + a * nbar)) =
      (nbar + lam / a) / (nbar + (g / (t * a) + b / a)) := by
  have h : nbar + (g / (t * a) + b / a) = (g + t * (b + a * nbar)) / (t * a) := by
    field_simp
    ring
  rw [h]
  field_simp
  ring

end Ldf
