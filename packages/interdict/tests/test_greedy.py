from interdict.solvers.greedy import solve_greedy
from interdict.types import Problem


def test_zero_budget_picks_nothing():
    p = Problem(("a",), {"d1": frozenset({"a"})}, {"d1": 1.0}, 0)
    assert solve_greedy(p) == []
