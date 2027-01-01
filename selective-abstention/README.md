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

Two hypotheses were tested here and **both fail to explain it**:

- *Cluster-bootstrap bias* — **rejected.** On synthetic grouped data (200 groups, sizes
  61–2,986, heterogeneous base rates) the bootstrap mean tracked the point estimate to
  −0.00011 on a −0.013 effect. The estimator is essentially unbiased.
- *Tie-breaking* — **partial only.** `argsort(kind="mergesort")` is stable, so AURC of a
  heavily-tied score (BLOSUM62 has ~20 distinct values) depends on row order. Measured
  spread across random row permutations is ~0.001, about a quarter of the gap.

The conclusion is **unaffected** — both readings put the CI across zero, so Test 1 lands on
"native suffices" either way. But the discrepancy signals a bug worth locating before the
number is published. Recommended: recompute with explicit tie-aware AURC (average ranks
within tie blocks) and confirm the point estimate and bootstrap mean agree.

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

## Files

| File | Status |
|---|---|
| `LISM_selective_abstention_audit.ipynb` | 16 cells; valid under IPython transformation (`!pip` magics in cells 1 and 7 parse correctly in Colab) |
| `SUPERSEDED_LISM_Audit_Memo.md` | **Do not circulate** — see above |
| `LISM_Test_Protocol_DeepMind.md` | To be added; needs the §2.1 correction above |
| `selective.py` | To be added; battery library, reviewed and sound |
