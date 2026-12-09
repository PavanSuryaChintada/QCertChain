"""Task 7: QAOA against the exact optimum as the qubit count grows (R15)."""
import pytest

pytestmark = pytest.mark.quantum


def test_one_size_gives_a_warm_and_a_standard_row():
    import interdict.solvers.qaoa as q

    from paper.runs import qaoa_qubits
    r = qaoa_qubits.run(sizes=(4,), seeds=(1,))
    rows = r["rows"]
    assert sorted(x["start"] for x in rows) == ["standard", "warm"]
    for x in rows:
        assert x["qubits"] == 4
        assert 0 <= x["ratio"] <= 1 and x["ms"] > 0
    assert q.WARM_EPS == 0.25  # the standard run must restore the shipped warm start
    ref = r["reference"][0]
    assert ref["qubits"] == 4 and ref["cpsat_ms"] > 0 and ref["greedy_ratio"] <= 1
