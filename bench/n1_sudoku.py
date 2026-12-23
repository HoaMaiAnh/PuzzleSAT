"""N1 (Sudoku): giải toàn bộ 49 158 câu đố 17 gợi ý của G. Royle; so với quy trình tham chiếu
(mã hóa CNF rồi giải bằng MiniSat qua PySAT) trên một mẫu cố định.

    python -m bench.n1_sudoku [cỡ_mẫu=2000]
"""

from __future__ import annotations

import random
import sys
import time
from collections.abc import Callable
from typing import Any

from pysat.solvers import Minisat22

from puzzlesat import native
from puzzlesat.backtrack import solve_sudoku_mrv
from puzzlesat.dlx import solve_sudoku_dlx
from puzzlesat.puzzles import Sudoku
from puzzlesat.solve import solve

from .common import save, summary, sudoku17


def reference(p: Sudoku) -> list[list[int]]:
    """Quy trình tham chiếu: mã hóa CNF (cùng phép mã hóa theo cặp) + MiniSat 2.2 qua PySAT."""
    enc = p.encode()
    with Minisat22(bootstrap_with=enc.cnf.clauses) as s:
        assert s.solve()
        model = {v: v > 0 for v in (abs(x) for x in s.get_model())}
        m = {abs(x): x > 0 for x in s.get_model()}
    _ = model
    return p.decode(enc, m)


def timed(fn: Callable[[], Any]) -> tuple[Any, float]:
    t = time.perf_counter()
    r = fn()
    return r, (time.perf_counter() - t) * 1000


def main() -> None:
    n_sample = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    lines = sudoku17()
    puzzles = [Sudoku.parse(x) for x in lines]
    out: dict[str, Any] = {"total": len(puzzles)}

    # 1) toàn bộ bộ dữ liệu: bộ giải nhanh nhất (C) và quay lui MRV bằng Python, có kiểm tra duy nhất
    full: dict[str, Any] = {}
    solvers: dict[str, Callable[[Sudoku], tuple[list[Any], int]]] = {
        "mrv_python": lambda p: solve_sudoku_mrv(p.grid, 2, hidden=True),
        "dlx_python": lambda p: solve_sudoku_dlx(p.grid, 2),
    }
    if native.available():
        solvers = {"mrv_c": lambda p: native.solve9(p.grid, 2), **solvers}
    for name, fn in solvers.items():
        times, nodes, ok = [], [], 0
        for p in puzzles:
            (sols, nd), ms = timed(lambda: fn(p))
            times.append(ms)
            nodes.append(nd)
            ok += len(sols) == 1 and p.verify(sols[0])
        full[name] = {"solved_unique": ok, "ms": summary(times), "nodes": summary([float(x) for x in nodes])}
        print(name, ok, full[name]["ms"]["median"], flush=True)
    out["full_dataset"] = full

    # 2) mẫu cố định: so với tham chiếu PySAT và với DPLL tự cài
    rng = random.Random(17)
    sample = rng.sample(range(len(puzzles)), n_sample)
    rows: dict[str, list[float]] = {"reference_pysat": [], "dpll": [], "mrv_python": [], "dlx_python": []}
    if native.available():
        rows["mrv_c"] = []
    dpll_nodes = []
    for i in sample:
        p = puzzles[i]
        ref, ms = timed(lambda: reference(p))
        rows["reference_pysat"].append(ms)
        r, ms = timed(lambda: solve(p, "dpll", check_unique=False))
        assert r.solutions[0] == ref
        rows["dpll"].append(ms)
        dpll_nodes.append(float(r.nodes))
        for name in ("mrv_python", "dlx_python", "mrv_c"):
            if name in rows:
                (sols, _), ms = timed(lambda: solvers[name](p))
                assert sols[0] == ref
                rows[name].append(ms)
    stats = {k: summary(v) for k, v in rows.items()}
    ref_med = stats["reference_pysat"]["median"]
    for k, v in stats.items():
        v["ratio_to_reference"] = v["median"] / ref_med
    out["sample"] = {"size": n_sample, "seed": 17, "ms": stats, "dpll_decisions": summary(dpll_nodes)}
    path = save("n1_sudoku", out)
    for k, v in stats.items():
        print(f"{k:16s} trung vị {v['median']:.3f} ms  IQR {v['iqr']:.3f}  tỉ lệ/tham chiếu {v['ratio_to_reference']:.3f}")
    print("đã ghi", path)


if __name__ == "__main__":
    main()
