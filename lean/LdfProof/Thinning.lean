module

public import Mathlib

@[expose] public section

open scoped Nat NNReal
open ProbabilityTheory

namespace Ldf

/-- Poisson probability of the count `n` at mean `r`: `exp (-r) * r ^ n / n!`. -/
noncomputable def poissonMass (r : ℝ) (n : ℕ) : ℝ :=
  Real.exp (-r) * r ^ n / n !

/-- `poissonMass` is the mass Mathlib's Poisson measure puts on a single count. -/
theorem poissonMass_eq_poissonMeasure (r : ℝ≥0) (n : ℕ) :
    poissonMass r n = Po(r).real {n} :=
  (poissonMeasure_real_singleton r n).symm

theorem poissonMass_ne_zero {r : ℝ} (hr : r ≠ 0) (n : ℕ) : poissonMass r n ≠ 0 := by
  unfold poissonMass
  positivity

/-- **Thinning, any finite number of classes.** A Poisson total with mean `lam`, each unit
falling independently in class `i` with probability `p i`, has class counts `k` with joint
probability equal to the product of Poisson probabilities with means `lam * p i`. -/
theorem poisson_thinning {ι : Type*} [Fintype ι] (lam : ℝ) (p : ι → ℝ)
    (hp : ∑ i, p i = 1) (k : ι → ℕ) :
    poissonMass lam (∑ i, k i) *
        ((Nat.multinomial Finset.univ k : ℝ) * ∏ i, p i ^ k i) =
      ∏ i, poissonMass (lam * p i) (k i) := by
  unfold poissonMass
  have hfact : ((∑ i, k i)! : ℝ) =
      (∏ i, ((k i)! : ℝ)) * (Nat.multinomial Finset.univ k : ℝ) := by
    exact_mod_cast (Nat.multinomial_spec Finset.univ k).symm
  have hexp : Real.exp (-lam) = ∏ i, Real.exp (-(lam * p i)) := by
    rw [← Real.exp_sum, Finset.sum_neg_distrib, ← Finset.mul_sum, hp, mul_one]
  have hpow : lam ^ (∑ i, k i) = ∏ i, lam ^ k i :=
    (Finset.prod_pow_eq_pow_sum Finset.univ k lam).symm
  have hk : (∏ i, ((k i)! : ℝ)) ≠ 0 :=
    Finset.prod_ne_zero_iff.mpr fun i _ => by positivity
  have hm : (Nat.multinomial Finset.univ k : ℝ) ≠ 0 := by
    exact_mod_cast (Nat.multinomial_pos Finset.univ k).ne'
  rw [Finset.prod_div_distrib, Finset.prod_mul_distrib, hfact, hexp, hpow]
  simp only [mul_pow, Finset.prod_mul_distrib]
  field_simp

/-- Joint probability of `a` open, `b` closed and `m` unreported claims when the ultimate
count is Poisson with mean `lam` and each claim is open, closed or unreported with
probabilities `pO`, `pC`, `pU`: the Poisson probability of the total times the multinomial
probability of the split. -/
noncomputable def splitJoint (lam pO pC pU : ℝ) (a b m : ℕ) : ℝ :=
  poissonMass lam (a + b + m) *
    (((a + b + m)! : ℝ) / (a ! * b ! * m !) * pO ^ a * pC ^ b * pU ^ m)

/-- **Thinning, three classes (step 1, counts).** The joint probability of the open, closed
and unreported counts is the product of three Poisson probabilities with means `lam * pO`,
`lam * pC` and `lam * pU`. -/
theorem poisson_thinning_three (lam pO pC pU : ℝ) (h : pO + pC + pU = 1) (a b m : ℕ) :
    splitJoint lam pO pC pU a b m =
      poissonMass (lam * pO) a * poissonMass (lam * pC) b * poissonMass (lam * pU) m := by
  unfold splitJoint poissonMass
  have hexp : Real.exp (-lam) =
      Real.exp (-(lam * pO)) * Real.exp (-(lam * pC)) * Real.exp (-(lam * pU)) := by
    rw [← Real.exp_add, ← Real.exp_add]
    congr 1
    linear_combination lam * h
  rw [hexp]
  field_simp
  ring

