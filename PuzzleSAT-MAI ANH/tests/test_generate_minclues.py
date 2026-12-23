"""Sinh câu đố (T4) và câu đố ít gợi ý (T6): duy nhất, tối tiểu theo bao hàm, kiểm chứng độc lập."""

import random
from itertools import product

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pysat.solvers import Minisat22

from puzzlesat import native
from puzzlesat.backtrack import solve_sudoku_mrv
from puzzlesat.generate import (
    generate_nonogram, generate_starbattle, generate_sudoku, is_unique_sudoku, minimize_sudoku, random_full_grid,
)
from puzzlesat.minclues import (
    HittingSearch, _cells, _mask, fewest_clues, find_puzzle_with_k_clues, minimal_sets, seed_unavoidable,
)
from puzzlesat.puzzles import Sudoku

from .conftest import SUDOKU17


def pysat_count(p, cap=2):
    """Đếm lời giải bằng MiniSat (PySAT) – bộ giải độc lập để kiểm chứng (R1, N2)."""
    enc = p.encode()
    n = 0
    with Minisat22(bootstrap_with=enc.cnf.clauses) as s:
        while n < cap and s.solve():
            n += 1
            model = set(x for x in s.get_model() if x > 0)
            s.add_clause([-v if v in model else v for v in enc.primary])
    return n


@pytest.mark.parametrize("seed", range(4))
def test_generated_sudoku_unique_and_minimal(seed):
    g = generate_sudoku(3, None, seed)
    p = g.puzzle
    assert pysat_count(p) == 1
    assert p.verify(g.solution)
    for r in range(9):
        for c in range(9):
            if p.grid[r][c]:
                q = [row[:] for row in p.grid]
                q[r][c] = 0
                assert not is_unique_sudoku(q)  # tối tiểu theo bao hàm (T4)


def test_generated_levels():
    g1 = generate_sudoku(3, 1, 5)
    assert g1.level == 1
    g2 = generate_sudoku(2, 2, 0, tries=3)
    assert g2.puzzle.size == 4
    g3 = generate_sudoku(3, 3, 1, tries=2)  # cấp 3 hiếm: trả về câu đố gần nhất
    assert g3.level in (2, 3, 4)


@pytest.mark.parametrize("seed", range(3))
def test_generated_nonogram_and_starbattle(seed):
    n = generate_nonogram(8, 8, seed=seed)
    assert pysat_count(n.puzzle) == 1 and n.puzzle.verify(n.solution)
    s = generate_starbattle(6 + seed, seed=seed)
    assert pysat_count(s.puzzle) == 1 and s.puzzle.verify(s.solution)
    with pytest.raises(ValueError):
        generate_starbattle(3)


def test_minimize_respects_start():
    rng = random.Random(1)
    full = random_full_grid(2, rng)
    start = [row[:] for row in full]
    start[0][0] = 0
    puz, removed = minimize_sudoku(full, rng, start=start)
    assert puz[0][0] == 0 and (0, 0) not in removed and is_unique_sudoku(puz)


# ------------------------------------------------------------------ T6 trên 4×4: liệt kê đủ mọi lưới
ALL4 = solve_sudoku_mrv([[0] * 4 for _ in range(4)], limit=0)[0]


@settings(max_examples=150, deadline=None)
@given(st.integers(0, 287), st.lists(st.booleans(), min_size=16, max_size=16))
def test_t6_hitting_characterisation(gi, mask):
    G = ALL4[gi]
    S = [(r, c) for r in range(4) for c in range(4) if mask[r * 4 + c]]
    # họ D(G, G') với mọi lưới G' ≠ G: mọi tập không thể tránh đều chứa một tập trong họ này
    family = [_mask([(r, c) for r in range(4) for c in range(4) if H[r][c] != G[r][c]], 4) for H in ALL4 if H != G]
    hits_all = all(m & _mask(S, 4) for m in family)
    puzzle = [[G[r][c] if (r, c) in S else 0 for c in range(4)] for r in range(4)]
    assert hits_all == is_unique_sudoku(puzzle)


def test_minimal_sets_and_cells():
    assert minimal_sets([0b111, 0b011, 0b110, 0b011]) == [0b011, 0b110]
    assert _cells(0b1010) == [1, 3]


def test_python_hitting_search_4x4_exhaustive():
    G = ALL4[0]
    seeds = seed_unavoidable(G, max_digits=2)
    assert seeds and all(m.bit_count() >= 4 for m in seeds)
    best = None
    for k in range(1, 8):
        r = find_puzzle_with_k_clues(G, k, 30, seeds, use_native=False)
        assert r.exhausted
        if r.found:
            best = r
            break
    assert best is not None and best.puzzle is not None
    # đối chứng vét cạn: không có câu đố nào ít gợi ý hơn
    cells = [(r, c) for r in range(4) for c in range(4)]
    for k in range(1, best.clues):
        for bits in product([0, 1], repeat=16):
            if sum(bits) != k:
                continue
            q = [[G[r][c] if bits[r * 4 + c] else 0 for c in range(4)] for r in range(4)]
            assert not is_unique_sudoku(q)
    assert is_unique_sudoku(best.puzzle) and len(cells) == 16


def test_fewest_clues_4x4_proves_optimum():
    r = fewest_clues(ALL4[17], time_limit=30, use_native=False)
    assert r.exhausted and r.clues == 4 and is_unique_sudoku(r.puzzle)


def test_hitting_search_timeout():
    G = solve_sudoku_mrv(Sudoku.parse(SUDOKU17[3]).grid, 1, hidden=True)[0][0]
    hs = HittingSearch(G, seed_unavoidable(G, max_digits=2), 17, deadline=0.0)
    hs.nodes = 1023
    hs.run()
    assert hs.timed_out and hs.result is None


@pytest.mark.skipif(not native.available(), reason="cần trình biên dịch C")
def test_native_hitting_search_finds_small_puzzle():
    G = native.solve9(Sudoku.parse(SUDOKU17[0]).grid, 1)[0][0]
    r = find_puzzle_with_k_clues(G, 21, 60)
    assert r.found and r.clues <= 21 and pysat_count(Sudoku(r.puzzle)) == 1
    r2 = fewest_clues(G, time_limit=3)
    assert r2.clues <= 24 and is_unique_sudoku(r2.puzzle)
    ret, mask, stats = native.hitting_search(G, 10, [], 5)
    assert ret in (0, -1, -2) and stats[0] > 0
