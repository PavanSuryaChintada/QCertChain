"""Task 6: how far greedy falls short of the exhaustive optimum (R14)."""
from interdict.types import Problem

from paper.maths import GREEDY_BOUND
from paper.runs import greedy_ratio


def test_textbook_trap_gives_seven_eighths():
    # A is the biggest node, so greedy takes it first and can then add only 2; B + C together cover 8
    deps = {}
    for d, nodes in {1: "AB", 2: "AB", 3: "AC", 4: "AC", 5: "A", 6: "B", 7: "B", 8: "C", 9: "C"}.items():
        deps[f"d{d}"] = frozenset(nodes)
    p = Problem(("A", "B", "C"), deps, {d: 1.0 for d in deps}, 2)
    assert greedy_ratio.ratio(p) == 0.875


def test_ratio_is_one_when_nothing_can_be_covered():
    p = Problem(("A",), {"d1": frozenset({"Z"})}, {"d1": 1.0}, 1)
    assert greedy_ratio.ratio(p) == 1.0


def test_every_ratio_respects_the_guarantee():
    r = greedy_ratio.run(n_instances=20)
    assert len(r["instances"]) == 20
    assert {i["family"] for i in r["instances"]} == {"campaign", "uniform random"}
    for i in r["instances"]:
        assert GREEDY_BOUND <= i["ratio"] <= 1.0
    for fam in ("campaign", "uniform random"):
        f = r["families"][fam]
        assert f["min"] <= f["mean"] <= 1.0 and 0.0 <= f["share_optimal"] <= 1.0
