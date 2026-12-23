"""Quy dẫn hoàn thiện hình vuông Latinh → hoàn thiện Sudoku (T7, M7).

Cho hình vuông Latinh bộ phận ``L`` cấp ``n`` (ô trống = ``None``, ký hiệu ``0..n-1``), dựng câu đố
Sudoku cấp ``n`` (lưới ``n² × n²``). Đánh chỉ số hàng ``r = n·a + b`` và cột ``c = n·d + e``; giá trị
``v = n·x + y + 1`` với ``x, y ∈ [0, n)``.

* Hàng có ``b ≠ 0``: điền sẵn ``x = (b + d) mod n``, ``y = (a + e) mod n``.
* Hàng có ``b = 0``: buộc ``x = d``; với ``d = 0`` thành phần ``y`` lấy từ ``L[a][e]`` (để trống nếu
  ``L[a][e]`` trống), với ``d ≥ 1`` điền sẵn ``y = (a + e) mod n``.

Mệnh đề (báo cáo, Định lý 4.14): các cách hoàn thiện câu đố song ánh với các cách hoàn thiện ``L``.
Kích thước câu đố ``n⁴`` ô nên phép quy dẫn là đa thức.
"""

from __future__ import annotations

from collections.abc import Sequence


def latin_to_sudoku(L: Sequence[Sequence[int | None]]) -> list[list[int]]:
    n = len(L)
    N = n * n
    g = [[0] * N for _ in range(N)]
    for a in range(n):
        for b in range(n):
            for d in range(n):
                for e in range(n):
                    r, c = n * a + b, n * d + e
                    if b != 0:
                        g[r][c] = n * ((b + d) % n) + (a + e) % n + 1
                    elif d != 0:
                        g[r][c] = n * d + (a + e) % n + 1
                    elif L[a][e] is not None:
                        g[r][c] = n * 0 + int(L[a][e]) + 1  # type: ignore[arg-type]
    return g


def sudoku_to_latin(grid: Sequence[Sequence[int]], n: int) -> list[list[int]]:
    """Đọc lại hình vuông Latinh từ lời giải Sudoku (các ô hàng ``b = 0``, khối cột ``d = 0``)."""
    return [[(grid[n * a][e] - 1) % n for e in range(n)] for a in range(n)]
