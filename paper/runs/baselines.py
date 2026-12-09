"""Existing AI-style phishing-domain predictors, trained and tested on our temporal split (R1, R2, R3).

The split is the one services/ml/train_triage.py uses: positives train strictly before the 67th-percentile
`seen` cutoff and test after it; negatives and hard negatives shuffled with random.Random(7), 70/30 and 50/50.
Hard negatives join training (as train_triage does); the test set is test positives vs test negatives.
Every model gets the same names. Seeds fixed (random_state=7). Wall time recorded per model.
"""
from __future__ import annotations

import random
import time
from datetime import datetime, timezone

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, roc_curve
from sklearn.naive_bayes import ComplementNB
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import LinearSVC

from paper import data

MODELS: tuple[str, ...] = ("LR (char n-grams)", "LR (12 lexical features)", "Random forest", "Gradient boosting",
                           "Linear SVM (char n-grams)", "Naive Bayes (char n-grams)", "MLP (12 lexical features)")
RULES = "Rules triage (deployed)"
SEED = 7
N_ROC = 400


def split() -> dict:
    from services.ml.split import temporal_split
    from services.ml.train_triage import load
    pos, neg, hard = load()
    rng = random.Random(SEED)
    rng.shuffle(neg)
    rng.shuffle(hard)
    seen = sorted(r["seen"] for r in pos)
    cutoff = seen[int(len(seen) * 0.67)]
    pos_tr, pos_te = temporal_split(pos, cutoff)
    return {"pos_tr": pos_tr, "pos_te": pos_te, "neg_tr": neg[: int(len(neg) * 0.7)], "neg_te": neg[int(len(neg) * 0.7):],
            "hard_tr": hard[: len(hard) // 2], "hard_te": hard[len(hard) // 2:], "cutoff": cutoff}


def _roc(y: np.ndarray, s: np.ndarray) -> dict:
    fpr, tpr, _ = roc_curve(y, s)
    # a log-spaced FPR grid; at each grid value the best TPR reachable without exceeding it (the ROC staircase)
    lo = max(fpr[fpr > 0].min(), 1e-6) if (fpr > 0).any() else 1e-6
    grid = np.unique(np.r_[np.logspace(np.log10(lo), 0, N_ROC), 1.0])
    at = np.searchsorted(fpr, grid, side="right") - 1
    g_fpr, g_tpr = [0.0] + grid.tolist(), [float(tpr[0])] + tpr[at].tolist()
    g_tpr = np.maximum.accumulate(g_tpr).tolist()
    fat = {}
    for t in (0.5, 0.8, 0.9):
        i = int(np.argmax(tpr >= t)) if (tpr >= t).any() else None
        fat[str(t)] = float(fpr[i]) if i is not None else None
    return {"fpr": g_fpr[: N_ROC + 1], "tpr": g_tpr[: N_ROC + 1], "auc": float(roc_auc_score(y, s)),
            "fpr_at_tpr": fat, "n_distinct_scores": int(len(np.unique(s)))}


def run(subsample: int | None = None) -> dict:
    from services.config import SETTINGS
    from services.ingest.brands import load_brands
    from services.ingest.triage import triage, warm
    from services.ml.train_triage import matrix, tld_rates

    s = split()
    pos_tr = [r["etld1"] for r in s["pos_tr"]]
    pos_te = [r["etld1"] for r in s["pos_te"]]
    neg_tr, neg_te, hard_tr = s["neg_tr"], s["neg_te"], s["hard_tr"]
    if subsample:  # tests only: a small, seeded draw per class
        r = random.Random(SEED)
        pos_tr, neg_tr = r.sample(pos_tr, min(subsample, len(pos_tr))), r.sample(neg_tr, min(subsample, len(neg_tr)))
        pos_te, neg_te = r.sample(pos_te, min(subsample, len(pos_te))), r.sample(neg_te, min(subsample, len(neg_te)))
    tr_names = pos_tr + neg_tr + hard_tr
    y_tr = np.r_[np.ones(len(pos_tr)), np.zeros(len(neg_tr) + len(hard_tr))]
    te_names = pos_te + neg_te
    y_te = np.r_[np.ones(len(pos_te)), np.zeros(len(neg_te))]

    t0 = time.perf_counter()
    idx = load_brands(SETTINGS.brands_file)
    rates = tld_rates(pos_tr, neg_tr)
    X_lex_tr, X_lex_te = matrix(tr_names, idx, rates), matrix(te_names, idx, rates)
    lex_s = time.perf_counter() - t0
    t0 = time.perf_counter()
    tfidf = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2, sublinear_tf=True)
    X_ng_tr = tfidf.fit_transform(tr_names)
    X_ng_te = tfidf.transform(te_names)
    ng_s = time.perf_counter() - t0

    specs = {
        "LR (char n-grams)": (lambda: LogisticRegression(C=4.0, class_weight="balanced", max_iter=3000,
                                                         random_state=SEED), "ng"),
        "LR (12 lexical features)": (lambda: make_pipeline(StandardScaler(), LogisticRegression(
            class_weight="balanced", max_iter=3000, random_state=SEED)), "lex"),
        "Random forest": (lambda: RandomForestClassifier(n_estimators=300, min_samples_leaf=2, class_weight="balanced",
                                                         n_jobs=-1, random_state=SEED), "lex"),
        "Gradient boosting": (lambda: HistGradientBoostingClassifier(class_weight="balanced", random_state=SEED), "lex"),
        "Linear SVM (char n-grams)": (lambda: LinearSVC(C=0.5, class_weight="balanced", random_state=SEED), "ng"),
        "Naive Bayes (char n-grams)": (lambda: ComplementNB(alpha=0.3), "ng"),
        "MLP (12 lexical features)": (lambda: make_pipeline(StandardScaler(), MLPClassifier(
            hidden_layer_sizes=(64, 32), early_stopping=True, max_iter=300, random_state=SEED)), "lex"),
    }
    feats = {"ng": (X_ng_tr, X_ng_te, ng_s), "lex": (X_lex_tr, X_lex_te, lex_s)}
    out = {}
    for name in MODELS:
        make, kind = specs[name]
        Xtr, Xte, feat_s = feats[kind]
        t0 = time.perf_counter()
        m = make().fit(Xtr, y_tr)
        fit_s = time.perf_counter() - t0
        t0 = time.perf_counter()
        sc = m.decision_function(Xte) if hasattr(m, "decision_function") and not hasattr(m, "predict_proba") \
            else m.predict_proba(Xte)[:, 1]
        pred_s = time.perf_counter() - t0
        out[name] = {**_roc(y_te, np.asarray(sc, dtype=float)), "features": "char n-grams (2-5)" if kind == "ng"
                     else "12 lexical features (services/ml/features.py)", "fit_s": round(fit_s, 2),
                     "predict_s": round(pred_s, 2), "feature_s": round(feat_s, 2),
                     "predict_us_per_name": round(1e6 * pred_s / len(te_names), 2)}

    warm()
    t0 = time.perf_counter()
    rs = np.array([triage(d).score for d in te_names], dtype=float)
    rule_s = time.perf_counter() - t0
    out[RULES] = {**_roc(y_te, rs), "features": "deployed rules (40 brands)", "fit_s": 0.0,
                  "predict_s": round(rule_s, 2), "predict_us_per_name": round(1e6 * rule_s / len(te_names), 2)}
    return {"models": out, "n_train_pos": len(pos_tr), "n_train_neg": len(neg_tr), "n_train_hard": len(hard_tr),
            "n_test_pos": len(pos_te), "n_test_neg": len(neg_te), "cutoff": s["cutoff"].isoformat(),
            "split": "temporal", "subsample": subsample, "seed": SEED,
            "measured_at": datetime.now(timezone.utc).isoformat()}


def load(rerun: bool = False) -> dict:
    return data.cached("baselines", run, rerun)
