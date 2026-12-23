"""Kakuro: điền chữ số 1–9 vào ô trắng sao cho mỗi đoạn (ngang/dọc) có tổng bằng gợi ý và các chữ số
trong đoạn khác nhau.

Định dạng lưới: danh sách hàng, mỗi ô là một chuỗi
``"#"`` (ô đen), ``"."`` (ô trắng), hoặc ``"D\\R"`` (ô gợi ý: tổng đoạn dọc phía dưới ``D`` và đoạn
ngang bên phải ``R``; để trống phần không có, ví dụ ``"\\16"`` hay ``"23\\"``).

Mã hóa: biến chính ``x_{c,d}``; mỗi ô đúng một chữ số; mỗi đoạn mỗi chữ số xuất hiện nhiều nhất một
lần; biến phụ ``y_{ρ,S}`` cho mỗi tập chữ số ``S`` có ``|S| = |ρ|`` và tổng đúng, đúng một ``y`` đúng,
``y_{ρ,S} → ⋁_{c∈ρ} x_{c,d}`` với ``d ∈ S`` và ``y_{ρ,S} → ¬x_{c,d}`` với ``d ∉ S``. Vì tập chữ số của
đoạn xác định duy nhất ``S`` nên biến phụ là hàm của biến chính.
"""

from __future__ import annotations

from collections.abc import Hashable, Sequence
from functools import lru_cache
from itertools import combinations
from typing import Any, cast

from ..cnf import CNF, alo, amo_pairwise, amo_sequential
from .base import Encoding, Puzzle, PuzzleError

Cell = tuple[int, int]


@lru_cache(maxsize=None)
def digit_sets(total: int, length: int) -> tuple[frozenset[int], ...]:
    return tuple(frozenset(s) for s in combinations(range(1, 10), length) if sum(s) == total)


class Kakuro(Puzzle):
    kind = "kakuro"

    def __init__(self, grid: Sequence[Sequence[str]]) -> None:
        if not grid or any(len(r) != len(grid[0]) for r in grid):
            raise PuzzleError("lưới Kakuro phải là hình chữ nhật")
        self.h, self.w = len(grid), len(grid[0])
        self.raw = [[str(x).strip() for x in row] for row in grid]
        self.white: list[Cell] = []
        self.runs: list[tuple[int, list[Cell]]] = []
        for r in range(self.h):
            for c in range(self.w):
                tok = self.raw[r][c]
                if tok == ".":
                    self.white.append((r, c))
                elif tok == "#" or tok == "":
                    continue
                elif "\\" in tok:
                    down, right = tok.split("\\", 1)
                    if down:
                        self._add_run(r, c, 1, 0, down)
                    if right:
                        self._add_run(r, c, 0, 1, right)
                else:
                    raise PuzzleError(f"ô Kakuro không hợp lệ: {tok!r}")
        covered: dict[Cell, int] = {}
        for _, cells in self.runs:
            for cell in cells:
                covered[cell] = covered.get(cell, 0) + 1
        for cell in self.white:
            if covered.get(cell, 0) == 0:
                raise PuzzleError(f"ô trắng {cell} không thuộc đoạn nào")

    def _add_run(self, r: int, c: int, dr: int, dc: int, total_s: str) -> None:
        try:
            total = int(total_s)
        except ValueError as e:
            raise PuzzleError(f"tổng Kakuro không hợp lệ: {total_s!r}") from e
        cells = []
        rr, cc = r + dr, c + dc
        while rr < self.h and cc < self.w and self.raw[rr][cc] == ".":
            cells.append((rr, cc))
            rr, cc = rr + dr, cc + dc
        if not 1 <= len(cells) <= 9 or not digit_sets(total, len(cells)):
            raise PuzzleError(f"đoạn tại ({r + 1},{c + 1}) tổng {total} dài {len(cells)} vô nghiệm")
        self.runs.append((total, cells))

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "grid": self.raw}

    def encode(self, amo: str = "pairwise") -> Encoding:
        f = CNF()
        enc = Encoding(f)

        def amo_(lits: list[int]) -> None:
            f.extend(amo_pairwise(lits) if amo == "pairwise" else amo_sequential(f, lits))

        for cell in self.white:
            enc.cell_vars[cell] = [(d, f.var(("x", cell, d))) for d in range(1, 10)]
        enc.primary = list(range(1, f.num_vars + 1))
        for opts in enc.cell_vars.values():
            lits = [v for _, v in opts]
            f.extend(alo(lits))
            amo_(lits)
        for i, (total, cells) in enumerate(self.runs):
            for d in range(1, 10):
                amo_([f.var(("x", cell, d)) for cell in cells])
            ys = []
            for s in digit_sets(total, len(cells)):
                y = f.var(("y", i, tuple(sorted(s))))
                ys.append(y)
                for d in range(1, 10):
                    if d in s:
                        f.add([-y, *(f.var(("x", cell, d)) for cell in cells)])
                    else:
                        for cell in cells:
                            f.add([-y, -f.var(("x", cell, d))])
            f.extend(alo(ys))
            amo_(ys)
        return enc

    def decode(self, enc: Encoding, model: dict[int, bool]) -> list[list[int]]:
        out = [[0] * self.w for _ in range(self.h)]
        for (r, c), opts in enc.cell_vars.items():
            for d, v in opts:
                if model.get(v):
                    out[r][c] = d
        return out

    def cell_value(self, solution: Any, cell: Hashable) -> Any:
        r, c = cast(tuple[int, int], cell)
        return solution[r][c]

    def describe_literal(self, enc: Encoding, lit: int) -> str | None:
        name = enc.cnf.name_of(lit)
        if not isinstance(name, tuple) or name[0] != "x":
            return None
        (r, c), d = name[1], name[2]
        return f"ô (hàng {r + 1}, cột {c + 1}) {'là' if lit > 0 else 'không là'} {d}"

    def verify(self, solution: Any) -> bool:
        try:
            for r, c in self.white:
                if not 1 <= int(solution[r][c]) <= 9:
                    return False
            for total, cells in self.runs:
                vals = [solution[r][c] for r, c in cells]
                if sum(vals) != total or len(set(vals)) != len(vals):
                    return False
            return True
        except (TypeError, IndexError, ValueError):
            return False
