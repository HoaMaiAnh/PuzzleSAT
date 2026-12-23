"""R8: phân tích điểm nóng bằng cProfile và hai vòng tối ưu có số liệu trước/sau.

Vòng 1 (thuật toán): quay lui MRV thuần → thêm quy tắc chữ số duy nhất (hidden single).
Vòng 2 (ngôn ngữ biên dịch): cài phần nóng bằng C (``puzzlesat/native/sudoku_native.c``).

    python -m bench.profile_solvers [số_câu_đố=100]
"""

from __future__ import annotations

import cProfile
import io
import pstats
import random
import sys
import time
from typing import Any

from puzzlesat import native
from puzzlesat.backtrack import solve_sudoku_mrv
from puzzlesat.puzzles import Sudoku

from .common import RESULTS, save, summary, sudoku17


def measure(fn: Any, puzzles: list[Sudoku], repeat: int = 3) -> dict[str, float]:
    times = []
    for p in puzzles:
        best = min(_once(fn, p) for _ in range(repeat))
        times.append(best)
    return summary(times)


def _once(fn: Any, p: Sudoku) -> float:
    t = time.perf_counter()
    sols, _ = fn(p.grid)
    assert len(sols) == 1
    return (time.perf_counter() - t) * 1000


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    lines = sudoku17()
    rng = random.Random(8)
    puzzles = [Sudoku.parse(lines[i]) for i in rng.sample(range(len(lines)), n)]

    prof = cProfile.Profile()
    prof.enable()
    for p in puzzles[:20]:
        solve_sudoku_mrv(p.grid, 2, hidden=False)
    prof.disable()
    buf = io.StringIO()
    pstats.Stats(prof, stream=buf).sort_stats("tottime").print_stats(8)
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "profile_mrv_plain.txt").write_text(buf.getvalue(), encoding="utf-8")
    print(buf.getvalue()[:2500])

    out: dict[str, Any] = {"n": n, "seed": 8}
    out["mrv_plain_python"] = measure(lambda g: solve_sudoku_mrv(g, 2, hidden=False), puzzles, 1)
    out["mrv_hidden_python"] = measure(lambda g: solve_sudoku_mrv(g, 2, hidden=True), puzzles)
    if native.available():
        out["mrv_hidden_c"] = measure(lambda g: native.solve9(g, 2), puzzles)
    for k in ("mrv_plain_python", "mrv_hidden_python", "mrv_hidden_c"):
        if k in out:
            print(f"{k:20s} trung vị {out[k]['median']:.3f} ms  IQR {out[k]['iqr']:.3f}  max {out[k]['max']:.1f}")
    print("đã ghi", save("profile_solvers", out))


if __name__ == "__main__":
    main()
