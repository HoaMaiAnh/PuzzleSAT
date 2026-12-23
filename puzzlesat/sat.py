"""Bộ giải DPLL tự cài đặt (T3) với lan truyền đơn vị bằng hai literal canh (two watched literals).

Thủ tục DPLL (Davis–Putnam–Logemann–Loveland, 1962): lặp lại lan truyền đơn vị; nếu xung đột thì
quay lui theo thứ tự thời gian (chronological backtracking) tới quyết định gần nhất chưa thử nhánh
còn lại; nếu chưa gán hết thì chọn một biến theo heuristic và rẽ nhánh. Không học mệnh đề (không
phải CDCL), đúng như yêu cầu "DPLL trên CNF" của đề tài.

Heuristic chọn biến: số lần xuất hiện trong các mệnh đề ngắn nhất còn mở (MOMS rút gọn) được xấp
xỉ bằng điểm tĩnh "Jeroslow–Wang" tính một lần; với các CNF của câu đố, điểm này ưu tiên đúng
các biến ô thay vì biến phụ.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field


@dataclass
class SatStats:
    decisions: int = 0
    propagations: int = 0
    conflicts: int = 0


@dataclass
class SatResult:
    sat: bool
    model: dict[int, bool] = field(default_factory=dict)
    stats: SatStats = field(default_factory=SatStats)

    def true_vars(self) -> set[int]:
        return {v for v, b in self.model.items() if b}


class DPLL:
    """Bộ giải DPLL. Dùng: ``DPLL(n, clauses).solve(assumptions)``."""

    def __init__(self, num_vars: int, clauses: Iterable[Sequence[int]]) -> None:
        self.n = num_vars
        # giá trị: 0 chưa gán, 1 đúng, -1 sai (theo biến)
        self.val = [0] * (num_vars + 1)
        self.clauses: list[list[int]] = []
        self.watches: dict[int, list[int]] = {}
        self.units: list[int] = []
        self.empty = False
        score = [0.0] * (num_vars + 1)
        for c in clauses:
            cl = list(dict.fromkeys(c))  # bỏ literal lặp
            if any(-lit in cl for lit in cl):
                continue  # mệnh đề hằng đúng
            if not cl:
                self.empty = True
                continue
            for lit in cl:
                if abs(lit) > num_vars:
                    raise ValueError(f"biến {abs(lit)} vượt quá {num_vars}")
                score[abs(lit)] += 2.0 ** -len(cl)
            if len(cl) == 1:
                self.units.append(cl[0])
                continue
            idx = len(self.clauses)
            self.clauses.append(cl)
            self.watches.setdefault(cl[0], []).append(idx)
            self.watches.setdefault(cl[1], []).append(idx)
        self.order = sorted(range(1, num_vars + 1), key=lambda v: -score[v])
        self.trail: list[int] = []
        self.reason: list[int] = [-1] * (num_vars + 1)  # chỉ số mệnh đề đã ép biến (-1: quyết định/đơn vị)
        self.stats = SatStats()

    # ------------------------------------------------------------------ lõi
    def _value(self, lit: int) -> int:
        v = self.val[abs(lit)]
        return v if lit > 0 else -v

    def _assign(self, lit: int) -> None:
        self.val[abs(lit)] = 1 if lit > 0 else -1
        self.trail.append(lit)

    def _propagate(self, start: int) -> bool:
        """Lan truyền đơn vị từ vị trí ``start`` của vết; trả về False nếu xung đột."""
        val = self.val
        clauses = self.clauses
        watches = self.watches
        i = start
        while i < len(self.trail):
            false_lit = -self.trail[i]
            i += 1
            wl = watches.get(false_lit)
            if not wl:
                continue
            j = 0
            while j < len(wl):
                ci = wl[j]
                c = clauses[ci]
                if c[0] == false_lit:
                    c[0], c[1] = c[1], c[0]
                other = c[0]
                ov = val[abs(other)]
                if (ov if other > 0 else -ov) == 1:
                    j += 1
                    continue
                found = False
                for k in range(2, len(c)):
                    lk = c[k]
                    vk = val[abs(lk)]
                    if (vk if lk > 0 else -vk) != -1:
                        c[1], c[k] = lk, c[1]
                        watches.setdefault(lk, []).append(ci)
                        wl[j] = wl[-1]
                        wl.pop()
                        found = True
                        break
                if found:
                    continue
                if (ov if other > 0 else -ov) == -1:
                    self.stats.conflicts += 1
                    return False
                self.stats.propagations += 1
                self.reason[abs(other)] = ci
                self._assign(other)
                j += 1
        return True

    def _undo(self, size: int) -> None:
        while len(self.trail) > size:
            v = abs(self.trail.pop())
            self.val[v] = 0
            self.reason[v] = -1

    # ------------------------------------------------- giao diện cho các cấp suy luận (T5)
    def start(self, assumptions: Sequence[int] = ()) -> bool:
        """Xóa vết, gán mệnh đề đơn vị và giả thiết rồi lan truyền; False nếu mâu thuẫn."""
        self._undo(0)
        if self.empty:
            return False
        for lit in [*self.units, *assumptions]:
            v = self._value(lit)
            if v == -1:
                return False
            if v == 0:
                self._assign(lit)
        return self._propagate(0)

    def assume(self, lit: int) -> bool:
        """Gán thêm ``lit`` và lan truyền; False nếu mâu thuẫn (vết vẫn giữ để ``backtrack``)."""
        v = self._value(lit)
        if v == 1:
            return True
        if v == -1:
            return False
        self._assign(lit)
        return self._propagate(len(self.trail) - 1)

    def backtrack(self, size: int) -> None:
        self._undo(size)

    def value(self, lit: int) -> int:
        return self._value(lit)

    def solve(self, assumptions: Sequence[int] = ()) -> SatResult:
        self.stats = SatStats()
        self._undo(0)
        if self.empty:
            return SatResult(False, stats=self.stats)
        for lit in [*self.units, *assumptions]:
            v = self._value(lit)
            if v == -1:
                return SatResult(False, stats=self.stats)
            if v == 0:
                self._assign(lit)
        if not self._propagate(0):
            return SatResult(False, stats=self.stats)
        # ngăn xếp quyết định: (độ dài vết trước quyết định, literal đã chọn, đã thử nhánh kia chưa)
        stack: list[tuple[int, int, bool]] = []
        pos = 0  # con trỏ trong self.order
        order = self.order
        val = self.val
        while True:
            while pos < len(order) and val[order[pos]] != 0:
                pos += 1
            if pos == len(order):
                model = {v: val[v] == 1 for v in range(1, self.n + 1)}
                return SatResult(True, model, self.stats)
            lit = -order[pos]  # thử giá trị sai trước: với one-hot, phần lớn biến ô là sai
            self.stats.decisions += 1
            stack.append((len(self.trail), lit, False))
            self._assign(lit)
            ok = self._propagate(len(self.trail) - 1)
            while not ok:
                # quay lui tới quyết định gần nhất còn nhánh chưa thử
                while stack and stack[-1][2]:
                    stack.pop()
                if not stack:
                    self._undo(0)
                    return SatResult(False, stats=self.stats)
                size, dlit, _ = stack.pop()
                self._undo(size)
                pos = 0
                stack.append((size, -dlit, True))
                self._assign(-dlit)
                ok = self._propagate(len(self.trail) - 1)


def solve(num_vars: int, clauses: Iterable[Sequence[int]], assumptions: Sequence[int] = ()) -> SatResult:
    return DPLL(num_vars, clauses).solve(assumptions)


def brute_force_models(num_vars: int, clauses: Sequence[Sequence[int]]) -> list[dict[int, bool]]:
    """Liệt kê mọi mô hình bằng vét cạn ``2^n`` (chỉ dùng cho kiểm thử, ``n ≤ 20``)."""
    if num_vars > 20:
        raise ValueError("vét cạn chỉ cho n ≤ 20")
    out = []
    for mask in range(1 << num_vars):
        a = {v: bool(mask >> (v - 1) & 1) for v in range(1, num_vars + 1)}
        if all(any(a[abs(lit)] == (lit > 0) for lit in c) for c in clauses):
            out.append(a)
    return out
