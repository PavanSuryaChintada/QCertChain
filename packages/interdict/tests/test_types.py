from interdict.types import Plan, Problem


def test_coverage_pct_is_zero_with_no_domains():
    p = Plan(backend="greedy", targets=[], killed=set(), objective=0.0, domains_total=0, solve_ms=0, valid=True)
    assert p.coverage_pct == 0.0


def test_coverage_pct_rounds_to_two_places():
    p = Plan(backend="greedy", targets=["a"], killed={"d1"}, objective=1.0, domains_total=3, solve_ms=0, valid=True)
    assert p.coverage_pct == 33.33
