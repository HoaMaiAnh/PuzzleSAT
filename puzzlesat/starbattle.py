"""Star Battle: lưới ``n × n`` chia thành ``n`` vùng; đặt sao sao cho mỗi hàng, cột, vùng có **đúng k**
sao và không hai sao nào kề nhau (kể cả kề chéo). Biến chính ``t_{r,c}``: ô ``(r, c)`` có sao.

Ràng buộc "đúng k" dùng bộ đếm tuần tự Sinz (T2) hoặc mã hóa tổ hợp (``amo="pairwise"``) để so sánh.
"""

from __future__ import annotations

from collections.abc import Hashable, Sequence
from typing import Any, cast

from ..cnf import CNF, exactly_k
from .base import Encoding, Puzzle, PuzzleError


class StarBattle(Puzzle):
    kind = "starbattle"

    def __init__(self, regions: Sequence[str] | Sequence[Sequence[Any]], k: int = 1) -> None:
        n = len(regions)
        if n == 0 or any(len(row) != n for row in regions):
            raise PuzzleError("bản đồ vùng Star Battle phải là lưới vuông")
        labels = sorted({str(x) for row in regions for x in row})
        if len(labels) != n:
            raise PuzzleError(f"cần đúng {n} vùng, có {len(labels)}")
        if int(k) < 1 or 2 * int(k) - 1 > n:
            raise PuzzleError("k không hợp lệ cho kích thước lưới")
        idx = {lab: i for i, lab in enumerate(labels)}
        self.n = n
        self.k = int(k)
        self.labels = labels
        self.region = [[idx[str(x)] for x in row] for row in regions]
        self._check_connected()

    def _check_connected(self) -> None:
        n = self.n
        for reg in range(n):
            cells = [(r, c) for r in range(n) for c in range(n) if self.region[r][c] == reg]
            seen = {cells[0]}
            stack = [cells[0]]
            while stack:
                r, c = stack.pop()
                for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    q = (r + dr, c + dc)
                    if 0 <= q[0] < n and 0 <= q[1] < n and q not in seen and self.region[q[0]][q[1]] == reg:
                        seen.add(q)
                        stack.append(q)
            if len(seen) != len(cells):
                raise PuzzleError(f"vùng {self.labels[reg]} không liên thông")

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "k": self.k,
            "regions": ["".join(self.labels[i] for i in row) for row in self.region],
        }

    def groups(self) -> list[list[tuple[int, int]]]:
        n = self.n
        rows = [[(r, c) for c in range(n)] for r in range(n)]
        cols = [[(r, c) for r in range(n)] for c in range(n)]
        regs = [[(r, c) for r in range(n) for c in range(n) if self.region[r][c] == g] for g in range(n)]
        return rows + cols + regs

    def encode(self, amo: str = "sequential") -> Encoding:
        n = self.n
        f = CNF()
        enc = Encoding(f)
        t = [[f.var(("t", r, c)) for c in range(n)] for r in range(n)]
        for r in range(n):
            for c in range(n):
                enc.cell_vars[(r, c)] = [(1, t[r][c])]
        enc.primary = [v for row in t for v in row]
        for g in self.groups():
            f.extend(exactly_k(f, [t[r][c] for r, c in g], self.k, sequential=amo != "pairwise"))
        for r in range(n):
            for c in range(n):
                for dr, dc in ((0, 1), (1, -1), (1, 0), (1, 1)):
                    r2, c2 = r + dr, c + dc
                    if 0 <= r2 < n and 0 <= c2 < n:
                        f.add([-t[r][c], -t[r2][c2]])
        return enc

    def decode(self, enc: Encoding, model: dict[int, bool]) -> list[list[int]]:
        return [[1 if model.get(enc.cell_vars[(r, c)][0][1]) else 0 for c in range(self.n)] for r in range(self.n)]

    def solution_literals(self, enc: Encoding, solution: Any) -> list[int]:
        return [v if solution[r][c] else -v for (r, c), [(_, v)] in enc.cell_vars.items()]

    def cell_value(self, solution: Any, cell: Hashable) -> Any:
        r, c = cast(tuple[int, int], cell)
        return solution[r][c]

    def describe_literal(self, enc: Encoding, lit: int) -> str | None:
        name = enc.cnf.name_of(lit)
        if not isinstance(name, tuple) or name[0] != "t":
            return None
        return f"ô (hàng {name[1] + 1}, cột {name[2] + 1}) {'có sao' if lit > 0 else 'không có sao'}"

    def verify(self, solution: Any) -> bool:
        n = self.n
        try:
            if len(solution) != n or any(len(r) != n for r in solution):
                return False
            for g in self.groups():
                if sum(1 for r, c in g if solution[r][c]) != self.k:
                    return False
            for r in range(n):
                for c in range(n):
                    if solution[r][c]:
                        for dr in (-1, 0, 1):
                            for dc in (-1, 0, 1):
                                r2, c2 = r + dr, c + dc
                                if (dr or dc) and 0 <= r2 < n and 0 <= c2 < n and solution[r2][c2]:
                                    return False
            return True
        except TypeError:
            return False
