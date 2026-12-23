/-!
# Tính đúng của mã hóa tuần tự Sinz cho ràng buộc "nhiều nhất một" (T2, ứng viên M6)

Biến chính `x 0, …, x (n-1)`, biến phụ `s 0, …, s (n-2)`. Hàm `seqAMO n` sinh danh sách mệnh đề
giống hệt hàm `amo_sequential` trong `puzzlesat/cnf.py`:

* `(¬x₀ ∨ s₀)`
* với `1 ≤ i ≤ n-2`: `(¬xᵢ ∨ sᵢ)`, `(¬sᵢ₋₁ ∨ sᵢ)`, `(¬xᵢ ∨ ¬sᵢ₋₁)`
* `(¬xₙ₋₁ ∨ ¬sₙ₋₂)`

Định lý chính `seqAMO_correct`: với mọi phép gán `x`,
`(∃ s, seqAMO n thỏa dưới (x, s)) ↔ AMO x n`.
Ngoài ra `seqAMO_length`: số mệnh đề đúng bằng `3n - 4` (n ≥ 2).
-/

namespace PuzzleSAT

inductive Var where
  | x : Nat → Var
  | s : Nat → Var

structure Lit where
  v : Var
  pos : Bool

abbrev Clause := List Lit

def pos (v : Var) : Lit := ⟨v, true⟩
def neg (v : Var) : Lit := ⟨v, false⟩

def Lit.eval (a : Var → Bool) (l : Lit) : Bool := if l.pos then a l.v else !(a l.v)
def Clause.eval (a : Var → Bool) (c : Clause) : Bool := c.any (Lit.eval a)
def evalCNF (a : Var → Bool) (f : List Clause) : Bool := f.all (Clause.eval a)

/-- Ba mệnh đề cho chỉ số giữa `i` (1 ≤ i ≤ n-2). -/
def mid (i : Nat) : List Clause :=
  [[neg (.x i), pos (.s i)], [neg (.s (i - 1)), pos (.s i)], [neg (.x i), neg (.s (i - 1))]]

/-- Mã hóa tuần tự Sinz cho AMO(x₀, …, xₙ₋₁). -/
def seqAMO (n : Nat) : List Clause :=
  if n ≤ 1 then []
  else [[neg (.x 0), pos (.s 0)]] ++ ((List.range (n - 2)).flatMap fun j => mid (j + 1))
       ++ [[neg (.x (n - 1)), neg (.s (n - 2))]]

/-- Phép gán ghép từ giá trị biến chính và biến phụ. -/
def assign (x s : Nat → Bool) : Var → Bool
  | .x i => x i
  | .s i => s i

/-- "Nhiều nhất một trong `x 0..x (n-1)` đúng". -/
def AMO (x : Nat → Bool) (n : Nat) : Prop :=
  ∀ i j, i < n → j < n → x i = true → x j = true → i = j

/-! ## Đặc trưng ngữ nghĩa của các mệnh đề -/

@[simp] theorem eval_pos (a : Var → Bool) (v : Var) : Lit.eval a (pos v) = a v := rfl
@[simp] theorem eval_neg (a : Var → Bool) (v : Var) : Lit.eval a (neg v) = !(a v) := rfl
@[simp] theorem assign_x (x s : Nat → Bool) (i : Nat) : assign x s (.x i) = x i := rfl
@[simp] theorem assign_s (x s : Nat → Bool) (i : Nat) : assign x s (.s i) = s i := rfl

theorem eval_two (a : Var → Bool) (l₁ l₂ : Lit) :
    Clause.eval a [l₁, l₂] = (Lit.eval a l₁ || Lit.eval a l₂) := by
  simp [Clause.eval, List.any]

theorem imp_tt (a b : Bool) : ((!a) || b) = true ↔ (a = true → b = true) := by
  cases a <;> cases b <;> simp

theorem not_tt (b : Bool) : ((!b) = true) ↔ b = false := by
  cases b <;> simp

theorem evalCNF_append (a : Var → Bool) (f g : List Clause) :
    evalCNF a (f ++ g) = true ↔ evalCNF a f = true ∧ evalCNF a g = true := by
  simp [evalCNF, List.all_append]

