"""Công thức CNF và các phép mã hóa ràng buộc lực lượng (mục 1.2.4, 1.2.5 giáo trình).

Literal là số nguyên khác 0 theo quy ước DIMACS: biến ``v`` (``v >= 1``) cho literal dương ``v``
và literal âm ``-v``. Mệnh đề là danh sách literal; công thức là danh sách mệnh đề.

Các phép mã hóa (T2):

* ``amo_pairwise``: AMO theo cặp, ``C(k, 2)`` mệnh đề, không biến phụ.
* ``amo_sequential``: mã hóa tuần tự Sinz (2005), ``3k - 4`` mệnh đề và ``k - 1`` biến phụ.
* ``atmost_k_sequential``: bộ đếm tuần tự Sinz ``LT_SEQ(k)``, ``O(n k)`` mệnh đề và
  ``(n - 1) k`` biến phụ.
* ``atleast_k`` / ``exactly_k``: qua đối ngẫu ``≥ k`` của ``x`` ⇔ ``≤ n - k`` của ``¬x``.
"""

from __future__ import annotations

from collections.abc import Hashable, Iterable, Sequence
from itertools import combinations

Clause = list[int]


class CNF:
    """Công thức CNF kèm bộ cấp phát biến có tên."""

    def __init__(self) -> None:
        self.clauses: list[Clause] = []
        self.num_vars = 0
        self._names: dict[Hashable, int] = {}
        self._rev: dict[int, Hashable] = {}

    # ----- biến -----
    def var(self, name: Hashable) -> int:
        """Trả về biến gắn với ``name``, tạo mới nếu chưa có."""
        v = self._names.get(name)
        if v is None:
            self.num_vars += 1
            v = self.num_vars
            self._names[name] = v
            self._rev[v] = name
        return v

    def fresh(self) -> int:
        """Biến phụ không tên."""
        self.num_vars += 1
        return self.num_vars

    def has(self, name: Hashable) -> bool:
        return name in self._names

    def name_of(self, v: int) -> Hashable | None:
        return self._rev.get(abs(v))

    def named(self) -> dict[Hashable, int]:
        return dict(self._names)

    # ----- mệnh đề -----
    def add(self, clause: Iterable[int]) -> None:
        c = list(clause)
        for lit in c:
            if lit == 0 or abs(lit) > self.num_vars:
                raise ValueError(f"literal không hợp lệ: {lit}")
        self.clauses.append(c)

    def extend(self, clauses: Iterable[Iterable[int]]) -> None:
        for c in clauses:
            self.add(c)

    def to_dimacs(self) -> str:
        lines = [f"p cnf {self.num_vars} {len(self.clauses)}"]
        lines += [" ".join(map(str, c)) + " 0" for c in self.clauses]
        return "\n".join(lines) + "\n"


def parse_dimacs(text: str) -> CNF:
    """Đọc DIMACS CNF (bỏ qua dòng chú thích ``c``)."""
    f = CNF()
    declared = 0
    cur: Clause = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("c") or line.startswith("%"):
            continue
        if line.startswith("p"):
            parts = line.split()
            if len(parts) < 4 or parts[1] != "cnf":
                raise ValueError("dòng tiêu đề DIMACS sai")
            declared = int(parts[2])
            f.num_vars = max(f.num_vars, declared)
            continue
        for tok in line.split():
            lit = int(tok)
            if lit == 0:
                f.add(cur)
                cur = []
            else:
                f.num_vars = max(f.num_vars, abs(lit))
                cur.append(lit)
    if cur:
        f.add(cur)
    return f


def evaluate(clauses: Iterable[Sequence[int]], assignment: dict[int, bool]) -> bool:
    """Giá trị của CNF dưới phép gán đầy đủ (biến thiếu coi là sai)."""
    return all(any(assignment.get(abs(lit), False) == (lit > 0) for lit in c) for c in clauses)


# ---------------------------------------------------------------- ràng buộc lực lượng


def alo(lits: Sequence[int]) -> list[Clause]:
    """Ít nhất một: một mệnh đề."""
    return [list(lits)]


