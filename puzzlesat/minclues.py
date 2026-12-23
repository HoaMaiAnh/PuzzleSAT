"""Tìm câu đố ít gợi ý cho một lưới Sudoku đầy đủ (F5, T6).

Định nghĩa: với lưới đầy đủ ``G``, tập ô ``U`` là *tập không thể tránh* nếu tồn tại lưới hợp lệ
``G' ≠ G`` trùng ``G`` ngoài ``U`` (tức ``G`` và ``G'`` chỉ khác nhau trên ``U``).

Định lý T6: tập gợi ý ``S`` (giá trị lấy từ ``G``) xác định duy nhất ``G`` ⇔ ``S`` giao mọi tập
không thể tránh của ``G``. Hệ quả dùng trong thuật toán: nếu ``S`` chưa xác định duy nhất và ``G'`` là
lời giải khác thì ``D = {ô : G'_ô ≠ G_ô}`` là tập không thể tránh rời ``S``.

Thuật toán (theo McGuire, Tugemann, Civario 2014, dạng "tập chạm có cắt tỉa" + sinh tập lười):

1. Gieo một họ tập không thể tránh ban đầu: với mỗi cặp/bộ ba chữ số, xóa mọi ô mang các chữ số đó
   và liệt kê mọi cách điền lại (dancing links); mỗi cách điền khác ``G`` cho một tập; giữ các tập
   tối tiểu.
2. Liệt kê tập chạm cỡ ``≤ k`` bằng tìm kiếm theo chiều sâu: chọn tập chưa bị chạm nhỏ nhất, rẽ
   nhánh theo từng ô của nó (ô đã thử ở nhánh trước bị cấm ở nhánh sau để không lặp); cắt tỉa khi
   ``|S| + LB > k`` với ``LB`` = số tập đôi một rời nhau chưa bị chạm (tìm tham lam).
3. Khi mọi tập đã biết đều bị chạm, kiểm tra duy nhất; nếu chưa duy nhất, thêm tập mới ``D`` và tiếp
   tục từ chính nút đó.

Mọi tập là mặt nạ bit 81 bit (số nguyên Python).
"""

from __future__ import annotations

import random
import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from itertools import combinations

from . import native
from .backtrack import solve_sudoku_mrv
from .dlx import solve_sudoku_dlx


@dataclass
class MinCluesResult:
    puzzle: list[list[int]] | None
    clues: int
    k: int
    found: bool
    exhausted: bool  # đã duyệt hết không gian cỡ ≤ k (nếu không tìm thấy thì chứng minh không tồn tại)
    nodes: int = 0
    checks: int = 0
    unavoidable: int = 0
    seconds: float = 0.0
    history: list[tuple[int, float]] = field(default_factory=list)


def _mask(cells: Sequence[tuple[int, int]], N: int) -> int:
    m = 0
    for r, c in cells:
        m |= 1 << (r * N + c)
    return m


def _cells(mask: int) -> list[int]:
    out = []
    while mask:
        low = mask & -mask
        out.append(low.bit_length() - 1)
        mask ^= low
    return out


def minimal_sets(sets: Sequence[int]) -> list[int]:
    """Giữ các tập tối tiểu theo bao hàm (bỏ tập chứa một tập khác), sắp theo cỡ tăng."""
    out: list[int] = []
    for s in sorted(set(sets), key=lambda x: (x.bit_count(), x)):
        if not any(t & s == t for t in out):
            out.append(s)
    return out


def seed_unavoidable(grid: list[list[int]], max_digits: int = 3, per_mask_limit: int = 2000) -> list[int]:
    """Bước 1: tập không thể tránh từ các "lưới con" theo cặp và bộ ba chữ số."""
    N = len(grid)
    found: list[int] = []
    for size in range(2, max_digits + 1):
        for digits in combinations(range(1, N + 1), size):
            ds = set(digits)
            holes = [[0 if grid[r][c] in ds else grid[r][c] for c in range(N)] for r in range(N)]
            sols, _ = solve_sudoku_dlx(holes, limit=per_mask_limit)
            for s in sols:
                diff = [(r, c) for r in range(N) for c in range(N) if s[r][c] != grid[r][c]]
                if diff:
                    found.append(_mask(diff, N))
    return minimal_sets(found)