/-- Step 1 for counts, stated on Mathlib's Poisson measure `Po(r)` with nonnegative
parameters: the probability of the total times the multinomial probability of the split is
the product of the three Poisson probabilities. -/
theorem poisson_thinning_three_measure (lam pO pC pU : ℝ≥0) (h : pO + pC + pU = 1)
    (a b m : ℕ) :
    Po(lam).real {a + b + m} *
        (((a + b + m)! : ℝ) / (a ! * b ! * m !) * (pO : ℝ) ^ a * (pC : ℝ) ^ b * (pU : ℝ) ^ m) =
      Po(lam * pO).real {a} * Po(lam * pC).real {b} * Po(lam * pU).real {m} := by
  simp only [← poissonMass_eq_poissonMeasure, NNReal.coe_mul]
  exact poisson_thinning_three lam pO pC pU (by exact_mod_cast h) a b m

/-- The explicit multinomial coefficient in `splitJoint` is Mathlib's `Nat.multinomial`. -/
theorem multinomial_three (a b m : ℕ) :
    ((a + b + m)! : ℝ) / (a ! * b ! * m !) =
      (Nat.multinomial Finset.univ ![a, b, m] : ℝ) := by
  have h := Nat.multinomial_spec Finset.univ ![a, b, m]
  simp only [Fin.prod_univ_three, Fin.sum_univ_three, Matrix.cons_val_zero,
    Matrix.cons_val_one, Matrix.cons_val_two] at h
  have h' : ((a ! * b ! * m ! : ℕ) : ℝ) * (Nat.multinomial Finset.univ ![a, b, m] : ℝ) =
      ((a + b + m)! : ℝ) := by exact_mod_cast h
  rw [← h']
  push_cast
  field_simp

/-- Poisson probabilities sum to one. -/
theorem poissonMass_hasSum_one (r : ℝ) : HasSum (poissonMass r) 1 := by
  convert (NormedSpace.expSeries_div_hasSum_exp (r : ℝ)).mul_left (Real.exp (-r)) using 1
  · funext n
    simp [poissonMass, mul_div_assoc]
  · simp [← Real.exp_eq_exp_ℝ, ← Real.exp_add]

theorem poissonMass_succ (r : ℝ) (m : ℕ) :
    ((m + 1 : ℕ) : ℝ) * poissonMass r (m + 1) = r * poissonMass r m := by
  unfold poissonMass
  rw [Nat.factorial_succ]
  push_cast
  field_simp
  ring

/-- The mean of a Poisson count is its parameter. -/
theorem poissonMass_hasSum_mean (r : ℝ) :
    HasSum (fun m : ℕ => (m : ℝ) * poissonMass r m) r := by
  have h : HasSum (fun m : ℕ => ((m + 1 : ℕ) : ℝ) * poissonMass r (m + 1)) r := by
    have h1 := (poissonMass_hasSum_one r).mul_left r
    rw [mul_one] at h1
    convert h1 using 1
    funext m
    exact poissonMass_succ r m
  simpa using (hasSum_nat_add_iff (f := fun m : ℕ => (m : ℝ) * poissonMass r m) 1).mp h

/-- Summing the joint probability over the unreported count gives the joint probability of
the open and closed counts, a product of two Poisson probabilities. -/
theorem splitJoint_hasSum_reported (lam pO pC pU : ℝ) (h : pO + pC + pU = 1) (a b : ℕ) :
    HasSum (fun m : ℕ => splitJoint lam pO pC pU a b m)
      (poissonMass (lam * pO) a * poissonMass (lam * pC) b) := by
  simpa [poisson_thinning_three lam pO pC pU h] using
    (poissonMass_hasSum_one (lam * pU)).mul_left
      (poissonMass (lam * pO) a * poissonMass (lam * pC) b)

/-- The unreported count weighted by the joint probability sums to the open-and-closed
probability times `lam * pU`. -/
theorem splitJoint_hasSum_unreported_moment (lam pO pC pU : ℝ) (h : pO + pC + pU = 1)
    (a b : ℕ) :
    HasSum (fun m : ℕ => (m : ℝ) * splitJoint lam pO pC pU a b m)
      (poissonMass (lam * pO) a * poissonMass (lam * pC) b * (lam * pU)) := by
  have hm := (poissonMass_hasSum_mean (lam * pU)).mul_left
    (poissonMass (lam * pO) a * poissonMass (lam * pC) b)
  convert hm using 1
  funext m
  rw [poisson_thinning_three lam pO pC pU h]
  ring

/-- **Conditional mean of the unreported count (step 2, counts).** Under the joint law of
step 1, the mean of the unreported count given `a` open and `b` closed claims is
`lam * pU`, whatever `a` and `b` are. -/
theorem unreported_conditional_mean (lam pO pC pU : ℝ) (h : pO + pC + pU = 1)
    (hO : lam * pO ≠ 0) (hC : lam * pC ≠ 0) (a b : ℕ) :
    (∑' m : ℕ, (m : ℝ) * splitJoint lam pO pC pU a b m) /
        (∑' m : ℕ, splitJoint lam pO pC pU a b m) =
      lam * pU := by
  rw [(splitJoint_hasSum_unreported_moment lam pO pC pU h a b).tsum_eq,
    (splitJoint_hasSum_reported lam pO pC pU h a b).tsum_eq]
  have hA := poissonMass_ne_zero hO a
  have hB := poissonMass_ne_zero hC b
  field_simp

/-- The unconditional mean of the unreported count: by step 1 its law is Poisson with mean
`lam * pU`. -/
theorem unreported_unconditional_mean (lam pU : ℝ) :
    ∑' m : ℕ, (m : ℝ) * poissonMass (lam * pU) m = lam * pU :=
  (poissonMass_hasSum_mean (lam * pU)).tsum_eq

/-- **Open count given the reported count (step 3c).** The joint probability of `a` open and
`b` closed claims is the Poisson probability of `a + b` reported claims, mean
`lam * (pO + pC)`, times the binomial probability of `a` successes in `a + b` trials at the
book's open share `pO / (pO + pC)`. -/
theorem open_given_reported_binomial (lam pO pC : ℝ) (hF : pO + pC ≠ 0) (a b : ℕ) :
    poissonMass (lam * pO) a * poissonMass (lam * pC) b =
      poissonMass (lam * (pO + pC)) (a + b) *
        (((a + b).choose a : ℝ) * (pO / (pO + pC)) ^ a * (1 - pO / (pO + pC)) ^ b) := by
  have hshare : 1 - pO / (pO + pC) = pC / (pO + pC) := by
    field_simp
    ring
  have hfact : ((a + b).choose a : ℝ) * (a ! * b !) = ((a + b)! : ℝ) := by
    have h := Nat.add_choose_mul_factorial_mul_factorial a b
    rw [← Nat.choose_symm_add] at h
    rw [← mul_assoc]
    exact_mod_cast h
  have hexp : Real.exp (-(lam * (pO + pC))) =
      Real.exp (-(lam * pO)) * Real.exp (-(lam * pC)) := by
    rw [← Real.exp_add]
    congr 1
    ring
  have hpow : (lam * (pO + pC)) ^ (a + b) *
      ((pO / (pO + pC)) ^ a * (pC / (pO + pC)) ^ b) = (lam * pO) ^ a * (lam * pC) ^ b := by
    have e1 : lam * (pO + pC) * (pO / (pO + pC)) = lam * pO := by field_simp
    have e2 : lam * (pO + pC) * (pC / (pO + pC)) = lam * pC := by field_simp
    calc (lam * (pO + pC)) ^ (a + b) * ((pO / (pO + pC)) ^ a * (pC / (pO + pC)) ^ b)
        = (lam * (pO + pC)) ^ a * (pO / (pO + pC)) ^ a *
            ((lam * (pO + pC)) ^ b * (pC / (pO + pC)) ^ b) := by
          rw [pow_add]
          generalize (lam * (pO + pC)) ^ a = x
          generalize (lam * (pO + pC)) ^ b = y
          ring
      _ = (lam * pO) ^ a * (lam * pC) ^ b := by rw [← mul_pow, ← mul_pow, e1, e2]
  have hch : ((a + b).choose a : ℝ) ≠ 0 := by
    exact_mod_cast (Nat.choose_pos (Nat.le_add_right a b)).ne'
  unfold poissonMass
  rw [hshare, hexp, ← hfact]
  calc Real.exp (-(lam * pO)) * (lam * pO) ^ a / a ! *
        (Real.exp (-(lam * pC)) * (lam * pC) ^ b / b !)
      = Real.exp (-(lam * pO)) * Real.exp (-(lam * pC)) *
          ((lam * pO) ^ a * (lam * pC) ^ b) / (a ! * b !) := by ring
    _ = Real.exp (-(lam * pO)) * Real.exp (-(lam * pC)) *
          ((lam * (pO + pC)) ^ (a + b) *
            ((pO / (pO + pC)) ^ a * (pC / (pO + pC)) ^ b)) / (a ! * b !) := by rw [hpow]
    _ = _ := by
      field_simp

end Ldf
