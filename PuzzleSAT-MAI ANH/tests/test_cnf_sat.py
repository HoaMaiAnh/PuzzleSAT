"""Kiểm thử mã hóa ràng buộc lực lượng (T2) và bộ giải DPLL (T3) – đối chứng vét cạn + Hypothesis."""

from itertools import product
from math import comb

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from puzzlesat.cnf import (
    CNF, alo, amo_pairwise, amo_sequential, atleast_k, atmost_k_naive, atmost_k_sequential, evaluate,
    exactly_k, exactly_one, parse_dimacs,
)
from puzzlesat.sat import DPLL, brute_force_models, solve


def satisfiable_with_aux(f: CNF, clauses, xs, values) -> bool:
    """∃ gán biến phụ để ``clauses`` đúng khi ``xs`` mang ``values`` (dùng DPLL với giả thiết)."""
    assumptions = [x if v else -x for x, v in zip(xs, values, strict=True)]
    return DPLL(f.num_vars, clauses).solve(assumptions).sat


@pytest.mark.parametrize("n", range(1, 8))
def test_amo_sequential_exact_semantics(n):
    f = CNF()
    xs = [f.fresh() for _ in range(n)]
    clauses = amo_sequential(f, xs)
    if n >= 2:
        assert len(clauses) == 3 * n - 4
        assert f.num_vars == n + n - 1
    for values in product([False, True], repeat=n):
        assert satisfiable_with_aux(f, clauses, xs, values) == (sum(values) <= 1)


@pytest.mark.parametrize("n", range(1, 8))
def test_amo_pairwise_semantics_and_size(n):
    xs = list(range(1, n + 1))
    clauses = amo_pairwise(xs)
    assert len(clauses) == comb(n, 2)
    for values in product([False, True], repeat=n):
        a = {x: v for x, v in zip(xs, values, strict=True)}
        assert evaluate(clauses, a) == (sum(values) <= 1)


@settings(max_examples=60, deadline=None)
@given(n=st.integers(1, 7), k=st.integers(0, 7))
def test_atmost_k_sequential_semantics(n, k):
    f = CNF()
    xs = [f.fresh() for _ in range(n)]
    clauses = atmost_k_sequential(f, xs, k)
    for values in product([False, True], repeat=n):
        assert satisfiable_with_aux(f, clauses, xs, values) == (sum(values) <= k)


@settings(max_examples=40, deadline=None)
@given(n=st.integers(1, 6), k=st.integers(0, 6), seq=st.booleans())
def test_exactly_and_atleast(n, k, seq):
    f = CNF()
    xs = [f.fresh() for _ in range(n)]
    ex = exactly_k(f, xs, k, sequential=seq)
    al = atleast_k(f, xs, k, sequential=seq)
    for values in product([False, True], repeat=n):
        assert satisfiable_with_aux(f, ex, xs, values) == (sum(values) == k)
        assert satisfiable_with_aux(f, al, xs, values) == (sum(values) >= k)


def test_naive_and_edge_cases():
    assert atmost_k_naive([1, 2, 3], 1) == amo_pairwise([1, 2, 3])
    assert atmost_k_naive([1], -1) == [[]]
    f = CNF()
    xs = [f.fresh() for _ in range(3)]
    assert atmost_k_sequential(f, xs, -1) == [[]]
    assert atmost_k_sequential(f, xs, 0) == [[-1], [-2], [-3]]
    assert atmost_k_sequential(f, xs, 5) == []
    assert alo(xs) == [xs]
    assert len(exactly_one(f, xs, "sequential")) == 1 + 3 * 3 - 4
    with pytest.raises(ValueError):
        exactly_one(f, xs, "magic")


