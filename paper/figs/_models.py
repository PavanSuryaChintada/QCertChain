"""One look per model across R1-R3: a model keeps its colour, marker and line style in every figure."""
from __future__ import annotations

from paper import style
from paper.runs.baselines import MODELS, RULES

SHORT = {"LR (char n-grams)": "LR, char n-grams", "LR (12 lexical features)": "LR, lexical",
         "Random forest": "Random forest", "Gradient boosting": "Gradient boosting",
         "Linear SVM (char n-grams)": "Linear SVM, char n-grams", "Naive Bayes (char n-grams)": "Naive Bayes, char n-grams",
         "MLP (12 lexical features)": "MLP, lexical", RULES: "Rules (deployed, 40 brands)"}


def line_kw(name: str, markevery=None) -> dict:
    if name == RULES:
        return dict(color=style.NEUTRAL, ls=(0, (4, 2)), lw=1.2, label=SHORT[name])
    i = MODELS.index(name)
    kw = dict(color=style.PALETTE[i], ls=style.LINESTYLES[i], lw=1.1, label=SHORT[name])
    if markevery is not None:
        kw.update(marker=style.MARKERS[i], ms=3, markevery=markevery)
    return kw


def legend_below(ax, ncol: int = 2) -> None:
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=ncol, fontsize=6.3, handlelength=2.6,
              columnspacing=1.0)
