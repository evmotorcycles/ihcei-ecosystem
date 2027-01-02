# LISM Test Protocol — Non-Circular Selective-Abstention Audit for Biomolecular Predictors

**Author:** Labib Mago — Novora Research Initiative (Open Science Division)
**Target context:** Google DeepMind computational-biology research; runnable in Google Colab
**Companion artifacts:** `LISM_selective_abstention_audit.ipynb` (runnable notebook), `selective.py`
(battery library), `selective_fixed.py` (corrected AURC + consistency assertion),
`pg_battery.json` (offline validation results), [`README.md`](README.md) (audit reconciliation)
**Date:** 2027-01-01

> **Audit amendments.** This document is the author's protocol with two corrections applied
> in place, each marked **[Audit amendment]** and evidenced in [`README.md`](README.md) and
> [`../AUDIT_MEMO_LISM_DEEPMIND_BRIEF.md`](../AUDIT_MEMO_LISM_DEEPMIND_BRIEF.md). Nothing else
> has been altered.

---

## 0. One-paragraph summary

LISM is a **model-agnostic selective-prediction and calibration audit**. Given any biomolecular
predictor that emits a per-item confidence (AlphaMissense pathogenicity, docking score, AFDB pLDDT),
it measures whether **abstaining on low-confidence items reduces the adverse rate on what remains**,
and whether a lightweight **calibrated wrapper beats the predictor's own confidence head, conformal
prediction, and random abstention** at matched coverage. It does not train foundation models, does
not claim mechanistic disease modeling, and — as of this protocol — **makes no quadratic-scaling
claim** (see §2). Every headline is an AURC / selective-risk / calibration number with a confidence
interval, under group-disjoint splits so nothing is scored on its own training group.

---

## 1. Scope and claim boundary

**In scope (what the tests can establish):**
- Whether a predictor's confidence supports useful selective abstention (risk drops with coverage).
- Whether a calibrated wrapper adds value *over the native confidence head* — a two-directional
  question with a real "no" outcome.
- How well-calibrated the scores are (ECE), and whether a single global confidence curve
  miscalibrates distinct model families (per-engine decomposition).

**Out of scope (what the tests cannot establish):**
- Any mechanistic or causal disease claim.
- Any statement that a fidelity floor *should* be enforced in a consequential pipeline — that is a
  deployment-policy decision requiring its own prospective cost/false-positive evaluation.
- Any "law of nature." LISM is an audit instrument, not a physical model.

---

## 2. Two corrections baked into this protocol (read before the tests)

**2.1 The ΔAIC headline is retired as a headline.** In the earlier briefs, "ΔAIC (quad favored)"
values of +176 (ClinVar), +238 (ProteinGym), +6.45 (PoseBusters) were reported. These decode, via
`ΔAIC ≈ 2·N·(per-sample log-likelihood gain)`, to per-sample gains of **0.0015, 0.0035, and ~0.001**
respectively — negligible curvature magnified by large N. The companion `ΔLogLoss` columns confirm
it (e.g. ClinVar Lin/Quad −0.0595 / −0.0609, a 0.0014 gap). The PoseBusters per-engine split even
flips sign (DiffDock favors linear −5.38; DeepDock quadratic +8.73) — method-specific noise, not a
law. **Therefore:** curvature is reported only as a footnote, always with its decoded per-sample
gain, and never as the headline. The headline is the abstention/AURC result.

> **[Audit amendment]** The paragraph above is correct for ProteinGym and PoseBusters but too weak
> for ClinVar. There, the published `VIF = CONST` records that the decoding hop had **zero
> variance**. With `D = D_enc · c` and standardised logistic features the constant is absorbed, so
> the two-hop fit is **algebraically identical to single-hop** — verified at c ∈ {1.0, 0.73, 0.5},
> ΔAIC = 157.3839 in every case, identical to 1e-6. That row therefore measures AlphaMissense
> confidence curvature alone and **is not a two-hop result at any effect size**, negligible or
> otherwise. The manuscript's only stated rationale for expecting quadratic over linear is two-hop
> compounding, which a constant second hop removes. It is not a small effect to footnote; it is a
> measurement of a different quantity.

