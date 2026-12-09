"""The formulas the figures plot. Kept here, tested, so a figure never re-derives them inline."""
from __future__ import annotations

import math

import numpy as np

# Nemhauser, Wolsey and Fisher (1978): greedy maximum coverage is within (1 - 1/e) of the optimum.
GREEDY_BOUND = 1 - 1 / math.e


def precision_at_prevalence(tpr, fpr, prevalence):
    """Bayes: P(phishing | flagged) = TPR*pi / (TPR*pi + FPR*(1 - pi)). 0 when nothing is flagged.
    Scalars in, scalar out; arrays in, array out."""
    tpr, fpr = np.asarray(tpr, dtype=float), np.asarray(fpr, dtype=float)
    num = tpr * prevalence
    den = num + fpr * (1 - prevalence)
    out = np.divide(num, den, out=np.zeros(np.broadcast(num, den).shape), where=den > 0)
    return float(out) if out.ndim == 0 else out


def ecdf(values) -> tuple[np.ndarray, np.ndarray]:
    """Sorted values and the share of values at or below each."""
    x = np.sort(np.asarray(values, dtype=float))
    return x, np.arange(1, len(x) + 1) / len(x)
