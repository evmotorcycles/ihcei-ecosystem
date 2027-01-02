# selective-abstention — reconciliation with the audit

This directory holds the selective-abstention battery and its artifacts, plus the
reconciliation between two documents in the package that **currently contradict each
other**.

## The contradiction — resolve before any external circulation

`SUPERSEDED_LISM_Audit_Memo.md` states:

> **Test D (Specification Curve Stability):** VERIFIED (quadratic coupling favored across
> all 5 candidate U definitions under full-scale cohort estimation).

This conflicts with two other documents in the same package:

1. [`../AUDIT_MEMO_LISM_DEEPMIND_BRIEF.md`](../AUDIT_MEMO_LISM_DEEPMIND_BRIEF.md) §3 — the
   brief's ΔAIC +176.08 was computed with `D_dec` **constant**, which makes the two-hop fit
   *mathematically identical* to a single-hop fit (ΔAIC = 157.3839 at every constant
   tested). It cannot bear a two-hop coupling claim.
2. `LISM_Test_Protocol_DeepMind.md` §2.1 — independently retires the ΔAIC headline as
   "negligible curvature magnified by large N".

**Both of those are right, and the short memo is wrong, for three separate reasons:**

- **It conflates two different analyses.** Test D's sign stability is a true statement
  about *this reconstruction's* channel — VIF ≈ 1.0, outcome = benign. The brief's +176.08
  used a collapsed single-hop channel with outcome = calibration success. Sign agreement
  between two different analyses is not confirmation of either.
- **"Full-scale cohort estimation" overstates the run.** It was **67.4% coverage**
  (3,111/4,618 proteins) on the **pre-patch notebook** — printed spec lacks
  `validity_gates`, SPEC SHA-256 `6ce86975…` byte-identical to the earlier run. The patched
  gate would have aborted it.
- **It contradicts the package's own new direction.** The protocol retires the quadratic
  framing; the memo reinstates it as a headline verdict.

**Action:** do not circulate `SUPERSEDED_LISM_Audit_Memo.md`. Its Tests A–C are sound and
already covered, with fuller evidence, in the main audit memo.

## One correction the protocol still needs

`LISM_Test_Protocol_DeepMind.md` §2.1 is directionally right but **understates the ClinVar
case**. It treats the ΔAIC as real-but-negligible curvature inflated by large N. That is
true of ProteinGym and PoseBusters. For ClinVar it is weaker than the truth: `D_dec` was
constant, so the quantity is not a two-hop measurement at any magnitude. Suggested
replacement for the ClinVar clause:

> For ClinVar specifically, the published `VIF = CONST` records that the decoding hop had
> zero variance. With `D = D_enc · c` and standardised features, the two-hop fit is
> algebraically identical to single-hop, so that row's ΔAIC measures AlphaMissense
> confidence curvature alone and is not a two-hop result at any effect size.

## What the battery gets right

The direction is correct and independently arrived at: **lead with selective abstention,
retire the curvature headline.** Three things are well handled:

- **Test 1 returns a real negative.** AURC(wrapper) 0.343 vs AURC(BLOSUM62) 0.345, CI
  spanning zero → "native suffices", reported plainly. An audit that can say "your head is
  already good enough" is the credible kind.
- **The permutation null is correctly implemented.** The `np.lexsort((keys, groups))`
  scatter is a genuine within-group shuffle. Observed gain 0.084 vs null ≈ 0, p = 0.000.
- **Group-disjoint evaluation throughout**, with out-of-group ECE 0.009.

## Two technical findings on the battery

### 1. Point estimate and bootstrap disagree in sign (unexplained)

```
AURC(D) = 0.342591   AURC(blosum62) = 0.344792
point estimate  D − best = -0.002201   (D better)
bootstrap mean  D − best = +0.001869   (D worse)
```

A gap of ~0.004 against a bootstrap SD of ~0.0026. With 600 draws the standard error of
the bootstrap *mean* is ~0.0001, so this is **~40 SEs — not Monte Carlo noise.**

**Four candidate causes were tested. None accounts for it.**

| Hypothesis | Verdict | Magnitude |
|---|---|---|
| Cluster-bootstrap bias | **real but insufficient** | \|shift\| ~0.001, **sign unstable** |
| Stable-sort tie-breaking | **real but insufficient** | ~0.001 |
| Max-selection over the 3 baselines | **ruled out** | comparator never switched |
| In-sample vs OOF optimism | **ruled out** | +0.000021 |

- *Cluster-bootstrap bias.* An initial simulation (200 groups, sizes 61–2,986) showed
  −0.00011 on a −0.013 effect and this was **wrongly reported as rejected**. With
  ProteinGym-realistic heterogeneity (217 groups, sizes 87–11,989, 138×) the shift is
  ~0.001 — but across four simulations its **sign flips** (+0.0012 once, −0.0009 to
  −0.0014 three times). Real, small, and not reliably positive.
