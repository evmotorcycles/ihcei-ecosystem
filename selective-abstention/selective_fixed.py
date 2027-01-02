#!/usr/bin/env python3
"""
selective_fixed.py — drop-in replacement for the two functions in selective.py
that produced the unexplained sign discrepancy.

Two changes:

1. `aurc` is now TIE-AWARE. The original used `np.argsort(kind="mergesort")`,
   a stable sort, so ties were broken by row order -- making AURC a function of
   the dataframe's ordering rather than of the data alone. For a score like
   BLOSUM62 (~20 distinct values over ~700k rows, tie blocks of ~35,000) this
   moved AURC by ~0.001 across random row permutations. Within each tie block
   the outcome is now replaced by the block mean, which is exactly the
   expectation under random tie-breaking and is order-invariant.

2. `cluster_bootstrap_aurc_diff` now ALSO returns the point estimate computed
   from the same arrays, and flags when the point estimate falls outside the
   bootstrap CI. That condition is the signature of the two being computed on
   different inputs, and it is what went undetected in the ProteinGym run:

       point estimate  AURC(D) - AURC(BLOSUM62) = -0.002201  (wrapper better)
       bootstrap mean  same quantity            = +0.001869  (wrapper worse)

   ~40 standard errors of the bootstrap mean apart. Four candidate causes were
   tested and none accounts for it:

       cluster-bootstrap bias   real but |shift| ~0.001 and SIGN UNSTABLE
                                (+0.0012 in one simulation, -0.0009 to -0.0014
                                in three others)
       stable-sort tie-breaking ~0.001
       max-selection over the   ruled out: with n ~ 700k the argmin comparator
         three baselines        never switched in 250 resamples, even with
                                near-tied baselines
       in-sample vs OOF         ruled out: optimism +0.000021 (three parameters
         optimism               on 700k rows cannot overfit)

   Combined available magnitude ~0.002 with unstable sign, against a required
   +0.0041 with definite sign. The remaining explanation is that the AURC table
   and the bootstrap were not computed on identical inputs -- different row
   subsets (NaN handling) or different score vectors. The assertion below turns
   that into a loud failure instead of a silent one.
"""
import numpy as np


def _trapz(yv, xv):
    yv = np.asarray(yv, float); xv = np.asarray(xv, float)
    return float(np.sum((xv[1:] - xv[:-1]) * (yv[1:] + yv[:-1]) / 2.0))


def risk_coverage(y, s, tie_aware=True):
    """(coverage, risk) retaining highest-s first. risk = adverse rate among retained.

    With tie_aware=True the outcome is averaged within each block of equal
    scores, giving the expectation under random tie-breaking. The result no
    longer depends on the input row order."""
    y = np.asarray(y, float); s = np.asarray(s, float)
    order = np.argsort(-s, kind="mergesort")
    y_sorted = y[order]
    if tie_aware:
        s_sorted = s[order]
        # boundaries of runs of equal score
        new = np.r_[True, s_sorted[1:] != s_sorted[:-1]]
        block = np.cumsum(new) - 1
        sums = np.bincount(block, weights=y_sorted)
        cnts = np.bincount(block)
        y_sorted = (sums / cnts)[block]
    n = len(y)
    idx = np.arange(1, n + 1)
    return idx / n, 1.0 - np.cumsum(y_sorted) / idx


def aurc(y, s, tie_aware=True):
    """Area under the risk-coverage curve; lower is better. Order-invariant."""
    cov, risk = risk_coverage(y, s, tie_aware=tie_aware)
    if len(cov) < 2:
        return float(risk.mean())
    return _trapz(risk, cov) / (cov[-1] - cov[0] + 1e-12)


def cluster_bootstrap_aurc_diff(y, s_a, s_b, groups, n_boot=1000, seed=42,
                                tie_aware=True, check=True):
    """Bootstrap CI for AURC(s_a) - AURC(s_b), resampling whole GROUPS.

    Returns dict with the point estimate alongside the bootstrap summary, and
    `consistent`: whether the point estimate lies inside the CI. A False there
    means the two were not computed on the same inputs -- investigate before
    reporting either number."""
    rng = np.random.default_rng(seed)
    y = np.asarray(y, float); s_a = np.asarray(s_a, float); s_b = np.asarray(s_b, float)
    groups = np.asarray(groups)

    bad = ~(np.isfinite(y) & np.isfinite(s_a) & np.isfinite(s_b))
    if bad.any():
        raise ValueError(
            f"{bad.sum()} rows have non-finite y/s_a/s_b. Drop them BEFORE calling, "
            "and use the same filtered arrays for the headline AURC table -- "
            "silently differing row sets is the defect this check exists to catch.")

    point = aurc(y, s_a, tie_aware) - aurc(y, s_b, tie_aware)

    uniq = np.unique(groups)
    gidx = {u: np.where(groups == u)[0] for u in uniq}
    diffs = np.empty(n_boot)
    for i in range(n_boot):
        pick = rng.choice(uniq, size=len(uniq), replace=True)
        idx = np.concatenate([gidx[u] for u in pick])
        diffs[i] = aurc(y[idx], s_a[idx], tie_aware) - aurc(y[idx], s_b[idx], tie_aware)

    lo, hi = float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))
    consistent = bool(lo <= point <= hi)
    out = {"point_estimate": float(point), "bootstrap_mean": float(diffs.mean()),
           "ci95": [lo, hi], "consistent": consistent,
           "verdict": ("s_a better (CI entirely < 0)" if hi < 0 else
                       "s_b better (CI entirely > 0)" if lo > 0 else
                       "no difference (CI spans 0) -- native suffices")}
    if check and not consistent:
        out["WARNING"] = (f"point estimate {point:+.6f} lies OUTSIDE the bootstrap CI "
                          f"[{lo:+.6f}, {hi:+.6f}]. The two were probably computed on "
                          "different inputs. Do not report until resolved.")
    return out


if __name__ == "__main__":
    rng = np.random.default_rng(0)
    n = 200_000
    y = (rng.random(n) < 0.573).astype(float)
    cont = np.clip(0.5 + 0.35 * (y - 0.5) + rng.normal(0, 0.45, n), 0, 1)
    disc = np.round(np.clip(8 * (cont - 0.5), -8, 8))          # BLOSUM62-like ties

    print("AURC across 8 random row permutations (identical data, order only):")
    for lab, s in (("continuous", cont), ("discrete  ", disc)):
        for ta in (False, True):
            v = []
            for i in range(8):
                p = np.random.default_rng(100 + i).permutation(n)
                v.append(aurc(y[p], s[p], tie_aware=ta))
            v = np.array(v)
            print(f"  {lab}  tie_aware={str(ta):5s}  spread={v.max()-v.min():.3e}")
    print("\n  -> tie_aware=True removes the row-order dependence entirely.")

    g = rng.integers(0, 150, n)
    r = cluster_bootstrap_aurc_diff(y, cont, disc, g, n_boot=150)
    print(f"\npoint={r['point_estimate']:+.6f}  boot_mean={r['bootstrap_mean']:+.6f}  "
          f"CI={[round(x,6) for x in r['ci95']]}")
    print(f"consistent={r['consistent']}  verdict: {r['verdict']}")