**2.2 Naming.** Because the governance model was renamed **L**ISM precisely for retiring the square,
the biomolecular harness must not re-introduce "quadratic favored." This protocol treats the two as
one consistent instrument: a **linear, calibration-first selective-abstention audit**.

---

## 3. Data and reproducibility

| Cohort | Outcome (adverse = y·0) | Predictor audited | Source | Join key |
|---|---|---|---|---|
| ProteinGym DMS (subs) | `DMS_score_bin==0` (deleterious) | AlphaMissense | ProteinGym v1.x release | assay + `mutant` (pre-aligned) |
| ClinVar | pathogenic/LP | AlphaMissense | AM Zenodo `8208688` + ClinVar NCBI FTP | UniProt + `p.` variant |
| PoseBusters | `rmsd > 2 Å` | docking confidence | your per-pose table | `pdb` + `engine` |
| AFDB v6 (control) | — | pLDDT | live AFDB v6 API | UniProt residue |

All splits are **group-disjoint** (by protein/UniProt/PDB): the calibrator is trained on held-in
groups and scored on held-out groups, so a score never sees its own group's labels. Every run emits
a content SHA-256 and the full metric JSON.

> **[Audit amendment] Two operational traps**, both verified live:
> 1. The EMBL-EBI file CDN may return **HTTP 403 without a browser `User-Agent`**. The JSON API
>    works; `/files/*.csv` may not. This is IP- and region-dependent, not universal — one host
>    received 200 without it — so probe rather than assume.
> 2. **EBI throttles concurrency.** A full-cohort run at 16 workers retained only **30.6%** of
>    proteins, silently, and the retained subset was compositionally shifted (pathogenic fraction
>    0.483 → 0.414). Use ≤6 workers and gate on coverage. Probing confirms the missing files exist:
>    39/40 succeed at concurrency 1, 56/60 at concurrency 8 (the 4 failures being genuine 404s —
>    about 6–7% of proteins have no AlphaMissense file).

---

## 4. The test battery (seven tests, each pre-registered and two-directional)

Each test states its **question**, **procedure**, and a **decision rule fixed before the result is
seen**. "Wrapper" = group-OOF-calibrated logistic combination of the native score plus download-free
physicochemical features (Grantham, BLOSUM62, |Δhydropathy|). "Native" = the predictor's own score.

### Test 1 — Beat-the-confidence-head (the decisive test)
- **Question:** Does the wrapper's risk–coverage curve dominate the native confidence head's?
- **Procedure:** Compute AURC for native, wrapper, and random. Cluster-bootstrap (resample whole
  groups, 600×) the difference `AURC(wrapper) − AURC(native)` for a 95% CI.
- **Decision:** *Wrapper earns its place* iff the CI is entirely < 0. *Native suffices (negative
  result)* iff the CI is ≥ 0 or spans 0 — **reported plainly, not hidden.** *Inconclusive* iff the
  permutation test (Test 3) shows no signal.
- **Reviewer check:** "Did they compare against the model's own confidence, or only against random?"

> **[Audit amendment]** Use `selective_fixed.cluster_bootstrap_aurc_diff`, which returns the **point
> estimate alongside** the bootstrap summary and sets `consistent=False` when the point estimate
> falls outside the CI. In the validation run below those two disagreed in sign by ~40 standard
> errors of the bootstrap mean; four candidate causes were tested and none accounted for it, leaving
> a probable input mismatch between the two code paths. That is only detectable if both numbers are
> reported together. Also use its **tie-aware AURC**: the original broke ties by row order, making
> AURC of a heavily-tied score like BLOSUM62 a function of dataframe ordering.

### Test 2 — Standard selective-prediction baselines
- **Question:** Does the wrapper beat conformal prediction and softmax-response at risk control?
- **Procedure:** Mondrian (per-group) split-conformal: choose, on a calibration half, the threshold
  achieving a target retained-risk; measure achieved coverage/risk on the test half. Compare to the
  wrapper's coverage at the same target risk.
