"""Quay lui với heuristic MRV (minimum remaining values) cho Sudoku ``N × N`` (T3, mục 3.7 giáo trình).

Trạng thái lưu bằng mặt nạ bit: ``rows[r]``, ``cols[c]``, ``boxes[b]`` là tập chữ số đã dùng. Tập ứng
viên của ô trống là ``ALL & ~(rows[r] | cols[c] | boxes[b])``. Ở mỗi nút chọn ô trống có ít ứng viên
nhất (MRV); nếu có ô 0 ứng viên thì cắt tỉa ngay. Số nút duyệt = số lần gọi đệ quy.

Biến thể ``hidden=True`` thêm quy tắc "chữ số duy nhất" (hidden single) trong mỗi đơn vị trước khi
rẽ nhánh; đây là vòng tối ưu R8 được đo trước/sau trong ``bench/profile_solvers.py``.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from math import isqrt

POP = [bin(i).count("1") for i in range(1 << 9)]


class MRVSolver:
    def __init__(self, grid: Sequence[Sequence[int]], hidden: bool = False) -> None:
        N = len(grid)
        n = isqrt(N)
        self.N, self.n = N, n
        self.all = (1 << N) - 1
        self.cells = [grid[r][c] for r in range(N) for c in range(N)]
        self.rows = [0] * N
        self.cols = [0] * N
        self.boxes = [0] * N
        self.box_of = [(i // N // n) * n + (i % N) // n for i in range(N * N)]
        self.hidden = hidden
        self.nodes = 0
        self.valid = True
        for i, v in enumerate(self.cells):
            if v:
                bit = 1 << (v - 1)
                r, c, b = i // N, i % N, self.box_of[i]
                if (self.rows[r] | self.cols[c] | self.boxes[b]) & bit:
                    self.valid = False
                self.rows[r] |= bit
                self.cols[c] |= bit
                self.boxes[b] |= bit
        self.units = [
            [r * N + c for c in range(N)] for r in range(N)
        ] + [[r * N + c for r in range(N)] for c in range(N)] + [
            [(br * n + i) * N + bc * n + j for i in range(n) for j in range(n)]
            for br in range(n) for bc in range(n)
        ]

    def _place(self, i: int, v: int) -> None:
        bit = 1 << (v - 1)
        N = self.N
        self.cells[i] = v
        self.rows[i // N] |= bit
        self.cols[i % N] |= bit
        self.boxes[self.box_of[i]] |= bit

    def _remove(self, i: int) -> None:
        v = self.cells[i]
        bit = ~(1 << (v - 1))
        N = self.N
        self.cells[i] = 0
        self.rows[i // N] &= bit
        self.cols[i % N] &= bit
        self.boxes[self.box_of[i]] &= bit

    def cand(self, i: int) -> int:
        N = self.N
        return self.all & ~(self.rows[i // N] | self.cols[i % N] | self.boxes[self.box_of[i]])

    def _hidden_singles(self) -> list[int] | None:
        """Đặt các chữ số duy nhất trong đơn vị cho tới điểm bất động; None nếu mâu thuẫn."""
        placed: list[int] = []
        changed = True
        while changed:
            changed = False
            for unit in self.units:
                once = twice = 0
                for i in unit:
                    if not self.cells[i]:
                        m = self.cand(i)
                        twice |= once & m
                        once |= m
                used = 0
                for i in unit:
                    if self.cells[i]:
                        used |= 1 << (self.cells[i] - 1)
                if (once | used) != self.all:
                    for i in placed:
                        self._remove(i)
                    return None
                singles = once & ~twice
                if not singles:
                    continue
                for i in unit:
                    if not self.cells[i]:
                        m = self.cand(i) & singles
                        if m:
                            if m & (m - 1):
                                for j in placed:
                                    self._remove(j)
                                return None
                            self._place(i, m.bit_length())
                            placed.append(i)
                            changed = True
        return placed

    def solve(self, limit: int = 1, rng: random.Random | None = None) -> list[list[list[int]]]:
        sols: list[list[list[int]]] = []
        if not self.valid:
            return sols
        N = self.N

        def rec() -> bool:
            self.nodes += 1
            placed: list[int] = []
            if self.hidden:
                hs = self._hidden_singles()
                if hs is None:
                    return False
                placed = hs
            best, best_cnt, best_m = -1, N + 1, 0
            for i, v in enumerate(self.cells):
                if v == 0:
                    m = self.cand(i)
                    cnt = POP[m] if m < 512 else bin(m).count("1")
                    if cnt < best_cnt:
                        best, best_cnt, best_m = i, cnt, m
                        if cnt <= 1:
                            break
            if best < 0:
                sols.append([self.cells[r * N : (r + 1) * N] for r in range(N)])
                stop = len(sols) >= limit > 0
            elif best_cnt == 0:
                stop = False
            else:
                digits = [d + 1 for d in range(N) if best_m >> d & 1]
                if rng is not None:
                    rng.shuffle(digits)
                stop = False
                for d in digits:
                    self._place(best, d)
                    if rec():
                        stop = True
                    self._remove(best)
                    if stop:
                        break
            for i in reversed(placed):
                self._remove(i)
            return stop

        rec()
        return sols


def solve_sudoku_mrv(grid: Sequence[Sequence[int]], limit: int = 1, hidden: bool = False,
                     rng: random.Random | None = None) -> tuple[list[list[list[int]]], int]:
    s = MRVSolver(grid, hidden=hidden)
    sols = s.solve(limit, rng)
    return sols, s.nodes