theorem evalCNF_flatMap (a : Var → Bool) (l : List Nat) (f : Nat → List Clause) :
    evalCNF a (l.flatMap f) = true ↔ ∀ j ∈ l, evalCNF a (f j) = true := by
  simp only [evalCNF, List.all_eq_true, List.mem_flatMap]
  constructor
  · intro h j hj c hc; exact h c ⟨j, hj, hc⟩
  · rintro h c ⟨j, hj, hc⟩; exact h j hj c hc

theorem evalCNF_single (a : Var → Bool) (c : Clause) :
    evalCNF a [c] = true ↔ Clause.eval a c = true := by
  simp [evalCNF]

theorem evalCNF_mid (x s : Nat → Bool) (i : Nat) :
    evalCNF (assign x s) (mid i) = true ↔
      (x i = true → s i = true) ∧ (s (i - 1) = true → s i = true) ∧
      (x i = true → s (i - 1) = false) := by
  simp only [mid, evalCNF, List.all_cons, List.all_nil, Bool.and_true, Bool.and_eq_true, eval_two,
    eval_pos, eval_neg, assign_x, assign_s, imp_tt, not_tt]

/-- Điều kiện mệnh đề của `seqAMO n` (n ≥ 2) viết dưới dạng mệnh đề logic. -/
def Holds (x s : Nat → Bool) (n : Nat) : Prop :=
  (x 0 = true → s 0 = true) ∧
  (∀ i, 1 ≤ i → i ≤ n - 2 →
      (x i = true → s i = true) ∧ (s (i - 1) = true → s i = true) ∧
      (x i = true → s (i - 1) = false)) ∧
  (x (n - 1) = true → s (n - 2) = false)

theorem eval_seqAMO (x s : Nat → Bool) (n : Nat) (hn : 2 ≤ n) :
    evalCNF (assign x s) (seqAMO n) = true ↔ Holds x s n := by
  have hn' : ¬ n ≤ 1 := by omega
  simp only [seqAMO, hn', if_false, evalCNF_append, evalCNF_single, evalCNF_flatMap, List.mem_range,
    evalCNF_mid, eval_two, eval_pos, eval_neg, assign_x, assign_s, imp_tt, not_tt, Holds]
  constructor
  · rintro ⟨⟨h0, hm⟩, hl⟩
    refine ⟨h0, ?_, hl⟩
    intro i hi1 hi2
    have := hm (i - 1) (by omega)
    have e : i - 1 + 1 = i := by omega
    rw [e] at this
    exact this
  · rintro ⟨h0, hm, hl⟩
    refine ⟨⟨h0, ?_⟩, hl⟩
    intro j hj
    have := hm (j + 1) (by omega) (by omega)
    simpa using this

/-! ## Chiều thuận: mọi mô hình của mã hóa thỏa AMO -/

/-- Nếu các mệnh đề thỏa thì `s i` đúng khi có `x j` đúng với `j ≤ i` (i ≤ n-2). -/
theorem s_of_prefix (x s : Nat → Bool) (n : Nat) (h : Holds x s n) :
    ∀ i, i ≤ n - 2 → ∀ j, j ≤ i → x j = true → s i = true := by
  intro i
  induction i with
  | zero =>
    intro _ j hj hx
    have : j = 0 := by omega
    subst this; exact h.1 hx
  | succ k ih =>
    intro hk j hj hx
    have ⟨m1, m2, _⟩ := h.2.1 (k + 1) (by omega) hk
    simp only [Nat.add_sub_cancel] at m2
    by_cases hjk : j = k + 1
    · subst hjk; exact m1 hx
    · exact m2 (ih (by omega) j (by omega) hx)

theorem amo_of_holds (x s : Nat → Bool) (n : Nat) (hn : 2 ≤ n) (h : Holds x s n) : AMO x n := by
  -- đủ chứng minh: không có i < j cùng đúng
  have key : ∀ i j, i < j → j < n → x i = true → x j = true → False := by
    intro i j hij hj hxi hxj
    by_cases hlast : j = n - 1
    · subst hlast
      have hs := s_of_prefix x s n h (n - 2) (Nat.le_refl _) i (by omega) hxi
      have := h.2.2 hxj
      rw [hs] at this; exact Bool.noConfusion this
    · have ⟨_, _, m3⟩ := h.2.1 j (by omega) (by omega)
      have hs := s_of_prefix x s n h (j - 1) (by omega) i (by omega) hxi
      have := m3 hxj
      rw [hs] at this; exact Bool.noConfusion this
  intro i j hi hj hxi hxj
  rcases Nat.lt_trichotomy i j with hlt | heq | hgt
  · exact (key i j hlt hj hxi hxj).elim
  · exact heq
  · exact (key j i hgt hi hxj hxi).elim