def test_cnf_naming_and_dimacs_roundtrip():
    f = CNF()
    a, b = f.var("a"), f.var("b")
    assert f.var("a") == a and f.has("b") and f.name_of(-b) == "b" and f.named() == {"a": 1, "b": 2}
    f.add([a, -b])
    f.extend([[b]])
    with pytest.raises(ValueError):
        f.add([0])
    with pytest.raises(ValueError):
        f.add([99])
    g = parse_dimacs("c chú thích\n" + f.to_dimacs() + "%\n")
    assert g.clauses == f.clauses and g.num_vars == 2
    assert parse_dimacs("p cnf 3 1\n1 -3").clauses == [[1, -3]]
    with pytest.raises(ValueError):
        parse_dimacs("p dnf 1 1\n")


cnf_strategy = st.integers(1, 8).flatmap(
    lambda n: st.tuples(
        st.just(n),
        st.lists(st.lists(st.integers(1, n).flatmap(lambda v: st.sampled_from([v, -v])), min_size=0, max_size=4),
                 max_size=25),
    )
)


@settings(max_examples=300, deadline=None)
@given(cnf_strategy)
def test_dpll_agrees_with_brute_force(data):
    n, clauses = data
    models = brute_force_models(n, clauses)
    r = solve(n, clauses)
    assert r.sat == bool(models)
    if r.sat:
        assert evaluate(clauses, r.model)


@settings(max_examples=100, deadline=None)
@given(cnf_strategy, st.lists(st.integers(1, 8), max_size=3))
def test_dpll_assumptions(data, assume_vars):
    n, clauses = data
    assumptions = [v for v in assume_vars if v <= n]
    models = [m for m in brute_force_models(n, clauses) if all(m[v] for v in assumptions)]
    r = DPLL(n, clauses).solve(assumptions)
    assert r.sat == bool(models)


def test_dpll_misc():
    assert not solve(1, [[]]).sat
    assert not solve(1, [[1], [-1]]).sat
    assert solve(2, [[1, -1], [2]]).true_vars() == {2}
    with pytest.raises(ValueError):
        DPLL(1, [[2]])
    with pytest.raises(ValueError):
        brute_force_models(21, [])
    d = DPLL(2, [[1, 2], [-1, 2]])
    assert d.start([-2]) is False
    assert d.start() and d.assume(1) and d.value(2) == 1 and d.assume(2) and not d.assume(-1)
    d.backtrack(0)
    assert d.value(1) == 0
    assert DPLL(1, [[]]).start() is False
    assert DPLL(1, [[1]]).start([-1]) is False


# ------------------------------------------------------------------ CDCL (mở rộng)
from puzzlesat.cdcl import CDCL, luby  # noqa: E402


@settings(max_examples=400, deadline=None)
@given(cnf_strategy)
def test_cdcl_agrees_with_brute_force(data):
    n, clauses = data
    models = brute_force_models(n, clauses)
    r = CDCL(n, clauses).solve()
    assert r.sat == bool(models)
    if r.sat:
        assert evaluate(clauses, r.model)


def test_cdcl_misc():
    assert [luby(i) for i in range(1, 16)] == [1, 1, 2, 1, 1, 2, 4, 1, 1, 2, 1, 1, 2, 4, 8]
    assert not CDCL(1, [[]]).solve().sat
    assert not CDCL(1, [[1], [-1]]).solve().sat
    assert CDCL(2, [[1, -1], [2]]).solve().true_vars() == {2}
    with pytest.raises(ValueError):
        CDCL(1, [[2]])
    # nguyên lý chuồng bồ câu 6 → 5: không thỏa được, cần nhiều xung đột
    p, h = 6, 5
    var = lambda i, j: i * h + j + 1  # noqa: E731
    php = [[var(i, j) for j in range(h)] for i in range(p)]
    php += [[-var(i, j), -var(k, j)] for j in range(h) for i in range(p) for k in range(i + 1, p)]
    r = CDCL(p * h, php).solve()
    assert not r.sat and r.stats.conflicts > 0
    with pytest.raises(TimeoutError):
        CDCL(p * h, php).solve(max_conflicts=5)
    s = CDCL(2, [[1, 2]])
    s.activity[1] = 1e101
    s._bump(1)  # chuẩn hóa điểm khi tràn
    assert s.activity[1] < 1e100 and s.solve().sat