- *Tie-breaking.* `argsort(kind="mergesort")` is stable, so AURC of a heavily-tied score
  (BLOSUM62: ~20 distinct values, tie blocks ~35,000 rows) depends on row order. Measured
  spread across random row permutations ~0.001.
- *Max-selection.* If the comparator were re-chosen as the argmin inside each resample, the
  difference would be biased positive. But at n ≈ 700k the argmin **never switched in 250
  resamples**, even with near-tied baselines. Not the cause.
- *Optimism.* Three parameters on 700k rows cannot overfit: OOF − in-sample AURC = +0.000021.

Combined available magnitude ~0.002 **with unstable sign**, against a required **+0.0041
with definite sign**. The discrepancy is therefore **not a statistical artifact of the
methods in `selective.py`.**

**Remaining explanation:** the AURC table and the bootstrap were not computed on identical
inputs — different row subsets (NaN handling in `grantham`/`blosum`, which return `np.nan`
for non-standard residues) or different score vectors. That lives in the battery runner,
which is not in this package. Supporting evidence: the point estimate −0.0022 sits almost
exactly on the CI's **lower bound** (−0.00274) rather than near its centre, which is the
signature of two quantities computed on different things.

The Test 1 conclusion is **unaffected** — both readings span zero, so "native suffices"
stands.

### The fix

[`selective_fixed.py`](selective_fixed.py) is a drop-in replacement for the two affected
functions:

1. **Tie-aware AURC.** Outcomes are averaged within each block of equal scores — the
   expectation under random tie-breaking. Verified: spread across random row permutations
   goes from 1.18e-03 (continuous) and 9.23e-04 (discrete) to **exactly 0.0**. Note even
   the "continuous" wrapper score has ties, because `np.clip(…, 0, 1)` piles values at the
   boundaries.
2. **A consistency assertion.** `cluster_bootstrap_aurc_diff` now returns the point
   estimate alongside the bootstrap summary and sets `consistent=False` when the point
   estimate falls outside the CI, plus raises on non-finite inputs rather than letting a
   differing row set pass silently. That turns this entire class of bug into a loud
   failure.

### 2. A misleading string in the results JSON

`pg_battery.json` carries:

```json
"decisive_D_minus_bestsingle_AURC": {
  "mean": 0.00187, "ci95": [-0.00274, 0.00731],
  "interpretation": "negative & CI upper<0 => D beats best single predictor"
}
```

The `interpretation` field is static boilerplate describing the *condition*, not the
observed result — which is positive with a CI spanning zero. The prose reads it correctly,
but a reviewer skimming the JSON would conclude the opposite. Make it a computed verdict.

### 3. `selective.py` would have broken on scikit-learn 1.14 — **fixed**

`group_oof_logit` called `LogisticRegression(max_iter=2000, C=1.0)`. As of sklearn 1.10
that emits:

```
FutureWarning: 'C' was deprecated in version 1.10 and will be removed in 1.14.
Use alpha instead. Note that setting alpha=1/C gives the same results.
```

Colab tracks sklearn closely, so this was a hard failure waiting on an upgrade.

**Fix applied:** the argument is dropped rather than replaced with `alpha=1.0`. Dropping it
is the only form valid on *every* version — `alpha` does not exist before 1.10, so
`alpha=1.0` would simply move the breakage to older environments. It is also provably
behaviour-neutral: `C` and `alpha` both default to 1.0, and fitting the same data both ways
gives **bit-identical coefficients and intercept**.

Both call sites were patched (`selective.py` and the notebook); a repo-wide grep confirms
no remaining `C=` usage, and `selective.py` now runs clean under
`python3 -W error::FutureWarning`. **The numbers in `pg_battery.json` are unaffected** — the
file is otherwise the version that produced them.

## Verification performed

Every function in `selective.py` was executed on synthetic grouped data. All behave
correctly, including the invariant that a random scorer's AURC equals the base adverse rate
(0.4240 vs 0.4286) and that `group_oof_logit` leaves no row uncovered (0 NaNs). The
`permutation_aurc_gain` within-group shuffle is correct: its `np.lexsort((keys, groups))`
scatter yields a null mean of −0.0003 against an observed gain of 0.134.

## Files

| File | Status |
|---|---|
| `LISM_Test_Protocol_DeepMind.md` | Author's protocol, with three **[Audit amendment]** blocks applied in place and a new §7 on keeping claims separate |
| `selective.py` | Battery library as it produced `pg_battery.json`, with one behaviour-neutral sklearn 1.14 compatibility fix. Functions verified |
| `selective_fixed.py` | Drop-in replacement for `aurc` and `cluster_bootstrap_aurc_diff` — tie-aware, with a point-vs-CI consistency assertion |
| `LISM_selective_abstention_audit.ipynb` | 16 cells; valid under IPython transformation (`!pip` magics in cells 1 and 7 parse correctly in Colab) |
| `pg_battery.json` | Offline validation results, with the audit note on the sign discrepancy |
| `SUPERSEDED_LISM_Audit_Memo.md` | **Do not circulate** — see top of this file |
