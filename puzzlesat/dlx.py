"""Thuật toán X với dancing links (Knuth 2000) cho bài toán phủ chính xác (T3).

Cấu trúc: danh sách liên kết đôi vòng theo cả hàng và cột, cài bằng các mảng song song
``L, R, U, D, C`` (chỉ số nút) để tránh chi phí đối tượng Python. Nút 0 là gốc; nút ``1..m`` là
đầu cột; ``S[j]`` là số nút còn lại trong cột ``j``.

Thao tác gỡ một nút ``x`` khỏi danh sách: ``L[R[x]] = L[x]; R[L[x]] = R[x]``. Khôi phục:
``L[R[x]] = x; R[L[x]] = x``. Bổ đề "dancing links" (báo cáo, Mệnh đề 4.6): nếu khôi phục theo thứ tự
ngược đúng với thứ tự gỡ thì cấu trúc trở về đúng trạng thái trước. ``snapshot`` dùng để kiểm thử
tính chất này.
"""

from __future__ import annotations

import random
from collections.abc import Hashable, Iterator, Sequence


class DLX:
    def __init__(self, num_columns: int, rows: Sequence[Sequence[int]], names: Sequence[Hashable] | None = None,
                 secondary: int = 0) -> None:
        """``num_columns`` cột (``0..m-1``), trong đó ``secondary`` cột cuối là cột phụ (phủ nhiều nhất một
        lần). Mỗi hàng là danh sách chỉ số cột."""
        m = num_columns
        primary = m - secondary
        size = m + 1
        self.L = [0] * size
        self.R = [0] * size
        for j in range(size):
            self.L[j] = j - 1
            self.R[j] = j + 1
        # vòng chỉ gồm gốc và cột chính; cột phụ tự trỏ về chính nó
        self.L[0] = primary
        self.R[primary] = 0
        for j in range(primary + 1, size):
            self.L[j] = j
            self.R[j] = j
        self.U = list(range(size))
        self.D = list(range(size))
        self.C = list(range(size))
        self.S = [0] * size
        self.row_of: list[int] = [-1] * size
        self.names = list(names) if names is not None else None
        self.nodes = 0
        for ri, row in enumerate(rows):
            first = -1
            for col in row:
                j = col + 1
                x = len(self.C)
                self.C.append(j)
                self.row_of.append(ri)
                self.U.append(self.U[j])
                self.D.append(j)
                self.D[self.U[j]] = x
                self.U[j] = x
                self.S[j] += 1
                if first < 0:
                    first = x
                    self.L.append(x)
                    self.R.append(x)
                else:
                    self.L.append(self.L[first])
                    self.R.append(first)
                    self.R[self.L[first]] = x
                    self.L[first] = x
        self.rows = [list(r) for r in rows]
        self.solution: list[int] = []

    # -------------------------------------------------------------- gỡ / khôi phục
    def cover(self, j: int) -> None:
        L, R, U, D, C, S = self.L, self.R, self.U, self.D, self.C, self.S
        L[R[j]] = L[j]
        R[L[j]] = R[j]
        i = D[j]
        while i != j:
            k = R[i]
            while k != i:
                U[D[k]] = U[k]
                D[U[k]] = D[k]
                S[C[k]] -= 1
                k = R[k]
            i = D[i]

    def uncover(self, j: int) -> None:
        L, R, U, D, C, S = self.L, self.R, self.U, self.D, self.C, self.S
        i = U[j]
        while i != j:
            k = L[i]
            while k != i:
                S[C[k]] += 1
                U[D[k]] = k
                D[U[k]] = k
                k = L[k]
            i = U[i]
        L[R[j]] = j
        R[L[j]] = j

    def snapshot(self) -> tuple[tuple[int, ...], ...]:
        return tuple(map(tuple, (self.L, self.R, self.U, self.D, self.S)))

    def select(self, row: int) -> None:
        """Chọn trước một hàng (ô đã cho): phủ mọi cột của nó."""
        for col in self.rows[row]:
            j = col + 1
            if self.L[self.R[j]] != j:  # cột đã bị phủ
                raise ValueError("hàng chọn trước xung đột")
            self.cover(j)
        self.solution.append(row)

    def _choose(self, rng: random.Random | None) -> int:
        R, S = self.R, self.S
        best, best_s = 0, 1 << 30
        j = R[0]
        ties: list[int] = []
        while j != 0:
            if S[j] < best_s:
                best, best_s = j, S[j]
                ties = [j]
                if best_s <= 1 and rng is None:
                    break
            elif S[j] == best_s and rng is not None:
                ties.append(j)
            j = R[j]
        if rng is not None and ties:
            return rng.choice(ties)
        return best

    def search(self, limit: int = 0, rng: random.Random | None = None) -> Iterator[list[int]]:
        """Liệt kê các phủ chính xác (danh sách chỉ số hàng); dừng sau ``limit`` lời giải nếu > 0."""
        found = 0
        sol = self.solution
        D, R, C = self.D, self.R, self.C
        row_of = self.row_of

        def rec() -> Iterator[list[int]]:
            nonlocal found
            self.nodes += 1
            if R[0] == 0:
                found += 1
                yield list(sol)
                return
            c = self._choose(rng)
            if self.S[c] == 0:
                return
            self.cover(c)
            rs = []
            r = D[c]
            while r != c:
                rs.append(r)
                r = D[r]
            if rng is not None:
                rng.shuffle(rs)
            for r in rs:
                sol.append(row_of[r])
                j = R[r]
                while j != r:
                    self.cover(C[j])
                    j = R[j]
                yield from rec()
                j = self.L[r]
                while j != r:
                    self.uncover(C[j])
                    j = self.L[j]
                sol.pop()
                if limit and found >= limit:
                    break
            self.uncover(c)

        yield from rec()


# ------------------------------------------------------------------ Sudoku dưới dạng phủ chính xác


def sudoku_exact_cover(grid: Sequence[Sequence[int]]) -> tuple[DLX, list[tuple[int, int, int]]]:
    """Ma trận phủ chính xác ``4N²`` cột cho Sudoku ``N × N``; hàng ``(r, c, d)``."""
    N = len(grid)
    n = int(round(N ** 0.5))
    rows, meta = [], []
    for r in range(N):
        for c in range(N):
            b = (r // n) * n + c // n
            for d in range(N):
                rows.append([r * N + c, N * N + r * N + d, 2 * N * N + c * N + d, 3 * N * N + b * N + d])
                meta.append((r, c, d + 1))
    dlx = DLX(4 * N * N, rows)
    for r in range(N):
        for c in range(N):
            if grid[r][c]:
                dlx.select((r * N + c) * N + grid[r][c] - 1)
    return dlx, meta


def solve_sudoku_dlx(grid: Sequence[Sequence[int]], limit: int = 1,
                     rng: random.Random | None = None) -> tuple[list[list[list[int]]], int]:
    """Trả về (danh sách lời giải, số nút duyệt). Ném ``ValueError`` nếu gợi ý tự mâu thuẫn."""
    N = len(grid)
    dlx, meta = sudoku_exact_cover(grid)
    sols = []
    for s in dlx.search(limit=limit, rng=rng):
        g = [[0] * N for _ in range(N)]
        for ri in s:
            r, c, d = meta[ri]
            g[r][c] = d
        sols.append(g)
    return sols, dlx.nodes
