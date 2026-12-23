"""Sinh câu đố có lời giải duy nhất (F5, T4).

Thuật toán 4.4 (Sudoku): sinh lưới đầy đủ ngẫu nhiên ``G`` (quay lui MRV với thứ tự chữ số ngẫu
nhiên), rồi duyệt các ô theo một hoán vị ngẫu nhiên; với mỗi ô thử xóa gợi ý và giữ lại phép xóa nếu
câu đố còn lời giải duy nhất (và, nếu có, cấp suy luận không vượt ``max_level``).

Định lý T4: thuật toán dừng sau đúng ``N²`` lần thử; câu đố trả về có lời giải duy nhất ``G`` và tối
tiểu theo bao hàm (bỏ bất kỳ gợi ý nào cũng mất tính duy nhất). Ý chính của chứng minh: tính "nhiều
lời giải" đơn điệu theo phép bỏ gợi ý, nên gợi ý đã bị từ chối xóa ở bước ``t`` vẫn cần thiết ở cuối.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any

from .backtrack import solve_sudoku_mrv
from .inference import rate
from .puzzles import Nonogram, StarBattle, Sudoku
from .solve import diff_cells, solve


@dataclass
class Generated:
    puzzle: Any
    solution: Any
    level: int
    attempts: int = 1
    removed_order: list[tuple[int, int]] = field(default_factory=list)


def random_full_grid(n: int = 3, rng: random.Random | None = None) -> list[list[int]]:
    rng = rng or random.Random(0)
    N = n * n
    sols, _ = solve_sudoku_mrv([[0] * N for _ in range(N)], 1, hidden=True, rng=rng)
    return sols[0]


def is_unique_sudoku(grid: list[list[int]]) -> bool:
    sols, _ = solve_sudoku_mrv(grid, 2, hidden=True)
    return len(sols) == 1


def minimize_sudoku(full: list[list[int]], rng: random.Random, max_level: int | None = None,
                    start: list[list[int]] | None = None) -> tuple[list[list[int]], list[tuple[int, int]]]:
    """Xóa dần gợi ý khi còn duy nhất. Trả về (câu đố tối tiểu theo bao hàm, các ô đã xóa)."""
    N = len(full)
    puzzle = [row[:] for row in (start or full)]
    cells = [(r, c) for r in range(N) for c in range(N) if puzzle[r][c]]
    rng.shuffle(cells)
    removed = []
    for r, c in cells:
        keep = puzzle[r][c]
        puzzle[r][c] = 0
        ok = is_unique_sudoku(puzzle)
        if ok and max_level is not None and max_level < 4:
            ok = rate(Sudoku(puzzle), max_level).level <= max_level
        if ok:
            removed.append((r, c))
        else:
            puzzle[r][c] = keep
    return puzzle, removed


def generate_sudoku(n: int = 3, level: int | None = None, seed: int = 0, tries: int = 30) -> Generated:
    """Sinh Sudoku. ``level`` ∈ {1, 2, 3, 4}: cấp suy luận mục tiêu (None = không ràng buộc)."""
    rng = random.Random(seed)
    best: Generated | None = None
    for attempt in range(1, tries + 1):
        full = random_full_grid(n, rng)
        # cấp 1–2: ràng buộc ngay khi xóa; cấp 3–4 hiếm, chỉ lọc sau khi đã tối tiểu
        cap = level if level is not None and level <= 2 else None
        puzzle, removed = minimize_sudoku(full, rng, max_level=cap)
        lv = rate(Sudoku(puzzle)).level
        g = Generated(Sudoku(puzzle), full, lv, attempt, removed)
        if level is None or lv == level:
            return g
        if best is None or abs(lv - level) < abs(best.level - level):
            best = g
    assert best is not None
    return best


# --------------------------------------------------------------------- Nonogram


def generate_nonogram(h: int = 10, w: int = 10, density: float = 0.55, seed: int = 0,
                      max_steps: int = 200) -> Generated:
    """Ảnh ngẫu nhiên; khi chưa duy nhất thì lật một ô nằm trong vùng hai lời giải khác nhau."""
    rng = random.Random(seed)
    img = [[1 if rng.random() < density else 0 for _ in range(w)] for _ in range(h)]
    for step in range(1, max_steps + 1):
        p = Nonogram.from_image(img)
        rep = solve(p)
        if rep.status == "unique":
            return Generated(p, rep.solutions[0], rate(p).level, step)
        r, c = rng.choice(diff_cells(rep.solutions[0], rep.solutions[1]))
        img[r][c] ^= 1
    raise RuntimeError("không sinh được Nonogram duy nhất")  # pragma: no cover


# --------------------------------------------------------------------- Star Battle


def _random_stars(n: int, rng: random.Random) -> list[tuple[int, int]] | None:
    """Đặt 1 sao mỗi hàng/cột, không kề nhau (hoán vị với |p(i) - p(i+1)| ≥ 2)."""
    perm: list[int] = []

    def rec() -> bool:
        if len(perm) == n:
            return True
        opts = [c for c in range(n) if c not in perm and (not perm or abs(c - perm[-1]) >= 2)]
        rng.shuffle(opts)
        for c in opts:
            perm.append(c)
            if rec():
                return True
            perm.pop()
        return False

    return [(r, perm[r]) for r in range(n)] if rec() else None


def generate_starbattle(n: int = 6, seed: int = 0, restarts: int = 200) -> Generated:
    """Star Battle 1 sao. Đặt lời giải ``S`` ngẫu nhiên, mọc vùng ngẫu nhiên từ mỗi sao, rồi leo đồi:
    khi còn lời giải thứ hai ``S'``, chuyển một ô có sao của ``S'`` (không có sao của ``S``) sang vùng
    láng giềng. ``S`` vẫn là lời giải, còn ``S'`` bị loại vì vùng nhận thêm có hai sao của ``S'``."""
    if n < 4:
        raise ValueError("Star Battle 1 sao cần n ≥ 4")
    rng = random.Random(seed)
    for attempt in range(1, restarts + 1):
        g = _starbattle_attempt(n, rng)
        if g is not None:
            g.attempts = attempt
            return g
    raise RuntimeError("không sinh được Star Battle duy nhất")  # pragma: no cover


def _starbattle_attempt(n: int, rng: random.Random, max_steps: int = 4 * 64) -> Generated | None:
    stars = _random_stars(n, rng)
    assert stars is not None
    region = [[-1] * n for _ in range(n)]
    frontier = []
    for i, (r, c) in enumerate(stars):
        region[r][c] = i
        frontier.append((r, c))
    while frontier:
        r, c = frontier.pop(rng.randrange(len(frontier)))
        nb = [(r + dr, c + dc) for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1))
              if 0 <= r + dr < n and 0 <= c + dc < n and region[r + dr][c + dc] < 0]
        if nb:
            rr, cc = rng.choice(nb)
            region[rr][cc] = region[r][c]
            frontier.append((rr, cc))
            frontier.append((r, c))
    labels = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    star_set = set(stars)

    def build(reg: list[list[int]]) -> StarBattle:
        return StarBattle(["".join(labels[x] for x in row) for row in reg], 1)

    p = build(region)
    for step in range(1, max_steps + 1):
        rep = solve(p)
        if rep.status == "unique":
            return Generated(p, rep.solutions[0], rate(p).level, step)
        other = rep.solutions[1] if rep.solutions[0] == [[int((r, c) in star_set) for c in range(n)]
                                                         for r in range(n)] else rep.solutions[0]
        cand = [(r, c) for r in range(n) for c in range(n) if other[r][c] and (r, c) not in star_set]
        rng.shuffle(cand)
        moved = False
        for r, c in cand:
            nbs = [(r + dr, c + dc) for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1))
                   if 0 <= r + dr < n and 0 <= c + dc < n and region[r + dr][c + dc] != region[r][c]]
            rng.shuffle(nbs)
            for rr, cc in nbs:
                old = region[r][c]
                region[r][c] = region[rr][cc]
                try:
                    p = build(region)
                    moved = True
                    break
                except ValueError:
                    region[r][c] = old
            if moved:
                break
        if not moved:  # mọi phép chuyển đều làm vùng mất liên thông: bắt đầu lại
            return None
    return None  # pragma: no cover
