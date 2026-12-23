"""Ba cấp suy luận trên CNF (T5) dùng cho chế độ gợi ý (F3) và phân loại độ khó (F5).

* Cấp 1 – lan truyền đơn vị (UP): nếu mọi literal của một mệnh đề trừ ``ℓ`` đều sai thì ``ℓ`` đúng.
* Cấp 2 – thăm dò literal thất bại (failed literal probing, FLP): nếu ``Φ ∧ ℓ`` dẫn tới mâu thuẫn chỉ
  bằng UP thì suy ra ``¬ℓ``.
* Cấp 3 – lặp hai mức: nếu ``Φ ∧ ℓ`` dẫn tới mâu thuẫn bằng FLP (cấp 2) thì suy ra ``¬ℓ``.

Mệnh đề 4.9 (báo cáo): mọi literal suy ra ở mỗi cấp là hệ quả logic của ``Φ`` (và các ô đã điền).
Chứng minh bằng quy nạp theo số bước, dựa trên: UP là hợp giải đơn vị; nếu ``Φ ∧ ℓ ⊢ ⊥`` bằng một
thủ tục đúng đắn thì ``Φ ⊨ ¬ℓ``.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .puzzles.base import Encoding, Puzzle
from .sat import DPLL

LEVEL_NAMES = {
    1: "lan truyền đơn vị",
    2: "thăm dò literal thất bại",
    3: "lặp hai mức",
    4: "cần tìm kiếm (đoán và quay lui)",
}


@dataclass
class Step:
    level: int
    literal: int
    text: str
    reason: str
    cell: object = None
    value: object = None


@dataclass
class Rating:
    level: int  # 1..4
    steps_per_level: dict[int, int] = field(default_factory=dict)
    solved: bool = False


class Reasoner:
    """Áp dụng các cấp suy luận trên mã hóa ``enc`` của câu đố ``puzzle``."""

    def __init__(self, puzzle: Puzzle, enc: Encoding | None = None) -> None:
        self.puzzle = puzzle
        self.enc = enc or puzzle.encode()
        self.solver = DPLL(self.enc.cnf.num_vars, self.enc.cnf.clauses)
        self.primary = self.enc.primary
        self.cell_of: dict[int, tuple[object, object]] = {}
        for cell, opts in self.enc.cell_vars.items():
            for val, var in opts:
                self.cell_of[var] = (cell, val)
        self.probes = 0

    # ---------------------------------------------------------------- tiện ích
    def describe(self, lit: int) -> str:
        return str(self.puzzle.describe_literal(self.enc, lit) or f"aux {abs(lit)} {'true' if lit > 0 else 'false'}")  # type: ignore[no-any-return]

    def _explain_clause(self, lit: int) -> str:
        ci = self.solver.reason[abs(lit)]
        if ci < 0:
            return "là dữ kiện của đề"
        clause = self.solver.clauses[ci]
        rule = self.puzzle.explain_clause(self.enc, clause, lit)
        if isinstance(rule, str) and rule:
            return rule
        others = [x for x in clause if x != lit and abs(x) in self.cell_of]
        if not others:
            return "suy ra trực tiếp từ một ràng buộc luật chơi qua biến phụ"
        shown = "; ".join(self.describe(-x) for x in others[:4])
        more = f" và {len(others) - 4} điều kiện khác" if len(others) > 4 else ""
        return f"mọi khả năng khác của ràng buộc đã bị loại ({shown}{more})"

    def assigned_primary(self) -> set[int]:
        return {lit for lit in self.solver.trail if abs(lit) in self.cell_of}

    def _closure(self, level: int) -> bool:
        """Đưa vết tới điểm bất động của cấp ``level``; False nếu mâu thuẫn."""
        while True:
            if level <= 1:
                return True
            new = self._probe_once(level)
            if new is None:
                return False
            if not new:
                return True

    def _probe_once(self, level: int) -> list[int] | None:
        """Một vòng thăm dò; trả về các literal mới suy ra (đã gán), None nếu mâu thuẫn."""
        s = self.solver
        found: list[int] = []
        for v in self.primary:
            if s.value(v) != 0:
                continue
            for lit in (v, -v):
                if s.value(lit) != 0:
                    continue
                if self._refutes(lit, level - 1):
                    found.append(-lit)
                    if not s.assume(-lit):
                        return None
        return found

    def _refutes(self, lit: int, level: int) -> bool:
        """``Φ ∧ lit`` mâu thuẫn ở cấp ``level`` (1 = UP, 2 = FLP)?"""
        s = self.solver
        self.probes += 1
        size = len(s.trail)
        ok = s.assume(lit)
        if ok and level >= 2:
            ok = self._closure(level)
        s.backtrack(size)
        return not ok

    # ---------------------------------------------------------------- API
    def start(self, assumptions: list[int] | None = None) -> bool:
        return self.solver.start(assumptions or [])

    def next_step(self, known: set[int], max_level: int = 3) -> Step | None:
        """Một bước gợi ý ở cấp thấp nhất: ưu tiên một ô được xác định giá trị (literal dương).

        Gọi sau ``start(assumptions)``. ``known`` là các literal người chơi đã có. Ở cấp ≥ 2, mỗi phép
        loại trừ suy ra được gán ngay; nếu sau đó lan truyền đơn vị xác định được một ô mới thì trả về
        ô đó kèm lý do; nếu không, trả về phép loại trừ đầu tiên.
        """
        s = self.solver
        for lit in s.trail:
            if lit > 0 and lit in self.cell_of and lit not in known:
                return self._mk(1, lit, self._explain_clause(lit))
        for level in range(2, max_level + 1):
            first: Step | None = None
            for v in self.primary:
                for lit in (v, -v):
                    if s.value(lit) != 0 or not self._refutes(lit, level - 1):
                        continue
                    why = (f"giả sử {self.describe(lit)} thì "
                           + ("lan truyền đơn vị" if level == 2 else "thăm dò literal một mức")
                           + " dẫn tới mâu thuẫn")
                    if -lit > 0:
                        return self._mk(level, -lit, why)
                    size = len(s.trail)
                    if not s.assume(-lit):  # pragma: no cover - không xảy ra khi Φ thỏa được
                        return None
                    if first is None:
                        first = self._mk(level, -lit, why)
                    for x in s.trail[size:]:
                        if x > 0 and x in self.cell_of and x not in known:
                            return self._mk(level, x, f"{self.describe(-lit)} vì {why}; khi đó "
                                            + self._explain_clause(x))
            if first is not None:
                return first
        return None

    def _mk(self, level: int, lit: int, reason: str) -> Step:
        cell, val = self.cell_of.get(abs(lit), (None, None))
        return Step(level, lit, self.describe(lit), reason, cell, val if lit > 0 else None)

    def rate(self, max_level: int = 3) -> Rating:
        """Cấp suy luận nhỏ nhất đủ để xác định mọi biến chính."""
        rating = Rating(level=4)
        if not self.start():
            return rating
        s = self.solver
        units = {lit for lit in s.units if abs(lit) in self.cell_of}
        for level in range(1, max_level + 1):
            before = len(units) if level == 1 else len(s.trail)
            if not self._closure(level):
                return rating
            rating.steps_per_level[level] = len(s.trail) - before
            if all(s.value(v) != 0 for v in self.primary):
                rating.level = level
                rating.solved = True
                return rating
        return rating


def rate(puzzle: Puzzle, max_level: int = 3) -> Rating:
    return Reasoner(puzzle).rate(max_level)
