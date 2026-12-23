"""Nonogram (tô ô theo số): biến chính ``b_{r,c}`` (ô đen) và biến phụ ``s_{ℓ,j,p}``.

Với mỗi dòng (hàng hoặc cột) ``ℓ`` độ dài ``L`` và gợi ý ``(a_1, …, a_m)``, ``s_{ℓ,j,p}`` nghĩa là
khối thứ ``j`` bắt đầu ở vị trí ``p``. Ràng buộc:

1. mỗi khối có đúng một vị trí bắt đầu trong miền khả dĩ ``[e_j, l_j]``;
2. thứ tự và khoảng trống: ``s_{j,p} → ¬s_{j+1,q}`` với ``q < p + a_j + 1``;
3. phủ: ``s_{j,p} → b_q`` với ``p ≤ q < p + a_j``; và ``b_q → ⋁ {s_{j,p} : p ≤ q < p + a_j}``.

Với lời giải cho trước, vị trí bắt đầu các khối được xác định duy nhất, nên biến phụ là hàm của
biến chính và phép mã hóa cho song ánh đúng giữa lời giải và mô hình (không chỉ trên hình chiếu).
"""

from __future__ import annotations

from collections.abc import Hashable, Sequence
from typing import Any, cast

from ..cnf import CNF, alo, amo_pairwise, amo_sequential
from .base import Encoding, Puzzle, PuzzleError


def line_runs(cells: Sequence[int | bool]) -> list[int]:
    runs, cur = [], 0
    for v in cells:
        if v:
            cur += 1
        elif cur:
            runs.append(cur)
            cur = 0
    if cur:
        runs.append(cur)
    return runs


class Nonogram(Puzzle):
    kind = "nonogram"

    def __init__(self, rows: Sequence[Sequence[int]], cols: Sequence[Sequence[int]]) -> None:
        if not rows or not cols:
            raise PuzzleError("Nonogram cần gợi ý hàng và cột")
        self.rows = [self._clean(r, len(cols)) for r in rows]
        self.cols = [self._clean(c, len(rows)) for c in cols]
        if sum(map(sum, self.rows)) != sum(map(sum, self.cols)):
            raise PuzzleError("tổng gợi ý hàng khác tổng gợi ý cột: câu đố vô nghiệm")
        self.h = len(self.rows)
        self.w = len(self.cols)

    @staticmethod
    def _clean(clue: Sequence[int], length: int) -> list[int]:
        out = []
        for x in clue:
            try:
                v = int(x)
            except (TypeError, ValueError) as e:
                raise PuzzleError("gợi ý Nonogram phải là số nguyên") from e
            if v < 0:
                raise PuzzleError("gợi ý Nonogram không âm")
            if v > 0:
                out.append(v)
        if sum(out) + max(len(out) - 1, 0) > length:
            raise PuzzleError(f"gợi ý {out} không vừa dòng dài {length}")
        return out

    @classmethod
    def from_image(cls, img: Sequence[Sequence[int | bool]]) -> Nonogram:
        h, w = len(img), len(img[0])
        return cls([line_runs(r) for r in img], [line_runs([img[r][c] for r in range(h)]) for c in range(w)])

    @classmethod
    def parse_non(cls, text: str) -> Nonogram:
        """Đọc định dạng ``.non`` của Steve Simpson (các mục ``rows`` và ``columns``)."""
        rows: list[list[int]] = []
        cols: list[list[int]] = []
        target: list[list[int]] | None = None
        for raw in text.splitlines():
            line = raw.strip()
            if not line:
                continue
            key = line.split()[0].lower()
            if key == "rows":
                target = rows
                continue
            if key == "columns":
                target = cols
                continue
            if line[0].isdigit() and target is not None:
                target.append([int(t) for t in line.replace(",", " ").split()])
            else:
                target = None
        return cls(rows, cols)

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "rows": self.rows, "cols": self.cols}

    # ------------------------------------------------------------ mã hóa
    def _encode_line(self, f: CNF, name: Hashable, clue: list[int], cells: list[int], amo: str) -> None:
        L = len(cells)
        if not clue:
            for b in cells:
                f.add([-b])
            return
        m = len(clue)
        starts: list[dict[int, int]] = []
        for j in range(m):
            e = sum(clue[i] + 1 for i in range(j))
            lpos = L - sum(clue[i] + 1 for i in range(j + 1, m)) - clue[j]
            starts.append({p: f.var(("s", name, j, p)) for p in range(e, lpos + 1)})
        cover: list[list[int]] = [[] for _ in range(L)]
        for j in range(m):
            lits = list(starts[j].values())
            f.extend(alo(lits))
            f.extend(amo_pairwise(lits) if amo == "pairwise" else amo_sequential(f, lits))
            for p, sv in starts[j].items():
                for q in range(p, p + clue[j]):
                    f.add([-sv, cells[q]])
                    cover[q].append(sv)
                if j + 1 < m:
                    for q, sv2 in starts[j + 1].items():
                        if q < p + clue[j] + 1:
                            f.add([-sv, -sv2])
        for q in range(L):
            f.add([-cells[q], *cover[q]])

    def encode(self, amo: str = "pairwise") -> Encoding:
        f = CNF()
        enc = Encoding(f)
        b = [[f.var(("b", r, c)) for c in range(self.w)] for r in range(self.h)]
        for r in range(self.h):
            for c in range(self.w):
                enc.cell_vars[(r, c)] = [(1, b[r][c])]
        enc.primary = [v for row in b for v in row]
        for r in range(self.h):
            self._encode_line(f, ("r", r), self.rows[r], b[r], amo)
        for c in range(self.w):
            self._encode_line(f, ("c", c), self.cols[c], [b[r][c] for r in range(self.h)], amo)
        return enc

    def decode(self, enc: Encoding, model: dict[int, bool]) -> list[list[int]]:
        return [[1 if model.get(enc.cell_vars[(r, c)][0][1]) else 0 for c in range(self.w)] for r in range(self.h)]

    def solution_literals(self, enc: Encoding, solution: Any) -> list[int]:
        return [v if solution[r][c] else -v for (r, c), [(_, v)] in enc.cell_vars.items()]

    def cell_value(self, solution: Any, cell: Hashable) -> Any:
        r, c = cast(tuple[int, int], cell)
        return solution[r][c]

    def explain_clause(self, enc: Encoding, clause: list[int], lit: int) -> str | None:
        for x in clause:
            name = enc.cnf.name_of(x)
            if isinstance(name, tuple) and name[0] == "s":
                axis, i = name[1]
                clue = self.rows[i] if axis == "r" else self.cols[i]
                line = f"{'hàng' if axis == 'r' else 'cột'} {i + 1}"
                return (f"xét {line} với gợi ý {clue or [0]}: các cách xếp khối còn lại đều buộc ô này "
                        f"{'tô đen' if lit > 0 else 'để trắng'}")
        return None

    def describe_literal(self, enc: Encoding, lit: int) -> str | None:
        name = enc.cnf.name_of(lit)
        if not isinstance(name, tuple) or name[0] != "b":
            return None
        return f"ô (hàng {name[1] + 1}, cột {name[2] + 1}) {'tô đen' if lit > 0 else 'để trắng'}"

    def verify(self, solution: Any) -> bool:
        try:
            if len(solution) != self.h or any(len(r) != self.w for r in solution):
                return False
            ok_rows = all(line_runs(solution[r]) == self.rows[r] for r in range(self.h))
            ok_cols = all(
                line_runs([solution[r][c] for r in range(self.h)]) == self.cols[c] for c in range(self.w)
            )
            return ok_rows and ok_cols
        except TypeError:
            return False
