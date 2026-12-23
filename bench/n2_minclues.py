"""N2 (phần 2): với 20 lưới lấy từ bộ 17 gợi ý (chọn bằng hạt giống cố định), tìm câu đố 17 gợi ý
bằng tập chạm có cắt tỉa (T6). Kiểm chứng mỗi câu đố tìm được bằng PySAT (bộ giải độc lập).

    python -m bench.n2_minclues [giới_hạn_giây_mỗi_lưới=3600] [số_tiến_trình=3]
"""

from __future__ import annotations

import random
import sys
import time
from multiprocessing import Pool

from pysat.solvers import Minisat22

from puzzlesat import native
from puzzlesat.minclues import find_puzzle_with_k_clues, seed_unavoidable
from puzzlesat.puzzles import Sudoku

from .common import save, sudoku17


def independent_unique(puzzle: list[list[int]]) -> bool:
    p = Sudoku(puzzle)
    enc = p.encode()
    with Minisat22(bootstrap_with=enc.cnf.clauses) as s:
        if not s.solve():
            return False
        model = set(x for x in s.get_model() if x > 0)
        s.add_clause([-v for v in enc.primary if v in model])
        return not s.solve()


def job(args: tuple[int, str, float]) -> dict[str, object]:
    idx, line, limit = args
    grid = native.solve9(Sudoku.parse(line).grid, 1)[0][0]
    t0 = time.perf_counter()
    seeds = seed_unavoidable(grid)
    r = find_puzzle_with_k_clues(grid, 17, limit, seeds)
    out: dict[str, object] = {"index": idx, "found": r.found, "seconds": time.perf_counter() - t0,
                              "nodes": r.nodes, "checks": r.checks, "sets": r.unavoidable,
                              "seed_sets": len(seeds)}
    if r.found and r.puzzle is not None:
        p = Sudoku(r.puzzle)
        out["puzzle"] = p.to_string()
        out["clues"] = p.clues
        out["same_as_catalogue"] = p.to_string() == line
        out["pysat_unique"] = independent_unique(r.puzzle)
    print(out, flush=True)
    return out


def main() -> None:
    limit = float(sys.argv[1]) if len(sys.argv) > 1 else 3600.0
    procs = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    lines = sudoku17()
    rng = random.Random(2024)
    picks = sorted(rng.sample(range(len(lines)), 20))
    with Pool(procs) as pool:
        res = pool.map(job, [(i, lines[i], limit) for i in picks], chunksize=1)
    found = sum(1 for r in res if r["found"])
    save("n2_minclues", {"limit_seconds": limit, "grids": len(res), "found_17": found, "runs": res})
    print(f"tìm được câu đố 17 gợi ý cho {found}/20 lưới (giới hạn {limit:.0f} s mỗi lưới)")


if __name__ == "__main__":
    main()
