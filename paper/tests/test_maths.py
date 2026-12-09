"""The formulas the figures rest on (spec 2026-12-04-paper-figures-design.md)."""
import numpy as np
import pytest

from paper.maths import GREEDY_BOUND, ecdf, precision_at_prevalence


def test_precision_matches_bayes():
    assert precision_at_prevalence(0.9, 0.001, 0.001) == pytest.approx(0.9 * 0.001 / (0.9 * 0.001 + 0.001 * 0.999))


def test_precision_zero_when_nothing_flagged():
    assert precision_at_prevalence(0.0, 0.0, 0.001) == 0.0


def test_precision_vectorised():
    assert precision_at_prevalence(np.array([0.5, 1.0]), np.array([0.0, 0.0]), 0.001).tolist() == [1.0, 1.0]


def test_precision_vectorised_handles_zero_zero_pairs():
    out = precision_at_prevalence(np.array([0.0, 0.5]), np.array([0.0, 0.5]), 0.5)
    assert out.tolist() == [0.0, 0.5]


def test_ecdf_ends_at_one_and_is_sorted():
    x, y = ecdf([3, 1, 2])
    assert x.tolist() == [1, 2, 3] and y.tolist() == pytest.approx([1 / 3, 2 / 3, 1.0])


def test_greedy_bound():
    assert GREEDY_BOUND == pytest.approx(0.632120558)