/-! ## Chiều ngược: chọn biến phụ bằng "hoặc tiền tố" -/

/-- `pre x i = x 0 ∨ … ∨ x i`. -/
def pre (x : Nat → Bool) : Nat → Bool
  | 0 => x 0
  | i + 1 => pre x i || x (i + 1)

theorem pre_iff (x : Nat → Bool) : ∀ i, pre x i = true ↔ ∃ j, j ≤ i ∧ x j = true := by
  intro i
  induction i with
  | zero =>
    simp only [pre]
    constructor
    · intro h; exact ⟨0, Nat.le_refl _, h⟩
    · rintro ⟨j, hj, hx⟩
      have : j = 0 := by omega
      subst this; exact hx
  | succ k ih =>
    simp only [pre, Bool.or_eq_true]
    constructor
    · rintro (h | h)
      · obtain ⟨j, hj, hx⟩ := ih.mp h; exact ⟨j, by omega, hx⟩
      · exact ⟨k + 1, Nat.le_refl _, h⟩
    · rintro ⟨j, hj, hx⟩
      by_cases hjk : j = k + 1
      · subst hjk; exact Or.inr hx
      · exact Or.inl (ih.mpr ⟨j, by omega, hx⟩)

theorem holds_of_amo (x : Nat → Bool) (n : Nat) (hn : 2 ≤ n) (h : AMO x n) :
    Holds x (pre x) n := by
  refine ⟨?_, ?_, ?_⟩
  · intro hx; simp [pre, hx]
  · intro i hi1 hi2
    refine ⟨?_, ?_, ?_⟩
    · intro hx; exact (pre_iff x i).mpr ⟨i, Nat.le_refl _, hx⟩
    · intro hp
      obtain ⟨j, hj, hx⟩ := (pre_iff x (i - 1)).mp hp
      exact (pre_iff x i).mpr ⟨j, by omega, hx⟩
    · intro hx
      cases hp : pre x (i - 1)
      · rfl
      · obtain ⟨j, hj, hxj⟩ := (pre_iff x (i - 1)).mp hp
        have := h j i (by omega) (by omega) hxj hx
        omega
  · intro hx
    cases hp : pre x (n - 2)
    · rfl
    · obtain ⟨j, hj, hxj⟩ := (pre_iff x (n - 2)).mp hp
      have := h j (n - 1) (by omega) (by omega) hxj hx
      omega

/-! ## Định lý chính -/

theorem seqAMO_correct (x : Nat → Bool) (n : Nat) :
    (∃ s, evalCNF (assign x s) (seqAMO n) = true) ↔ AMO x n := by
  by_cases hn : 2 ≤ n
  · constructor
    · rintro ⟨s, hs⟩
      exact amo_of_holds x s n hn ((eval_seqAMO x s n hn).mp hs)
    · intro h
      exact ⟨pre x, (eval_seqAMO x (pre x) n hn).mpr (holds_of_amo x n hn h)⟩
  · -- n ≤ 1: không có mệnh đề, AMO hiển nhiên
    have hn1 : n ≤ 1 := by omega
    constructor
    · intro _ i j hi hj _ _; omega
    · intro _; exact ⟨fun _ => false, by simp [seqAMO, hn1, evalCNF]⟩

/-- Số mệnh đề của mã hóa tuần tự: `3n - 4` với `n ≥ 2` (so với `n(n-1)/2` của mã hóa theo cặp). -/
theorem seqAMO_length (n : Nat) (hn : 2 ≤ n) : (seqAMO n).length = 3 * n - 4 := by
  have hn' : ¬ n ≤ 1 := by omega
  have h : ∀ m, ((List.range m).flatMap fun j => mid (j + 1)).length = 3 * m := by
    intro m
    induction m with
    | zero => simp
    | succ k ih =>
      rw [List.range_succ, List.flatMap_append, List.length_append, ih]
      simp [mid]
      omega
  simp only [seqAMO, hn', if_false, List.length_append, List.length_singleton, h]
  omega

end PuzzleSAT
