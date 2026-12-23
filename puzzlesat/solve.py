"""Giải câu đố và kiểm tra tính duy nhất (F3, F4).

Tiêu chí duy nhất (mục 2 của đề): câu đố có lời giải duy nhất khi và chỉ khi ``Φ ∧ ¬σ`` không thỏa
được, với ``σ`` là hội các literal biến chính của lời giải đã tìm. ``¬σ`` là một mệnh đề (luật De
Morgan) nên chỉ cần thêm đúng một mệnh đề chặn rồi gọi lại bộ giải.

Với Sudoku có thêm hai bộ giải chuyên biệt (quay lui MRV, dancing links); chúng đếm tới 2 lời giải.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from . import native
from .backtrack import solve_sudoku_mrv
from .cdcl import CDCL
from .dlx import solve_sudoku_dlx
from .puzzles import Puzzle, Sudoku
from .sat import DPLL

SOLVERS = ("dpll", "cdcl", "mrv", "dlx", "mrv-c")


@dataclass
class SolveReport:
    status: str  # "none" | "unique" | "multiple" | "solved" (chưa kiểm tra duy nhất)
    solutions: list[Any] = field(default_factory=list)
    solver: str = "dpll"
    nodes: int = 0
    seconds: float = 0.0
    stats: dict[str, int] = field(default_factory=dict)


def _sudoku_fast(p: Sudoku, solver: str, limit: int) -> tuple[list[Any], int]:
    if solver == "dlx":
        if p.conflicts():
            return [], 0
        return solve_sudoku_dlx(p.grid, limit)
    if solver == "mrv-c":
        if p.size != 9 or not native.available():
            raise ValueError("bộ giải C chỉ dành cho Sudoku 9×9 và cần trình biên dịch C")
        if p.conflicts():
            return [], 0
        return native.solve9(p.grid, limit)
    return solve_sudoku_mrv(p.grid, limit, hidden=True)


def solve(p: Puzzle, solver: str = "auto", check_unique: bool = True, amo: str | None = None) -> SolveReport:
    """Giải ``p``; nếu ``check_unique`` thì tìm thêm một lời giải thứ hai khác lời giải đầu."""
    if solver == "auto":
        solver = "mrv" if isinstance(p, Sudoku) else "cdcl"
    if solver not in SOLVERS:
        raise ValueError(f"bộ giải không hỗ trợ: {solver}")
    limit = 2 if check_unique else 1
    t0 = time.perf_counter()
    if solver in ("mrv", "dlx", "mrv-c"):
        if not isinstance(p, Sudoku):
            raise ValueError(f"bộ giải {solver} chỉ dành cho Sudoku")
        sols, nodes = _sudoku_fast(p, solver, limit)
        stats: dict[str, int] = {}
    else:
        enc = p.encode(amo or ("sequential" if p.kind == "starbattle" else "pairwise"))
        engine = DPLL if solver == "dpll" else CDCL
        r = engine(enc.cnf.num_vars, enc.cnf.clauses).solve()
        sols, nodes = [], r.stats.decisions
        stats = {"vars": enc.cnf.num_vars, "clauses": len(enc.cnf.clauses),
                 "propagations": r.stats.propagations, "conflicts": r.stats.conflicts}
        if r.sat:
            first = p.decode(enc, r.model)
            sols.append(first)
            if check_unique:
                block = [-lit for lit in p.solution_literals(enc, first)]
                r2 = engine(enc.cnf.num_vars, [*enc.cnf.clauses, block]).solve()
                nodes += r2.stats.decisions
                if r2.sat:
                    sols.append(p.decode(enc, r2.model))
    dt = time.perf_counter() - t0
    if not sols:
        status = "none"
    elif len(sols) > 1:
        status = "multiple"
    else:
        status = "unique" if check_unique else "solved"
    return SolveReport(status, sols, solver, nodes, dt, stats)


def diff_cells(a: list[list[Any]], b: list[list[Any]]) -> list[tuple[int, int]]:
    return [(r, c) for r in range(len(a)) for c in range(len(a[r])) if a[r][c] != b[r][c]]
