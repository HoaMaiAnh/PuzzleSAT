"""T7: quy dẫn hoàn thiện hình vuông Latinh → Sudoku bảo toàn số cách hoàn thiện (vét cạn n = 2, 3)."""

from itertools import product

from hypothesis import given, settings
from hypothesis import strategies as st

from puzzlesat.backtrack import solve_sudoku_mrv
from puzzlesat.puzzles import Sudoku
from puzzlesat.reduction import latin_to_sudoku, sudoku_to_latin


def latin_completions(L):
    n = len(L)
    holes = [(i, j) for i in range(n) for j in range(n) if L[i][j] is None]
    out = []
    for vals in product(range(n), repeat=len(holes)):
        M = [list(r) for r in L]
        for (i, j), v in zip(holes, vals, strict=True):
            M[i][j] = v
        if all(len(set(r)) == n for r in M) and all(len({M[i][j] for i in range(n)}) == n for j in range(n)):
            out.append(M)
    return out


@settings(max_examples=120, deadline=None)
@given(st.integers(2, 3).flatmap(lambda n: st.lists(
    st.lists(st.one_of(st.none(), st.integers(0, n - 1)), min_size=n, max_size=n), min_size=n, max_size=n)))
def test_reduction_preserves_completions(L):
    n = len(L)
    g = latin_to_sudoku(L)
    p = Sudoku(g)
    sols = solve_sudoku_mrv(g, limit=0)[0] if not p.conflicts() else []
    lat = latin_completions(L)
    assert len(sols) == len(lat)
    assert sorted(map(str, (sudoku_to_latin(s, n) for s in sols))) == sorted(map(str, lat))
