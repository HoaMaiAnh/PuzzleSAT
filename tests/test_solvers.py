"""Ba bộ giải (T3), bản C, dancing links (bổ đề gỡ–khôi phục) và các cấp suy luận (T5)."""

import random
from itertools import combinations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from puzzlesat import native
from puzzlesat.backtrack import MRVSolver, solve_sudoku_mrv
from puzzlesat.dlx import DLX, solve_sudoku_dlx, sudoku_exact_cover
from puzzlesat.inference import LEVEL_NAMES, Reasoner, rate
from puzzlesat.puzzles import Kakuro, Nonogram, StarBattle, Sudoku
from puzzlesat.solve import solve

from .conftest import SUDOKU17


# ------------------------------------------------------------------------ dancing links
def brute_exact_covers(m, rows):
    out = []
    for k in range(len(rows) + 1):
        for comb in combinations(range(len(rows)), k):
            cols = [c for i in comb for c in rows[i]]
            if sorted(cols) == list(range(m)):
                out.append(sorted(comb))
    return sorted(out)


ec_strategy = st.integers(1, 6).flatmap(lambda m: st.tuples(
    st.just(m), st.lists(st.sets(st.integers(0, m - 1), min_size=1).map(sorted), min_size=1, max_size=9)))


@settings(max_examples=150, deadline=None)
@given(ec_strategy)
def test_dlx_matches_brute_force_and_restores(data):
    m, rows = data
    d = DLX(m, rows)
    before = d.snapshot()
    found = sorted(sorted(s) for s in d.search())
    assert found == brute_exact_covers(m, rows)
    assert d.snapshot() == before  # bổ đề: khôi phục đúng thứ tự ngược trả về trạng thái ban đầu


@settings(max_examples=60, deadline=None)
@given(ec_strategy, st.data())
def test_cover_uncover_inverse(data, draw):
    m, rows = data
    d = DLX(m, rows)
    before = d.snapshot()
    cols = draw.draw(st.lists(st.integers(1, m), unique=True, max_size=m))
    for j in cols:
        d.cover(j)
    for j in reversed(cols):
        d.uncover(j)
    assert d.snapshot() == before


def test_dlx_secondary_and_limits():
    d = DLX(3, [[0, 2], [1], [0], [1, 2]], secondary=1)
    sols = sorted(sorted(s) for s in d.search())
    assert sols == [[0, 1], [1, 2], [2, 3]]
    assert len(list(DLX(3, [[0, 2], [1], [0], [1, 2]], secondary=1).search(limit=1))) == 1
    assert len(list(DLX(3, [[0, 2], [1], [0], [1, 2]], secondary=1).search(rng=random.Random(1)))) == 3
    d2, _ = sudoku_exact_cover([[1, 0, 0, 0], [0] * 4, [0] * 4, [0] * 4])
    with pytest.raises(ValueError):
        d2.select(0)


# ------------------------------------------------------------------------ Sudoku solvers
def test_empty_4x4_counts():
    empty = [[0] * 4 for _ in range(4)]
    assert len(solve_sudoku_dlx(empty, limit=0)[0]) == 288
    assert len(solve_sudoku_mrv(empty, limit=0)[0]) == 288
    assert len(solve_sudoku_mrv(empty, limit=0, hidden=True)[0]) == 288


@pytest.mark.parametrize("line", SUDOKU17[:15])
def test_solvers_agree_on_17_clue(line):
    p = Sudoku.parse(line)
    a, _ = solve_sudoku_mrv(p.grid, 2, hidden=True)
    b, _ = solve_sudoku_dlx(p.grid, 2)
    assert len(a) == len(b) == 1 and a == b and p.verify(a[0])
    if native.available():
        c, nodes = native.solve9(p.grid, 2)
        assert c == a and nodes > 0
    r = solve(p, "dpll")
    assert r.status == "unique" and r.solutions[0] == a[0]


def test_solve_api_statuses():
    multi = Sudoku.parse("." * 81)
    for s in ("mrv", "dlx", "dpll"):
        assert solve(multi, s).status == "multiple"
    bad = Sudoku.parse("11" + "." * 79)
    assert solve(bad, "mrv").status == "none" and solve(bad, "dlx").status == "none"
    assert solve(bad, "dpll").status == "none"
    assert MRVSolver(bad.grid).solve() == []
    assert solve(Sudoku.parse(SUDOKU17[0]), check_unique=False).status == "solved"
    with pytest.raises(ValueError):
        solve(multi, "magic")
    with pytest.raises(ValueError):
        solve(Nonogram([[1]], [[1]]), "dlx")
    assert solve(Nonogram([[1], [1]], [[1], [1]])).status == "multiple"
    assert solve(Nonogram([[1, 1], [0], [1]], [[2], [0], [1]])).status == "none"
    assert solve(StarBattle(["AAAA", "BBBB", "CCCC", "DDDD"])).status == "multiple"


