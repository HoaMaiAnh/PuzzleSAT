"""Sudoku ``n² × n²`` (mục 2 của đề): biến ``x_{r,c,d}`` nghĩa là ô ``(r, c)`` chứa chữ số ``d``."""

from __future__ import annotations

from collections.abc import Hashable, Sequence
from math import isqrt
from typing import Any, cast

from ..cnf import CNF, alo, amo_pairwise, amo_sequential
from .base import Encoding, Puzzle, PuzzleError

SYMBOLS = "123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
Grid = list[list[int]]


class Sudoku(Puzzle):
    kind = "sudoku"

    def __init__(self, grid: Sequence[Sequence[int]]) -> None:
        size = len(grid)
        n = isqrt(size)
        if size < 4 or n * n != size:
            raise PuzzleError("kích thước Sudoku phải là n² (4, 9, 16, …)")
        if any(len(row) != size for row in grid):
            raise PuzzleError("lưới Sudoku phải vuông")
        g: Grid = []
        for row in grid:
            out = []
            for v in row:
                try:
                    iv = int(v)
                except (TypeError, ValueError) as e:
                    raise PuzzleError("ô Sudoku phải là số") from e
                if not 0 <= iv <= size:
                    raise PuzzleError(f"chữ số ngoài khoảng 0..{size}")
                out.append(iv)
            g.append(out)
        self.n = n
        self.size = size
        self.grid = g

    # ------------------------------------------------------------ nhập/xuất
    @classmethod
    def parse(cls, text: str) -> Sudoku:
        chars = [ch for ch in text if not ch.isspace() and ch not in "|-+"]
        size = isqrt(len(chars))
        if size < 4 or size * size != len(chars) or isqrt(size) ** 2 != size:
            raise PuzzleError("chuỗi Sudoku phải có n⁴ ký tự (ví dụ 81)")
        grid = []
        for r in range(size):
            row = []
            for ch in chars[r * size : (r + 1) * size]:
                if ch in ".0_":
                    row.append(0)
                else:
                    idx = SYMBOLS.find(ch.upper())
                    if idx < 0 or idx >= size:
                        raise PuzzleError(f"ký tự không hợp lệ: {ch!r}")
                    row.append(idx + 1)
            grid.append(row)
        return cls(grid)

    def to_string(self, grid: Grid | None = None) -> str:
        g = self.grid if grid is None else grid
        return "".join(SYMBOLS[v - 1] if v else "." for row in g for v in row)

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "grid": [list(r) for r in self.grid]}

    @property
    def clues(self) -> int:
        return sum(1 for row in self.grid for v in row if v)

    def box(self, r: int, c: int) -> int:
        return (r // self.n) * self.n + c // self.n

    def units(self) -> list[list[tuple[int, int]]]:
        s, n = self.size, self.n
        rows = [[(r, c) for c in range(s)] for r in range(s)]
        cols = [[(r, c) for r in range(s)] for c in range(s)]
        boxes = [
            [(br * n + i, bc * n + j) for i in range(n) for j in range(n)]
            for br in range(n)
            for bc in range(n)
        ]
        return rows + cols + boxes

    # ------------------------------------------------------------ mã hóa
    def encode(self, amo: str = "pairwise") -> Encoding:
        s = self.size
        f = CNF()
        enc = Encoding(f)
        for r in range(s):
            for c in range(s):
                enc.cell_vars[(r, c)] = [(d, f.var(("x", r, c, d))) for d in range(1, s + 1)]
        enc.primary = list(range(1, f.num_vars + 1))

        def amo_(lits: list[int]) -> None:
            f.extend(amo_pairwise(lits) if amo == "pairwise" else amo_sequential(f, lits))

        for (r, c), opts in enc.cell_vars.items():
            lits = [v for _, v in opts]
            f.extend(alo(lits))
            amo_(lits)
        for unit in self.units():
            for d in range(1, s + 1):
                lits = [f.var(("x", r, c, d)) for r, c in unit]
                f.extend(alo(lits))
                amo_(lits)
        for r in range(s):
            for c in range(s):
                if self.grid[r][c]:
                    f.add([f.var(("x", r, c, self.grid[r][c]))])
        return enc

    def decode(self, enc: Encoding, model: dict[int, bool]) -> Grid:
        out = [[0] * self.size for _ in range(self.size)]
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
        _, r, c, d = name
        return f"ô (hàng {r + 1}, cột {c + 1}) {'là' if lit > 0 else 'không là'} {SYMBOLS[d - 1]}"

    def explain_clause(self, enc: Encoding, clause: list[int], lit: int) -> str | None:
        names: list[Any] = [enc.cnf.name_of(x) for x in clause]
        if lit < 0 or not all(isinstance(n, tuple) and n[0] == "x" for n in names):
            return None
        cells = {(n[1], n[2]) for n in names}
        digits = {n[3] for n in names}
        _, r, c, d = cast(tuple[str, int, int, int], enc.cnf.name_of(lit))
        sym = SYMBOLS[d - 1]
        if len(cells) == 1:
            return f"ô đơn (naked single): ô (hàng {r + 1}, cột {c + 1}) chỉ còn ứng viên {sym}"
        if len(digits) == 1:
            rows = {x for x, _ in cells}
            cols = {y for _, y in cells}
            unit = (f"hàng {r + 1}" if len(rows) == 1 else f"cột {c + 1}" if len(cols) == 1
                    else f"khối {self.box(r, c) + 1}")
            return f"chữ số ẩn (hidden single): trong {unit}, {sym} chỉ còn đặt được ở ô (hàng {r + 1}, cột {c + 1})"
        return None

    # ------------------------------------------------------------ kiểm tra
    def verify(self, solution: Any) -> bool:
        s = self.size
        try:
            if len(solution) != s or any(len(row) != s for row in solution):
                return False
            full = set(range(1, s + 1))
            for r in range(s):
                for c in range(s):
                    if self.grid[r][c] and solution[r][c] != self.grid[r][c]:
                        return False
            return all({solution[r][c] for r, c in unit} == full for unit in self.units())
        except (TypeError, IndexError):
            return False

    def conflicts(self) -> list[tuple[int, int]]:
        """Các ô gợi ý mâu thuẫn trực tiếp (trùng trong cùng hàng/cột/khối)."""
        bad: set[tuple[int, int]] = set()
        for unit in self.units():
            seen: dict[int, tuple[int, int]] = {}
            for r, c in unit:
                v = self.grid[r][c]
                if v:
                    if v in seen:
                        bad.add((r, c))
                        bad.add(seen[v])
                    else:
                        seen[v] = (r, c)
        return sorted(bad)
