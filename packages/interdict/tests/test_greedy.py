from interdict.solvers.greedy import solve_greedy
from interdict.types import Problem


def test_zero_budget_picks_nothing():
    p = Problem(("a",), {"d1": frozenset({"a"})}, {"d1": 1.0}, 0)
    assert solve_greedy(p) == []


def test_ties_break_on_node_id():
    p = Problem(("b", "a"), {"d1": frozenset({"a"}), "d2": frozenset({"b"})}, {"d1": 1.0, "d2": 1.0}, 1)
    assert solve_greedy(p) == ["a"]


def test_stops_when_no_node_adds_coverage():
    p = Problem(("a", "b", "c"), {"d1": frozenset({"a", "b"})}, {"d1": 1.0}, 3)
    assert solve_greedy(p) == ["a"]