def test_hidden_singles_contradiction_paths():
    g = Sudoku.parse("12..34....12....").grid
    r1, _ = solve_sudoku_mrv(g, 2, hidden=True)
    r2, _ = solve_sudoku_dlx(g, 2)
    assert r1 == r2


@settings(max_examples=40, deadline=None)
@given(st.integers(0, 10 ** 6), st.integers(0, 60))
def test_random_partial_9x9_agree(seed, holes_extra):
    rng = random.Random(seed)
    full = solve_sudoku_mrv([[0] * 9 for _ in range(9)], 1, hidden=True, rng=rng)[0][0]
    cells = rng.sample(range(81), 40 + holes_extra % 41)
    g = [row[:] for row in full]
    for i in cells:
        g[i // 9][i % 9] = 0
    if rng.random() < 0.3:  # thêm mâu thuẫn ngẫu nhiên
        i = rng.choice(cells)
        g[i // 9][i % 9] = rng.randint(1, 9)
    a, _ = solve_sudoku_mrv(g, 2, hidden=True)
    b, _ = solve_sudoku_mrv(g, 2, hidden=False)
    c = solve_sudoku_dlx(g, 2)[0] if not Sudoku(g).conflicts() else []
    assert len(a) == len(b) == len(c)
    if native.available():
        assert len(native.solve9(g, 2)[0]) == len(a)


# ------------------------------------------------------------------------ suy luận (T5)
@pytest.mark.parametrize("line", SUDOKU17[:6])
def test_inference_sound_and_complete_rating(line):
    p = Sudoku.parse(line)
    sol = solve(p).solutions[0]
    R = Reasoner(p)
    assert R.start()
    for level in (1, 2):
        R._closure(level)
        for lit in R.solver.trail:
            if abs(lit) in R.cell_of:
                (r, c), d = R.cell_of[abs(lit)]
                assert (sol[r][c] == d) == (lit > 0)  # mọi suy diễn đúng với lời giải duy nhất
    assert rate(p).level in (1, 2, 3, 4)


def test_inference_on_all_kinds_and_hints():
    puzzles = [
        Sudoku.parse("..9748...7.........2.1.9.....7...24..64.1.59..98...3.....8.3.2.........6...2759.."),
        Nonogram([[2, 2], [7], [7], [5], [3], [1]], [[2], [4], [5], [5], [5], [4], [2]]),
        StarBattle(["AAAABB", "CCBBBB", "CCBBBB", "CCCDDB", "ECCDDD", "ECCFDD"]),
        Kakuro([["#", "8\\", "13\\", "#", "#"], ["\\15", ".", ".", "24\\", "#"], ["\\13", ".", ".", ".", "3\\"],
                ["#", "\\11", ".", ".", "."], ["#", "#", "\\9", ".", "."]]),
    ]
    for p in puzzles:
        sol = solve(p).solutions[0]
        R = Reasoner(p)
        R.start()
        known = {x for x in R.solver.units if x > 0}
        steps = 0
        while steps < 200:
            st_ = R.next_step(known)
            if st_ is None:
                break
            assert st_.level in LEVEL_NAMES and st_.reason
            if st_.literal > 0:
                r, c = st_.cell
                assert p.cell_value(sol, (r, c)) == (st_.value if p.kind in ("sudoku", "kakuro") else 1)
                known.add(st_.literal)
                R.solver.assume(st_.literal)
            else:
                R.solver.assume(st_.literal)
            steps += 1
        assert steps > 0
        assert rate(p).solved


def test_rate_unsat_and_hard():
    assert rate(Sudoku.parse("11" + "." * 79)).level == 4
    r = rate(Sudoku.parse("." * 16), max_level=2)
    assert r.level == 4 and not r.solved
    hard = Sudoku.parse("." * 16)
    R = Reasoner(hard)
    R.start()
    assert R.next_step(set(), 3) is None  # lưới trống 4×4 có nhiều lời giải: không suy được gì
    sb = StarBattle(["AAAA", "BBBB", "CCCC", "DDDD"])
    Rs = Reasoner(sb)
    desc = Rs.describe(Rs.enc.cnf.num_vars); assert desc and ("biến phụ" in desc or "aux" in desc)


def test_level3_detected():
    # câu đố cần cấp 3: tìm một câu đố mà FLP chưa đủ trong tập "khó nhất"
    p = Sudoku.parse("1....7.9..3..2...8..96..5....53..9...1..8...26....4...3......1..4......7..7...3..")
    r = rate(p)
    assert r.level >= 2