def amo_pairwise(lits: Sequence[int]) -> list[Clause]:
    """AMO theo cặp: ``⋀_{i<j} (¬y_i ∨ ¬y_j)``, đúng ``C(k,2)`` mệnh đề."""
    return [[-a, -b] for a, b in combinations(lits, 2)]


def amo_sequential(f: CNF, lits: Sequence[int]) -> list[Clause]:
    """AMO tuần tự Sinz; ``s_i`` nghĩa là 'đã có literal đúng trong ``y_1..y_i``'.

    Mệnh đề: ``(¬y_1 ∨ s_1)``; với ``1<i<k``: ``(¬y_i ∨ s_i)``, ``(¬s_{i-1} ∨ s_i)``,
    ``(¬y_i ∨ ¬s_{i-1})``; và ``(¬y_k ∨ ¬s_{k-1})``. Tổng ``3k - 4`` mệnh đề khi ``k ≥ 2``.
    """
    k = len(lits)
    if k <= 1:
        return []
    s = [f.fresh() for _ in range(k - 1)]
    out: list[Clause] = [[-lits[0], s[0]]]
    for i in range(1, k - 1):
        out += [[-lits[i], s[i]], [-s[i - 1], s[i]], [-lits[i], -s[i - 1]]]
    out.append([-lits[k - 1], -s[k - 2]])
    return out


def atmost_k_sequential(f: CNF, lits: Sequence[int], k: int) -> list[Clause]:
    """Bộ đếm tuần tự Sinz ``LT_SEQ(n, k)``: ``s_{i,j}`` nghĩa là 'trong ``y_1..y_i`` có ≥ j literal đúng'.

    Với ``k = 1`` trùng với ``amo_sequential`` (sau khi bỏ mệnh đề thừa).
    """
    n = len(lits)
    if k < 0:
        return [[]]
    if k >= n:
        return []
    if k == 0:
        return [[-y] for y in lits]
    if k == 1:
        return amo_sequential(f, lits)
    s = [[f.fresh() for _ in range(k)] for _ in range(n - 1)]
    out: list[Clause] = [[-lits[0], s[0][0]]]
    out += [[-s[0][j]] for j in range(1, k)]
    for i in range(1, n - 1):
        out.append([-lits[i], s[i][0]])
        out.append([-s[i - 1][0], s[i][0]])
        for j in range(1, k):
            out.append([-lits[i], -s[i - 1][j - 1], s[i][j]])
            out.append([-s[i - 1][j], s[i][j]])
        out.append([-lits[i], -s[i - 1][k - 1]])
    out.append([-lits[n - 1], -s[n - 2][k - 1]])
    return out


def atmost_k_naive(lits: Sequence[int], k: int) -> list[Clause]:
    """≤ k theo tổ hợp: cấm mọi tập ``k+1`` literal cùng đúng (``C(n, k+1)`` mệnh đề)."""
    if k < 0:
        return [[]]
    return [[-y for y in comb] for comb in combinations(lits, k + 1)]


def atleast_k(f: CNF, lits: Sequence[int], k: int, *, sequential: bool = True) -> list[Clause]:
    if k <= 0:
        return []
    if k == 1:
        return alo(lits)
    neg = [-y for y in lits]
    m = len(lits) - k
    return atmost_k_sequential(f, neg, m) if sequential else atmost_k_naive(neg, m)


def exactly_k(f: CNF, lits: Sequence[int], k: int, *, sequential: bool = True) -> list[Clause]:
    if sequential:
        most = atmost_k_sequential(f, lits, k)
    else:
        most = atmost_k_naive(lits, k)
    return most + atleast_k(f, lits, k, sequential=sequential)


def exactly_one(f: CNF, lits: Sequence[int], encoding: str = "pairwise") -> list[Clause]:
    if encoding == "pairwise":
        return alo(lits) + amo_pairwise(lits)
    if encoding == "sequential":
        return alo(lits) + amo_sequential(f, lits)
    raise ValueError(f"mã hóa không hỗ trợ: {encoding}")
