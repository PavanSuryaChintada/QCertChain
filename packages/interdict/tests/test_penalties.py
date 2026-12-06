from interdict.penalties import penalties


def test_budget_penalty_exceeds_total_weight():
    lam1, lam2 = penalties({"d1": 1.0, "d2": 2.5})
    assert lam1 == 3.0
    assert lam2 == 4.2 and lam2 > 3.5


def test_empty_weights_give_zero_penalties():
    assert penalties({}) == (0.0, 0.0)
