"""Kiểm thử mã hóa câu đố (T1): song ánh lời giải ↔ mô hình (chiếu lên biến chính), đối chứng vét cạn."""

import random
from itertools import product

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from puzzlesat.puzzles import Kakuro, Nonogram, PuzzleError, StarBattle, Sudoku, from_dict
from puzzlesat.puzzles.nonogram import line_runs
from puzzlesat.sat import DPLL
from puzzlesat.solve import diff_cells, solve


def all_models_projected(p, amo="pairwise", cap=500):
    """Liệt kê mọi lời giải qua SAT: giải, chặn σ, lặp (đếm mô hình chiếu lên biến chính)."""
    enc = p.encode(amo)
    clauses = [list(c) for c in enc.cnf.clauses]
    out = []
    while len(out) < cap:
        r = DPLL(enc.cnf.num_vars, clauses).solve()
        if not r.sat:
            break
        sol = p.decode(enc, r.model)
        assert p.verify(sol)
        out.append(sol)
        clauses.append([-x for x in p.solution_literals(enc, sol)])
    return out


def brute_sudoku4(grid):
    cells = [(r, c) for r in range(4) for c in range(4) if not grid[r][c]]
    p = Sudoku(grid)
    sols = []
    for vals in product(range(1, 5), repeat=len(cells)):
        g = [row[:] for row in grid]
        for (r, c), v in zip(cells, vals, strict=True):
            g[r][c] = v
        if p.verify(g):
            sols.append(g)
    return sols


GRID4 = [[1, 2, 3, 4], [3, 4, 1, 2], [2, 1, 4, 3], [4, 3, 2, 1]]


@settings(max_examples=25, deadline=None)
@given(st.lists(st.booleans(), min_size=16, max_size=16), st.sampled_from(["pairwise", "sequential"]))
def test_sudoku4_bijection(mask, amo):
    # giữ ít nhất 8 gợi ý để vét cạn nhanh
    grid = [[GRID4[r][c] if mask[r * 4 + c] or (r * 4 + c) % 2 else 0 for c in range(4)] for r in range(4)]
    sat = sorted(map(str, all_models_projected(Sudoku(grid), amo)))
    brute = sorted(map(str, brute_sudoku4(grid)))
    assert sat == brute


def test_sudoku4_empty_has_288_grids():
    assert len(all_models_projected(Sudoku([[0] * 4 for _ in range(4)]), cap=400)) == 288


def brute_nonogram(p):
    sols = []
    for bits in product([0, 1], repeat=p.h * p.w):
        img = [list(bits[r * p.w:(r + 1) * p.w]) for r in range(p.h)]
        if p.verify(img):
            sols.append(img)
    return sols


@settings(max_examples=30, deadline=None)
@given(st.integers(2, 4).flatmap(lambda h: st.integers(2, 4).flatmap(
    lambda w: st.lists(st.lists(st.integers(0, 1), min_size=w, max_size=w), min_size=h, max_size=h))))
def test_nonogram_bijection(img):
    p = Nonogram.from_image(img)
    assert p.verify(img)
    assert sorted(map(str, all_models_projected(p))) == sorted(map(str, brute_nonogram(p)))
    # biến phụ là hàm của biến chính: số mô hình đầy đủ = số lời giải
    enc = p.encode()
    full_models = []
    clauses = [list(c) for c in enc.cnf.clauses]
    while True:
        r = DPLL(enc.cnf.num_vars, clauses).solve()
        if not r.sat:
            break
        full_models.append(r.model)
        clauses.append([-v if r.model[v] else v for v in range(1, enc.cnf.num_vars + 1)])
    assert len(full_models) == len(brute_nonogram(p))


def brute_star(p):
    sols = []
    n = p.n
    for bits in product([0, 1], repeat=n * n):
        if sum(bits) != n * p.k:
            continue
        g = [list(bits[r * n:(r + 1) * n]) for r in range(n)]
        if p.verify(g):
            sols.append(g)
    return sols


@pytest.mark.parametrize("seed", range(6))
@pytest.mark.parametrize("amo", ["sequential", "pairwise"])
def test_starbattle_bijection(seed, amo):
    rng = random.Random(seed)
    n = 4
    # vùng: 4 dải ngang bị xáo một chút nhưng vẫn liên thông
    regs = [[r for _ in range(n)] for r in range(n)]
    for _ in range(3):
        r, c = rng.randrange(1, n), rng.randrange(n)
        regs[r][c] = regs[r - 1][c]
        try:
            StarBattle(regs)
        except PuzzleError:
            regs[r][c] = r
    p = StarBattle(["".join("ABCD"[x] for x in row) for row in regs])
    assert sorted(map(str, all_models_projected(p, amo))) == sorted(map(str, brute_star(p)))


def test_kakuro_small_bijection():
    p = Kakuro([["#", "16\\", "4\\"], ["\\12", ".", "."], ["\\8", ".", "."]])
    sols = all_models_projected(p)
    assert sols == [[[0, 0, 0], [0, 9, 3], [0, 7, 1]]]
    for amo in ("pairwise", "sequential"):
        assert solve(p, amo=amo).status == "unique"
    brute = []
    for a, b, c, d in product(range(1, 10), repeat=4):
        g = [[0, 0, 0], [0, a, b], [0, c, d]]
        if p.verify(g):
            brute.append(g)
    assert brute == sols


