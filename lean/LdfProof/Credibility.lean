module

public import Mathlib
public import LdfProof.Thinning

@[expose] public section

open Filter Topology MeasureTheory Set ProbabilityTheory
open scoped Nat

namespace Ldf

/-- Posterior mean of an account's frequency relativity: gamma prior with mean 1 and shape
`K`, `n` claims reported where `A` were expected at relativity 1. -/
noncomputable def posteriorRelativity (K A n : ℝ) : ℝ :=
  (K + n) / (K + A)

/-- Expected unreported count of an account-year: the posterior relativity times the prior
expected count `N0` times the share not yet reported. -/
noncomputable def unreportedCount (K A n N0 F : ℝ) : ℝ :=
  posteriorRelativity K A n * N0 * (1 - F)

/-- **Credibility form (step 5).** The posterior relativity is the account's own ratio
`n / A` with weight `Z = A / (A + K)` and the book's relativity 1 with weight `1 - Z`. -/
theorem posteriorRelativity_credibility_form {K A n : ℝ} (hA : A ≠ 0) (hAK : A + K ≠ 0) :
    posteriorRelativity K A n = A / (A + K) * (n / A) + (1 - A / (A + K)) := by
  have hKA : K + A ≠ 0 := by rwa [add_comm]
  unfold posteriorRelativity
  field_simp
  ring

/-- **Limit `K → ∞` (step 5).** The relativity tends to 1: frequency known. -/
theorem posteriorRelativity_tendsto_one (A n : ℝ) :
    Tendsto (fun K => posteriorRelativity K A n) atTop (𝓝 1) := by
  have h : Tendsto (fun K : ℝ => 1 + (n - A) / (K + A)) atTop (𝓝 (1 + 0)) :=
    tendsto_const_nhds.add
      (tendsto_const_nhds.div_atTop (tendsto_atTop_add_const_right atTop A tendsto_id))
  rw [add_zero] at h
  refine h.congr' ?_
  filter_upwards [eventually_gt_atTop (-A)] with K hK
  have hKA : K + A ≠ 0 := by linarith
  unfold posteriorRelativity
  field_simp
  ring

/-- **Limit `K → 0` (step 5).** The relativity tends to the account's own ratio `n / A`. -/
theorem posteriorRelativity_tendsto_own {A : ℝ} (hA : A ≠ 0) (n : ℝ) :
    Tendsto (fun K => posteriorRelativity K A n) (𝓝[>] 0) (𝓝 (n / A)) := by
  have hnum : ContinuousAt (fun K : ℝ => K + n) 0 := continuousAt_id.add continuousAt_const
  have hden : ContinuousAt (fun K : ℝ => K + A) 0 := continuousAt_id.add continuousAt_const
  have hne : (fun K : ℝ => K + A) 0 ≠ 0 := by simpa using hA
  have hc : ContinuousAt (fun K : ℝ => (K + n) / (K + A)) 0 := hnum.div hden hne
  have h0 : posteriorRelativity 0 A n = n / A := by simp [posteriorRelativity]
  rw [← h0]
  exact hc.tendsto.mono_left nhdsWithin_le_nhds

/-- As `K → ∞` the unreported count tends to the exposure-based count `N0 * (1 - F)`,
which does not depend on the reported count. -/
theorem unreportedCount_tendsto_exposure (A n N0 F : ℝ) :
    Tendsto (fun K => unreportedCount K A n N0 F) atTop (𝓝 (N0 * (1 - F))) := by
  have h := ((posteriorRelativity_tendsto_one A n).mul_const N0).mul_const (1 - F)
  rw [one_mul] at h
  exact h

/-- As `K → 0` the unreported count tends to the account's own ratio times the exposure
count. -/
theorem unreportedCount_tendsto_own {A : ℝ} (hA : A ≠ 0) (n N0 F : ℝ) :
    Tendsto (fun K => unreportedCount K A n N0 F) (𝓝[>] 0) (𝓝 (n / A * N0 * (1 - F))) :=
  ((posteriorRelativity_tendsto_own hA n).mul_const N0).mul_const (1 - F)

/-- For a one-year account, `A = N0 * F`, the `K → 0` limit is the chain-ladder count
`n * (1 - F) / F`. -/
theorem own_count_single_year {N0 F : ℝ} (hN : N0 ≠ 0) (hF : F ≠ 0) (n : ℝ) :
    n / (N0 * F) * N0 * (1 - F) = n * (1 - F) / F := by
  field_simp

