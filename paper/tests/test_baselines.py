"""Task 5: existing AI predictors on our temporal split (R1, R2, R3)."""
import pytest

from paper import data
from paper.runs import baselines


def test_split_reproduces_the_trained_model():
    s = baselines.split()
    tm = data.metrics()["triage_model"]["temporal"]
    assert len(s["pos_te"]) == tm["n_test_pos"] == 2767
    assert len(s["neg_te"]) == tm["n_test_neg"] == 60000
    # temporal_split: train strictly before the cutoff, test at or after it
    assert max(r["seen"] for r in s["pos_tr"]) < s["cutoff"] <= min(r["seen"] for r in s["pos_te"])


@pytest.fixture(scope="module")
def small():
    return baselines.run(subsample=2000)


def test_every_model_beats_chance_on_a_subsample(small):
    for m in baselines.MODELS + ("Rules triage (deployed)",):
        r = small["models"][m]
        assert 0.5 < r["auc"] <= 1.0, m
        assert r["n_distinct_scores"] > 2, m
        assert len(r["fpr"]) == len(r["tpr"]) <= 401
        assert set(r["fpr_at_tpr"]) == {"0.5", "0.8", "0.9"}
    assert small["split"] == "temporal"


def test_roc_points_are_monotone(small):
    for m, r in small["models"].items():
        assert r["fpr"] == sorted(r["fpr"]) and r["tpr"] == sorted(r["tpr"]), m