def test_parsing_and_errors():
    s = Sudoku.parse("1...|.2..\n..3.\n...4")
    assert s.size == 4 and s.clues == 4 and s.to_string() == "1....2....3....4"
    assert Sudoku.parse("." * 256).size == 16
    for bad in ["123", "1" * 80 + "x", "Z" * 16]:
        with pytest.raises(PuzzleError):
            Sudoku.parse(bad)
    for bad_grid in [[[1, 2], [3, 4]] * 0, [[0] * 3] * 3, [[0, 0, 0, 0]] * 3 + [[0, 0, 0]], [[9] * 4] * 4,
                     [["a"] * 4] * 4]:
        with pytest.raises(PuzzleError):
            Sudoku(bad_grid)
    assert Sudoku([[1, 1, 0, 0], [0] * 4, [0] * 4, [0] * 4]).conflicts() == [(0, 0), (0, 1)]
    assert not Sudoku([[0] * 4] * 4).verify([[1]])
    assert not Sudoku([[0] * 4] * 4).verify(None)
    assert not Sudoku([[1] + [0] * 3] + [[0] * 4] * 3).verify([[2, 1, 3, 4]] * 4)
    with pytest.raises(PuzzleError):
        Nonogram([], [[1]])
    with pytest.raises(PuzzleError):
        Nonogram([[1]], [[2]])
    with pytest.raises(PuzzleError):
        Nonogram([["x"]], [[1]])
    with pytest.raises(PuzzleError):
        Nonogram([[-1]], [[1]])
    with pytest.raises(PuzzleError):
        Nonogram([[3]], [[1], [1]])
    n = Nonogram.parse_non("title x\nrows\n1\n0\n\ncolumns\n1\n0\ngoal 10")
    assert n.rows == [[1], []] and n.cols == [[1], []]
    assert not n.verify([[1]]) and not n.verify(None) and n.verify([[1, 0], [0, 0]])
    with pytest.raises(PuzzleError):
        StarBattle(["AB", "A"])
    with pytest.raises(PuzzleError):
        StarBattle(["AAAA", "AAAA", "BBBB", "CCCC"])
    with pytest.raises(PuzzleError):
        StarBattle(["ABAB", "CCCC", "DDDD", "DDDD"])  # đủ 4 nhãn nhưng A, B không liên thông
    with pytest.raises(PuzzleError):
        StarBattle(["AAAA", "BBBB", "CCCC", "DDDD"], k=3)
    sb = StarBattle(["AAAA", "BBBB", "CCCC", "DDDD"])
    assert not sb.verify(None) and not sb.verify([[1, 0, 0, 0]] * 4)
    assert not sb.verify([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1], [0, 0, 1, 0]])  # kề chéo
    for bad in [[["#", "x"]], [[".", "#"]], [["\\a", "."]], [["\\30", ".", "."]], [["#"], ["#", "#"]], []]:
        with pytest.raises(PuzzleError):
            Kakuro(bad)
    k = Kakuro([["#", "16\\", "4\\"], ["\\12", ".", "."], ["\\8", ".", "."]])
    assert not k.verify(None) and not k.verify([[0] * 3] * 3)
    assert not k.verify([[0, 0, 0], [0, 9, 3], [0, 7, 2]])


def test_from_dict():
    assert from_dict({"kind": "sudoku", "text": "." * 16}).kind == "sudoku"
    assert from_dict({"kind": "sudoku", "grid": [[0] * 4] * 4}).kind == "sudoku"
    assert from_dict({"kind": "nonogram", "non": "rows\n1\ncolumns\n1\n"}).kind == "nonogram"
    assert from_dict({"kind": "nonogram", "rows": [[1]], "cols": [[1]]}).to_dict()["rows"] == [[1]]
    assert from_dict({"kind": "starbattle", "regions": ["AAAA", "BBBB", "CCCC", "DDDD"]}).to_dict()["k"] == 1
    assert from_dict({"kind": "kakuro", "grid": [["#", "3\\"], ["\\3", "."]]}).to_dict()["kind"] == "kakuro"
    for bad in [None, {"kind": "chess"}, {"kind": "sudoku"}, {"kind": "starbattle", "regions": ["A"], "k": "x"},
                {"kind": "nonogram", "rows": 5, "cols": [[1]]}]:
        with pytest.raises(PuzzleError):
            from_dict(bad)  # type: ignore[arg-type]


def test_line_runs_and_diff():
    assert line_runs([1, 1, 0, 1, 0, 0, 1]) == [2, 1, 1]
    assert line_runs([]) == []
    assert diff_cells([[1, 2]], [[1, 3]]) == [(0, 1)]


def test_describe_literals():
    s = Sudoku.parse("." * 16)
    enc = s.encode()
    assert "hàng 1, cột 1" in s.describe_literal(enc, 1)
    assert s.describe_literal(enc, enc.cnf.fresh()) is None
    n = Nonogram([[1]], [[1]])
    e = n.encode()
    assert "tô đen" in n.describe_literal(e, 1) and n.describe_literal(e, 2) is None
    sb = StarBattle(["AAAA", "BBBB", "CCCC", "DDDD"])
    e2 = sb.encode()
    assert "có sao" in sb.describe_literal(e2, 1) and sb.describe_literal(e2, e2.cnf.num_vars) is None
    k = Kakuro([["#", "3\\"], ["\\3", "."]])
    e3 = k.encode()
    assert "là" in k.describe_literal(e3, 1) and k.describe_literal(e3, e3.cnf.num_vars) is None
    from puzzlesat.puzzles.base import Puzzle
    assert Puzzle.describe_literal(k, e3, 1) is not None
    assert Puzzle.describe_literal(k, e3, e3.cnf.fresh()) is None