- **Decision:** Wrapper is preferred only if it achieves ≥ the conformal coverage at equal or lower
  realized risk. Otherwise report conformal as the better/*simpler* baseline.
- **Reviewer check:** "Why not just use conformal prediction?" — answered with numbers.

### Test 3 — Non-circularity battery
- **Question:** Is the risk reduction real, or an artifact of leakage/circularity?
- **Procedure:** (a) group-aware OOF (already enforced); (b) **label-permutation null** — shuffle the
  label within each group, recompute the AURC gain, 300×; (c) explicit feature-leakage audit (no
  target-derived feature among predictors); (d) the live AFDB **NULL_CONTROL** (verifies zero-leak
  ingestion: gain ≈ 0 when no signal exists).
- **Decision:** Pass iff observed gain ≫ permutation-null gain with `p < 0.01` **and** the null mean
  ≈ 0. Fail/inconclusive otherwise.
- **Reviewer check:** "Could the abstention gain arise by construction?" — the permutation null answers.

### Test 4 — Assay/gene-transfer generalization
- **Question:** Does calibration learned on some proteins transfer to entirely unseen proteins?
- **Procedure:** GroupKFold by protein/UniProt; report AURC and ECE on held-out groups only.
- **Decision:** Pass iff held-out ECE ≤ 0.03 and held-out abstention gain > 0 at `p < 0.01`.
- **Reviewer check:** "Is this overfit to specific proteins?" — group-disjoint evaluation answers.

### Test 5 — Calibration quality
- **Question:** Are the probabilities trustworthy, not just the rankings?
- **Procedure:** Reliability diagram + ECE (15 bins), wrapper vs native-as-probability.
- **Decision:** Report both; wrapper preferred on calibration iff its ECE is materially lower.
- **Reviewer check:** "Selective prediction is about calibrated confidence — show the reliability."

### Test 6 — Effect size that survives decoding
- **Question:** How large is the benefit, in units that do not inflate with N?
- **Procedure:** Report base adverse rate, selective risk @ 80% and @ 50% coverage, coverage @ a
  target risk, and AURC reduction vs native — all with CIs. ΔAIC, if shown, carries its decoded
  per-sample gain.
- **Decision:** Descriptive; no single pass/fail, but no metric is reported without a CI.
- **Reviewer check:** "Is the big number just big-N?" — decoded gain prevents that.

### Test 7 — Pre-registered scale-up
- **Question:** Do the pilot conclusions hold at full scale (217 assays / 2.47M variants; full ClinVar)?
- **Procedure:** Lock the abstention rule, the feature set, the split scheme, and the decision rules
  above (SHA-256 of the spec) **before** running the full set. Separate single- vs multi-mutant
  regimes. Run once; report whatever results.
- **Decision:** The locked two-directional rules of Tests 1–6 apply unchanged. No post-hoc tuning.
- **Reviewer check:** "Was the full-scale analysis pre-committed?" — the spec hash answers.

> **[Audit amendment]** A scale-up is only a scale-up if it covers the cohort. Gate the run on
> **fetch coverage ≥ 85%** of fetchable items and abort below it; a partial fetch is not a smaller
> random sample. Report digests at **full 64 hex characters** — the earlier briefs' "locked SHA-256
> fingerprints" were 16-character (64-bit) truncations.

---

## 5. Offline validation of the battery (real data, baseline predictors)

To verify the battery itself is correct — **not** to stand in for the AlphaMissense headline — the
full battery was run on **696,311 real ProteinGym single-mutant variants (217 assays, 178 proteins)**
using only transparent, download-free predictors (Grantham, BLOSUM62, |Δhydropathy|) against the real
`DMS_score_bin` labels. This exercises every code path on real labels with a legitimately weak,
non-leaking predictor.

| Quantity | Value | Reading |
|---|---|---|
| Base adverse (deleterious) rate | 0.427 | reference |
| AURC — random | 0.427 | no-skill |
| AURC — best single native (BLOSUM62) | 0.345 | real abstention signal |
| AURC — LISM wrapper (group-OOF) | 0.343 | ~tied with native |
| **Test 1** wrapper − native AURC | **+0.002, 95% CI [−0.003, +0.007]** † | **CI spans 0 → native suffices (negative result)** |
| **Test 3** permutation-null gain | obs 0.084 vs null ≈ 0, **p = 0.000** | **abstention signal is real, not artifact** |
| **Test 4** held-out ECE (group-OOF) | **0.009** | transfers to unseen proteins; well-calibrated |
| **Test 6** selective risk @ 50% coverage | 0.351 (from 0.427 base) | **17.7% relative risk reduction** |
| Coverage @ risk ≤ 0.25 | ~12% | high-precision retained fraction |

> † **[Audit amendment]** This bootstrap mean (+0.0019) disagrees in sign with the point estimate
> implied by the AURC rows above (0.343 − 0.345 = **−0.0022**), by ~40 standard errors of the
> bootstrap mean. Cluster-bootstrap bias (~0.001, unstable sign), tie-breaking (~0.001),
> max-selection over the three baselines (ruled out) and in-sample/OOF optimism (+0.00002, ruled
> out) together do not account for it. The probable cause is that the AURC table and the bootstrap
> were computed on different row subsets or score vectors, in the battery runner. **The verdict is
> unaffected — both readings span zero — but the number should not be published until the cause is
> found.** See [`README.md`](README.md).

**What this validates, stated honestly:**
1. The battery is correctly implemented and well-calibrated on real data (ECE 0.009 out-of-group).
2. **Selective abstention carries real signal** — risk falls well below base rate, permutation
   `p = 0` (Test 3 passes).
3. **The wrapper does *not* beat the single best native predictor** (Test 1 CI spans 0). This is the
   expected, honest outcome: the wrapper's contribution is **calibration and quantified risk
   reduction, not out-ranking a strong native head.** The same will almost certainly hold when
   AlphaMissense is the native score — and that is fine, because the value proposition is the audit,
   not a claim to beat AlphaMissense's ranking.

This is the picture in `pg_riskcoverage.png`: both curves far below the base-rate line (abstention
works), lying almost on top of each other (wrapper ties native).

---

## 6. What running the notebook with AlphaMissense will, and will not, show

- **Will show:** a real, CI-bounded measurement of how much AlphaMissense's confidence reduces
  adverse rate at each coverage on ProteinGym and ClinVar; whether the wrapper adds anything over
  AlphaMissense alone (expected: little — a *negative result is the likely and acceptable outcome*);
  and the per-engine calibration heterogeneity on PoseBusters.
- **Will not show:** that LISM "beats" AlphaMissense, that curvature is a law, or that a fidelity
  floor should be deployed. Those are not claims this instrument makes.

**The honest pitch to DeepMind:** *"A model-agnostic, pre-registered, group-disjoint audit that
quantifies, with confidence intervals, how much abstention a given confidence head buys you — and
tells you, two-directionally, when a wrapper helps and when your own head already suffices."* That is
a useful, defensible contribution precisely because it can return "your head is already good enough."

---

## 7. Claims that must stay separate when pitching

> **[Audit amendment]** Three statements in circulation are each true only in a narrow form, and a
> reviewer will catch any conflation:
>
> 1. **"LISM was run on live AlphaFold DB data."** True — and the ingestion reproduces to one
>    floating-point ULP, three times, on two independent hosts. But that run is a `NULL_CONTROL`: it
>    proves zero-leakage ingestion and the isoform guard. It does **not** validate any positive
>    ClinVar or ProteinGym number. Keep the two sentences apart.
> 2. **"Quadratic coupling is favored across all 5 candidate U definitions."** True of *this
>    reconstruction's* intact channel (VIF ≈ 1.0, outcome = benign). It is **not** confirmation of
>    the brief's +176.08, which used a collapsed single-hop channel with outcome = calibration
>    success. Sign agreement between different analyses confirms neither.
> 3. **"Selective abstention works."** True and well-evidenced — risk 0.427 → 0.351 at 50% coverage,
>    permutation `p = 0.000`. This is the claim to lead with, and it is strong enough to carry the
>    pitch on its own.
