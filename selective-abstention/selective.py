#!/usr/bin/env python3
"""
selective.py — model-agnostic selective-prediction / abstention battery.

All functions are pure and reusable (the Colab notebook imports the same logic).
Convention: a *score* s is oriented so that HIGHER = more confident the item is
GOOD (non-adverse). We RETAIN high-s items and ABSTAIN on low-s items.

Outcome convention: y = 1 means GOOD (functional / benign / success),
y = 0 means ADVERSE (deleterious / pathogenic / failure). "Risk" at a coverage
is the ADVERSE RATE among retained items.

NOTE (audit, 2027-01-01): `aurc` here breaks score ties by ROW ORDER via the
stable mergesort, so its value is not a function of the data alone; and
`cluster_bootstrap_aurc_diff` returns no point estimate, so a mismatch between
the headline AURC table and the bootstrap cannot be detected. Both are fixed in
`selective_fixed.py`, which is a drop-in replacement for those two functions.

Otherwise this file is the version that produced `pg_battery.json`, with exactly
one change: `LogisticRegression(max_iter=2000, C=1.0)` lost its `C` argument.
That is a forward-compatibility fix, not a behaviour change -- `C` was deprecated
in scikit-learn 1.10 and is removed in 1.14, and omitting it is bit-identical
(verified: same coefficients and intercept to full precision). The numbers in
`pg_battery.json` are unaffected.
"""
import numpy as np
import pandas as pd

def _trapz(yv, xv):
    yv = np.asarray(yv, float); xv = np.asarray(xv, float)
    return float(np.sum((xv[1:] - xv[:-1]) * (yv[1:] + yv[:-1]) / 2.0))


# ---------------------------------------------------------------- risk-coverage
def risk_coverage(y, s):
    """Return (coverage, risk) arrays. Retain highest-s first.
    risk = adverse rate (mean(1-y)) among retained. coverage in (0,1]."""
    y = np.asarray(y, float); s = np.asarray(s, float)
    order = np.argsort(-s, kind="mergesort")          # high score retained first
    y_sorted = y[order]
    n = len(y)
    good_cum = np.cumsum(y_sorted)
    idx = np.arange(1, n + 1)
    cov = idx / n
    risk = 1.0 - good_cum / idx                        # adverse rate among retained
    return cov, risk


def aurc(y, s):
    """Area under the risk-coverage curve (lower is better)."""
    cov, risk = risk_coverage(y, s)
    return _trapz(risk, cov) / (cov[-1] - cov[0] + 1e-12) if len(cov) > 1 else float(risk.mean())


def selective_risk_at_coverage(y, s, coverage):
    cov, risk = risk_coverage(y, s)
    k = max(1, int(round(coverage * len(y))))
    return float(risk[k - 1])


def coverage_at_risk(y, s, target_risk):
    """Largest coverage whose retained risk <= target_risk (0 if none)."""
    cov, risk = risk_coverage(y, s)
    ok = np.where(risk <= target_risk)[0]
    return float(cov[ok.max()]) if len(ok) else 0.0


def base_risk(y):
    y = np.asarray(y, float)
    return float(1.0 - y.mean())


# ------------------------------------------------------------------- calibration
def ece(y, p, n_bins=15):
    """Expected calibration error of probability p that y==1."""
    y = np.asarray(y, float); p = np.asarray(p, float)
    bins = np.linspace(0, 1, n_bins + 1)
    idx = np.clip(np.digitize(p, bins) - 1, 0, n_bins - 1)
    e = 0.0
    for b in range(n_bins):
        m = idx == b
        if m.any():
            e += (m.mean()) * abs(y[m].mean() - p[m].mean())
    return float(e)


# ------------------------------------------------------- group-aware OOF calibrator
def group_oof_logit(df, feat_cols, y_col, group_col, n_splits=5, seed=42, standardize=True):
    """Group-K-fold out-of-fold P(y==1) from a logistic calibrator.
    Calibrator is trained on held-IN groups and predicts held-OUT groups, so the
    score never sees its own group's labels (transfer test)."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import GroupKFold
    from sklearn.preprocessing import StandardScaler
    X = df[feat_cols].to_numpy(float)
    y = df[y_col].to_numpy(int)
    g = df[group_col].to_numpy()
    oof = np.full(len(df), np.nan)
    gkf = GroupKFold(n_splits=min(n_splits, len(np.unique(g))))
    for tr, te in gkf.split(X, y, groups=g):
        if standardize:
            sc = StandardScaler().fit(X[tr]); Xtr, Xte = sc.transform(X[tr]), sc.transform(X[te])
        else:
            Xtr, Xte = X[tr], X[te]
        # C=1.0 omitted deliberately: `C` was deprecated in scikit-learn 1.10 and is
        # removed in 1.14, while `alpha=1.0` does not exist before 1.10. Omitting the
        # argument is the only form valid on every version, and is bit-identical to
        # C=1.0 since both it and alpha default to 1.0 (verified: same coefficients).
        lr = LogisticRegression(max_iter=2000)
        lr.fit(Xtr, y[tr])
        oof[te] = lr.predict_proba(Xte)[:, 1]
    return oof


# ------------------------------------------------------------ cluster bootstrap CI
def cluster_bootstrap_aurc_diff(y, s_a, s_b, groups, n_boot=1000, seed=42):
    """Bootstrap CI for AURC(s_a) - AURC(s_b), resampling whole GROUPS.
    Negative mean => s_a has lower AURC (better)."""
    rng = np.random.default_rng(seed)
    y = np.asarray(y, float); s_a = np.asarray(s_a, float); s_b = np.asarray(s_b, float)
    groups = np.asarray(groups)
    uniq = np.unique(groups)
    gidx = {u: np.where(groups == u)[0] for u in uniq}
    diffs = []
    for _ in range(n_boot):
        pick = rng.choice(uniq, size=len(uniq), replace=True)
        idx = np.concatenate([gidx[u] for u in pick])
        diffs.append(aurc(y[idx], s_a[idx]) - aurc(y[idx], s_b[idx]))
    diffs = np.array(diffs)
    return float(diffs.mean()), float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))


# ------------------------------------------------------------- permutation null
def permutation_aurc_gain(y, s, groups, n_perm=300, seed=42):
    """Within-group label-permutation null for AURC GAIN over base.
    gain = base_risk - AURC(s); a random scorer has expected AURC == base_risk,
    so gain>0 means the score orders items better than chance. Under the null the
    label is independent of the score (shuffled within each group), so gain ~ 0.
    Returns (observed_gain, null_mean, p_value). Vectorized within-group shuffle."""
    rng = np.random.default_rng(seed)
    y = np.asarray(y, float); s = np.asarray(s, float); groups = np.asarray(groups)
    noskill = base_risk(y)
    obs_gain = noskill - aurc(y, s)
    base = np.argsort(groups, kind="stable")       # indices grouped by g, original order
    g_sorted = groups[base]
    null = np.empty(n_perm)
    for i in range(n_perm):
        keys = rng.random(len(y))
        order = np.lexsort((keys, groups))         # grouped by g, random order within
        yp = np.empty_like(y)
        yp[order] = y[base]                        # scatter => within-group shuffle
        null[i] = noskill - aurc(yp, s)
    p = float((null >= obs_gain).mean())
    return float(obs_gain), float(null.mean()), p
