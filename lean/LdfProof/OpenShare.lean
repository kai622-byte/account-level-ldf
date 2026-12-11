module

public import Mathlib

@[expose] public section

open Finset

namespace Ldf

theorem sum_choose_mul_count (x y : ℝ) (n : ℕ) :
    ∑ k ∈ range (n + 1), (k : ℝ) * ((n.choose k : ℝ) * x ^ k * y ^ (n - k)) =
      n * x * (x + y) ^ (n - 1) := by
  cases n with
  | zero => simp
  | succ m =>
    rw [sum_range_succ']
    simp only [Nat.cast_zero, zero_mul, add_zero, Nat.add_sub_cancel]
    have hterm : ∀ j ∈ range (m + 1),
        ((j + 1 : ℕ) : ℝ) * (((m + 1).choose (j + 1) : ℝ) * x ^ (j + 1) * y ^ (m + 1 - (j + 1))) =
          ((m + 1 : ℕ) : ℝ) * x * (x ^ j * y ^ (m - j) * (m.choose j : ℝ)) := by
      intro j _
      have hc : ((m + 1 : ℕ) : ℝ) * (m.choose j : ℝ) =
          ((m + 1).choose (j + 1) : ℝ) * ((j + 1 : ℕ) : ℝ) := by
        exact_mod_cast Nat.add_one_mul_choose_eq m j
      rw [Nat.add_sub_add_right, pow_succ]
      linear_combination (-(x ^ j * x * y ^ (m - j))) * hc
    rw [sum_congr rfl hterm, ← mul_sum, ← add_pow]

theorem sum_choose_mul_count_pairs (x y : ℝ) (n : ℕ) :
    ∑ k ∈ range (n + 1), (k : ℝ) * ((k : ℝ) - 1) * ((n.choose k : ℝ) * x ^ k * y ^ (n - k)) =
      n * (n - 1) * x ^ 2 * (x + y) ^ (n - 2) := by
  cases n with
  | zero => simp
  | succ m =>
    rw [sum_range_succ']
    simp only [Nat.cast_zero, zero_mul, add_zero]
    have hterm : ∀ j ∈ range (m + 1),
        ((j + 1 : ℕ) : ℝ) * (((j + 1 : ℕ) : ℝ) - 1) *
            (((m + 1).choose (j + 1) : ℝ) * x ^ (j + 1) * y ^ (m + 1 - (j + 1))) =
          ((m + 1 : ℕ) : ℝ) * x * ((j : ℝ) * ((m.choose j : ℝ) * x ^ j * y ^ (m - j))) := by
      intro j _
      have hc : ((m + 1 : ℕ) : ℝ) * (m.choose j : ℝ) =
          ((m + 1).choose (j + 1) : ℝ) * ((j + 1 : ℕ) : ℝ) := by
        exact_mod_cast Nat.add_one_mul_choose_eq m j
      rw [Nat.add_sub_add_right, pow_succ]
      push_cast at hc ⊢
      linear_combination (-((j : ℝ) * x ^ j * x * y ^ (m - j))) * hc
    have hexp : m + 1 - 2 = m - 1 := by omega
    rw [sum_congr rfl hterm, ← mul_sum, sum_choose_mul_count, hexp]
    push_cast
    ring

/-- Binomial probabilities with `n` trials and success probability `p` sum to one. -/
theorem binomial_sum_one (n : ℕ) (p : ℝ) :
    ∑ k ∈ range (n + 1), (n.choose k : ℝ) * p ^ k * (1 - p) ^ (n - k) = 1 := by
  have h := add_pow p (1 - p) n
  rw [show p + (1 - p) = 1 by ring, one_pow] at h
  exact (sum_congr rfl fun k _ => by ring).trans h.symm

/-- **Mean of the open share given the reported count (step 3c).** With `n ≠ 0` reported
claims each open with probability `p`, the expected open share `k / n` is `p`. -/
theorem binomial_share_mean {n : ℕ} (hn : n ≠ 0) (p : ℝ) :
    ∑ k ∈ range (n + 1), (n.choose k : ℝ) * p ^ k * (1 - p) ^ (n - k) * ((k : ℝ) / n) = p := by
  have hn' : (n : ℝ) ≠ 0 := Nat.cast_ne_zero.mpr hn
  have h1 := sum_choose_mul_count p (1 - p) n
  rw [show p + (1 - p) = 1 by ring, one_pow, mul_one] at h1
  have hterm : ∀ k ∈ range (n + 1),
      (n.choose k : ℝ) * p ^ k * (1 - p) ^ (n - k) * ((k : ℝ) / n) =
        (1 / n) * ((k : ℝ) * ((n.choose k : ℝ) * p ^ k * (1 - p) ^ (n - k))) := by
    intro k _
    field_simp
  rw [sum_congr rfl hterm, ← mul_sum, h1]
  field_simp

/-- **Variance of the open share given the reported count (step 3c).** With `n ≠ 0`
reported claims each open with probability `p`, the open share `k / n` has variance
`p * (1 - p) / n` about its mean `p`. -/
theorem binomial_share_variance {n : ℕ} (hn : n ≠ 0) (p : ℝ) :
    ∑ k ∈ range (n + 1),
        (n.choose k : ℝ) * p ^ k * (1 - p) ^ (n - k) * ((k : ℝ) / n - p) ^ 2 =
      p * (1 - p) / n := by
  have hn' : (n : ℝ) ≠ 0 := Nat.cast_ne_zero.mpr hn
  have h0 := binomial_sum_one n p
  have h1 := sum_choose_mul_count p (1 - p) n
  have h2 := sum_choose_mul_count_pairs p (1 - p) n
  rw [show p + (1 - p) = 1 by ring, one_pow, mul_one] at h1 h2
  have hterm : ∀ k ∈ range (n + 1),
      (n.choose k : ℝ) * p ^ k * (1 - p) ^ (n - k) * ((k : ℝ) / n - p) ^ 2 =
        (1 / (n : ℝ) ^ 2) *
            ((k : ℝ) * ((k : ℝ) - 1) * ((n.choose k : ℝ) * p ^ k * (1 - p) ^ (n - k))) +
          ((1 - 2 * n * p) / (n : ℝ) ^ 2) *
            ((k : ℝ) * ((n.choose k : ℝ) * p ^ k * (1 - p) ^ (n - k))) +
          p ^ 2 * ((n.choose k : ℝ) * p ^ k * (1 - p) ^ (n - k)) := by
    intro k _
    field_simp
    ring
  rw [sum_congr rfl hterm, sum_add_distrib, sum_add_distrib, ← mul_sum, ← mul_sum, ← mul_sum,
    h0, h1, h2]
  field_simp
  ring

end Ldf
