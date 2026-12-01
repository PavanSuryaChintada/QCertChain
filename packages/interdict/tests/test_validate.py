import pytest

from interdict.types import Problem
from interdict.validate import PlanInvalid, validate

P = Problem(("a", "b", "c"), {"d1": frozenset({"a"}), "d2": frozenset({"b"}), "d3": frozenset({"a", "c"})},
            {"d1": 1.0, "d2": 1.0, "d3": 2.0}, 2)


def test_duplicate_targets_are_rejected():
    with pytest.raises(PlanInvalid, match="duplicate"):
        validate(P, ["a", "a"])


def test_over_budget_is_rejected():
    with pytest.raises(PlanInvalid, match="exceed budget"):
        validate(P, ["a", "b", "c"])


def test_unknown_target_is_rejected():
    with pytest.raises(PlanInvalid, match="not in the problem"):
        validate(P, ["a", "zz"])


def test_valid_plan_returns_killed_domains():
    assert validate(P, ["a"]) == {"d1", "d3"}