/-- Likelihood of the reported counts `n y` over the account's years `y ∈ s` given the
relativity `θ`: independent Poisson counts with means `θ * a y`. -/
noncomputable def reportedLikelihood {ι : Type*} (s : Finset ι) (a : ι → ℝ) (n : ι → ℕ)
    (θ : ℝ) : ℝ :=
  ∏ y ∈ s, poissonMass (θ * a y) (n y)

/-- The likelihood depends on `θ` only through the total count and the total expected
count. -/
theorem reportedLikelihood_eq {ι : Type*} (s : Finset ι) (a : ι → ℝ) (n : ι → ℕ) (θ : ℝ) :
    reportedLikelihood s a n θ =
      (∏ y ∈ s, a y ^ n y / (n y)!) *
        (θ ^ (∑ y ∈ s, n y) * Real.exp (-((∑ y ∈ s, a y) * θ))) := by
  have hterm : ∀ y ∈ s, poissonMass (θ * a y) (n y) =
      a y ^ n y / (n y)! * (θ ^ n y * Real.exp (-(a y * θ))) := by
    intro y _
    unfold poissonMass
    rw [mul_comm θ (a y), mul_pow]
    ring
  unfold reportedLikelihood
  rw [Finset.prod_congr rfl hterm, Finset.prod_mul_distrib, Finset.prod_mul_distrib,
    Finset.prod_pow_eq_pow_sum, ← Real.exp_sum, Finset.sum_neg_distrib, ← Finset.sum_mul]