class HittingSearch:
    def __init__(self, grid: list[list[int]], sets: list[int], k: int, deadline: float) -> None:
        self.grid = grid
        self.N = len(grid)
        self.sets = list(sets)
        self.k = k
        self.deadline = deadline
        self.nodes = 0
        self.checks = 0
        self.result: int | None = None
        self.timed_out = False

    def lower_bound(self, unhit: list[int]) -> int:
        """Số tập đôi một rời nhau (tham lam theo cỡ tăng) – cận dưới số ô còn cần thêm."""
        used = 0
        lb = 0
        for s in unhit:
            if not s & used:
                used |= s
                lb += 1
        return lb

    def check(self, chosen: int) -> int | None:
        """None nếu ``chosen`` xác định duy nhất G; ngược lại trả về tập không thể tránh mới."""
        self.checks += 1
        N = self.N
        g = [[self.grid[r][c] if chosen >> (r * N + c) & 1 else 0 for c in range(N)] for r in range(N)]
        sols, _ = solve_sudoku_mrv(g, 2, hidden=True)
        for s in sols:
            if s != self.grid:
                return _mask([(r, c) for r in range(N) for c in range(N) if s[r][c] != self.grid[r][c]], N)
        return None

    def run(self) -> None:
        self._rec(0, 0, 0)

    def _rec(self, chosen: int, forbidden: int, depth: int) -> bool:
        self.nodes += 1
        if self.nodes & 1023 == 0 and time.perf_counter() > self.deadline:
            self.timed_out = True
            return True
        while True:
            unhit = [s for s in self.sets if not s & chosen]
            if not unhit:
                new = self.check(chosen)
                if new is None:
                    self.result = chosen
                    return True
                self.sets.append(new)
                self.sets.sort(key=int.bit_count)
                continue
            break
        remaining = self.k - depth
        if remaining <= 0:
            return False
        avail = [s & ~forbidden for s in unhit]
        if any(a == 0 for a in avail):
            return False
        avail.sort(key=int.bit_count)
        if self.lower_bound(avail) > remaining:
            return False
        branch = avail[0]
        forb = forbidden
        for cell in _cells(branch):
            bit = 1 << cell
            if self._rec(chosen | bit, forb, depth + 1):
                return True
            forb |= bit
        return False


def find_puzzle_with_k_clues(grid: list[list[int]], k: int, time_limit: float = 60.0,
                             seeds: list[int] | None = None, use_native: bool = True) -> MinCluesResult:
    """Tìm câu đố cỡ ≤ ``k`` cho lưới ``grid``. Dùng bản C (``native``) nếu có và lưới 9×9."""
    t0 = time.perf_counter()
    sets = seeds if seeds is not None else seed_unavoidable(grid)
    N = len(grid)
    if use_native and N == 9 and native.available():
        ret, mask, st = native.hitting_search(grid, k, sets[:4096], time_limit)
        found = ret == 1
        puzzle = [[grid[r][c] if mask >> (r * N + c) & 1 else 0 for c in range(N)] for r in range(N)] if found else None
        return MinCluesResult(puzzle, mask.bit_count() if found else 0, k, found, exhausted=ret in (0, 1),
                              nodes=st[0], checks=st[1], unavoidable=st[2],
                              seconds=time.perf_counter() - t0)
    hs = HittingSearch(grid, sets, k, t0 + time_limit)
    hs.run()
    N = len(grid)
    puzzle = None
    if hs.result is not None:
        puzzle = [[grid[r][c] if hs.result >> (r * N + c) & 1 else 0 for c in range(N)] for r in range(N)]
    return MinCluesResult(
        puzzle, hs.result.bit_count() if hs.result is not None else 0, k, hs.result is not None,
        exhausted=not hs.timed_out, nodes=hs.nodes, checks=hs.checks, unavoidable=len(hs.sets),
        seconds=time.perf_counter() - t0,
    )


def fewest_clues(grid: list[list[int]], time_limit: float = 60.0, start_k: int | None = None,
                 seed: int = 0, use_native: bool = True) -> MinCluesResult:
    """F5: giảm dần ``k`` từ một câu đố tối tiểu theo bao hàm tới khi hết giờ hoặc chứng minh tối ưu.

    Nếu ở cỡ ``k - 1`` tìm kiếm duyệt hết mà không thấy thì câu đố cỡ ``k`` là ít gợi ý nhất (đã
    chứng nhận theo T6).
    """
    from .generate import minimize_sudoku

    t0 = time.perf_counter()
    rng = random.Random(seed)
    puzzle, _ = minimize_sudoku(grid, rng)
    best = MinCluesResult(puzzle, sum(1 for row in puzzle for v in row if v), 0, True, False)
    best.history.append((best.clues, 0.0))
    seeds = seed_unavoidable(grid)
    k = (start_k if start_k is not None else best.clues) - 1
    nodes = checks = 0
    while k >= 1:
        left = time_limit - (time.perf_counter() - t0)
        if left <= 0:
            break
        r = find_puzzle_with_k_clues(grid, k, left, seeds, use_native)
        nodes += r.nodes
        checks += r.checks
        if r.found:
            assert r.puzzle is not None
            best.puzzle, best.clues = r.puzzle, r.clues
            best.history.append((r.clues, time.perf_counter() - t0))
            k = r.clues - 1
            continue
        if r.exhausted:
            best.exhausted = True  # không có câu đố cỡ ≤ k: best là tối ưu
        break
    best.k = best.clues
    best.nodes, best.checks = nodes, checks
    best.unavoidable = len(seeds)
    best.seconds = time.perf_counter() - t0
    return best
