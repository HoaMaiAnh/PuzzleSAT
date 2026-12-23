import PuzzleSAT.Sinz
/-!
# Tiêu chí duy nhất bằng mệnh đề chặn (mục 2 của đề, dùng trong `puzzlesat/solve.py`)

Cho mô hình `m` và danh sách biến chính `ps`, mệnh đề chặn `¬σ` là `⋁_{v ∈ ps} (v ≠ m v)`.
* `block_eval`: `¬σ` đúng dưới `a` ⇔ `a` khác `m` trên một biến chính nào đó.
* `unique_iff_block_unsat`: mọi mô hình của `Φ` trùng `m` trên biến chính ⇔ `Φ ∧ ¬σ` không thỏa được.
-/

namespace PuzzleSAT

def block (m : Var → Bool) (ps : List Var) : Clause := ps.map fun v => ⟨v, !(m v)⟩

theorem lit_block (a m : Var → Bool) (v : Var) :
    Lit.eval a ⟨v, !(m v)⟩ = true ↔ a v ≠ m v := by
  unfold Lit.eval
  cases hm : m v <;> cases ha : a v <;> simp

theorem block_eval (a m : Var → Bool) (ps : List Var) :
    Clause.eval a (block m ps) = true ↔ ∃ v ∈ ps, a v ≠ m v := by
  simp only [Clause.eval, block, List.any_map, List.any_eq_true, Function.comp_apply]
  constructor
  · rintro ⟨v, hv, h⟩; exact ⟨v, hv, (lit_block a m v).mp h⟩
  · rintro ⟨v, hv, h⟩; exact ⟨v, hv, (lit_block a m v).mpr h⟩

theorem unique_iff_block_unsat (f : List Clause) (m : Var → Bool) (ps : List Var) :
    (∀ a, evalCNF a f = true → ∀ v ∈ ps, a v = m v) ↔
      ¬ ∃ a, evalCNF a (f ++ [block m ps]) = true := by
  constructor
  · rintro h ⟨a, ha⟩
    rw [evalCNF_append, evalCNF_single, block_eval] at ha
    obtain ⟨hf, v, hv, hne⟩ := ha
    exact hne (h a hf v hv)
  · intro h a ha v hv
    apply Classical.byContradiction
    intro hne
    exact h ⟨a, by rw [evalCNF_append, evalCNF_single, block_eval]; exact ⟨ha, v, hv, hne⟩⟩

end PuzzleSAT