/-- Ratio of the two gamma integrals behind the posterior mean, for a likelihood
proportional to `θ ^ N * exp (-(A * θ))`. -/
theorem posterior_kernel_ratio {K A c : ℝ} (N : ℕ) (hK : 0 < K) (hA : 0 ≤ A) (hc : c ≠ 0) :
    (∫ θ in Ioi (0 : ℝ),
          θ * (gammaPDFReal K K θ * (c * (θ ^ N * Real.exp (-(A * θ)))))) /
        (∫ θ in Ioi (0 : ℝ), gammaPDFReal K K θ * (c * (θ ^ N * Real.exp (-(A * θ))))) =
      (K + N) / (K + A) := by
  have hKA : 0 < K + A := by linarith
  have hKN : 0 < K + (N : ℝ) := by positivity
  have hG : Real.Gamma K ≠ 0 := (Real.Gamma_pos_of_pos hK).ne'
  have hKK : K ^ K ≠ 0 := (Real.rpow_pos_of_pos hK K).ne'
  have hden : ∀ θ ∈ Ioi (0 : ℝ),
      gammaPDFReal K K θ * (c * (θ ^ N * Real.exp (-(A * θ)))) =
        K ^ K / Real.Gamma K * c * (θ ^ (K + N - 1) * Real.exp (-((K + A) * θ))) := by
    intro θ hθ
    have hθ' : (0 : ℝ) < θ := hθ
    have hpow : θ ^ (K + (N : ℝ) - 1) = θ ^ (K - 1) * θ ^ N := by
      rw [← Real.rpow_natCast θ N, ← Real.rpow_add hθ']
      congr 1
      ring
    have hexp : Real.exp (-((K + A) * θ)) = Real.exp (-(K * θ)) * Real.exp (-(A * θ)) := by
      rw [← Real.exp_add]
      congr 1
      ring
    rw [gammaPDFReal, ite_eq_left hθ'.le, hpow, hexp]
    ring
  have hnum : ∀ θ ∈ Ioi (0 : ℝ),
      θ * (gammaPDFReal K K θ * (c * (θ ^ N * Real.exp (-(A * θ))))) =
        K ^ K / Real.Gamma K * c * (θ ^ (K + N + 1 - 1) * Real.exp (-((K + A) * θ))) := by
    intro θ hθ
    have hθ' : (0 : ℝ) < θ := hθ
    have hpow : θ ^ (K + (N : ℝ) + 1 - 1) = θ ^ (K + (N : ℝ) - 1) * θ := by
      rw [show K + (N : ℝ) + 1 - 1 = K + N - 1 + 1 by ring, Real.rpow_add_one hθ'.ne']
    rw [hden θ hθ, hpow]
    ring
  have hX : (1 / (K + A)) ^ (K + (N : ℝ)) ≠ 0 :=
    (Real.rpow_pos_of_pos (by positivity) _).ne'
  have hGN : Real.Gamma (K + N) ≠ 0 := (Real.Gamma_pos_of_pos hKN).ne'
  rw [setIntegral_congr_fun measurableSet_Ioi hnum,
    setIntegral_congr_fun measurableSet_Ioi hden, integral_const_mul, integral_const_mul,
    Real.integral_rpow_mul_exp_neg_mul_Ioi (by linarith : 0 < K + N + 1) hKA,
    Real.integral_rpow_mul_exp_neg_mul_Ioi hKN hKA,
    Real.rpow_add_one (by positivity), Real.Gamma_add_one hKN.ne']
  field_simp

/-- **Gamma-Poisson posterior mean (step 5).** With a gamma prior of shape and rate `K` on
the relativity `θ` and independent Poisson reported counts `n y` with means `θ * a y`, the
posterior mean of `θ`, the integral of `θ` against prior times likelihood over the integral
of prior times likelihood, is `(K + Σ n) / (K + Σ a)`. -/
theorem gamma_poisson_posterior_mean {ι : Type*} (s : Finset ι) (a : ι → ℝ) (n : ι → ℕ)
    {K : ℝ} (hK : 0 < K) (ha : ∀ y ∈ s, 0 < a y) :
    (∫ θ in Ioi (0 : ℝ), θ * (gammaPDFReal K K θ * reportedLikelihood s a n θ)) /
        (∫ θ in Ioi (0 : ℝ), gammaPDFReal K K θ * reportedLikelihood s a n θ) =
      posteriorRelativity K (∑ y ∈ s, a y) (∑ y ∈ s, (n y : ℝ)) := by
  have hA : 0 ≤ ∑ y ∈ s, a y := Finset.sum_nonneg fun y hy => (ha y hy).le
  have hc : (∏ y ∈ s, a y ^ n y / (n y)!) ≠ 0 :=
    (Finset.prod_pos fun y hy => div_pos (pow_pos (ha y hy) _) (by positivity)).ne'
  unfold posteriorRelativity
  rw [← Nat.cast_sum]
  simp only [reportedLikelihood_eq]
  exact posterior_kernel_ratio _ hK hA hc

/-- **Expected unreported count given the reported counts (step 5).** Given the relativity
`θ` the unreported count of an account-year is Poisson with mean `θ * (N0 * (1 - F))`,
independent of the reported counts. Averaging its mean over the posterior of `θ` gives
`g * N0 * (1 - F)` with `g` the posterior relativity. -/
theorem unreported_count_posterior_mean {ι : Type*} (s : Finset ι) (a : ι → ℝ) (n : ι → ℕ)
    {K : ℝ} (hK : 0 < K) (ha : ∀ y ∈ s, 0 < a y) (N0 F : ℝ) :
    (∫ θ in Ioi (0 : ℝ),
          (∑' m : ℕ, (m : ℝ) * poissonMass (θ * (N0 * (1 - F))) m) *
            (gammaPDFReal K K θ * reportedLikelihood s a n θ)) /
        (∫ θ in Ioi (0 : ℝ), gammaPDFReal K K θ * reportedLikelihood s a n θ) =
      unreportedCount K (∑ y ∈ s, a y) (∑ y ∈ s, (n y : ℝ)) N0 F := by
  have hmean : ∀ θ : ℝ,
      (∑' m : ℕ, (m : ℝ) * poissonMass (θ * (N0 * (1 - F))) m) = θ * (N0 * (1 - F)) :=
    fun θ => (poissonMass_hasSum_mean _).tsum_eq
  have hint : (∫ θ in Ioi (0 : ℝ),
        θ * (N0 * (1 - F)) * (gammaPDFReal K K θ * reportedLikelihood s a n θ)) =
      N0 * (1 - F) *
        ∫ θ in Ioi (0 : ℝ), θ * (gammaPDFReal K K θ * reportedLikelihood s a n θ) := by
    rw [← integral_const_mul]
    refine integral_congr_ae (Filter.Eventually.of_forall fun θ => ?_)
    dsimp only
    ring
  simp only [hmean]
  rw [hint, mul_div_assoc, gamma_poisson_posterior_mean s a n hK ha]
  unfold unreportedCount
  ring

end Ldf
