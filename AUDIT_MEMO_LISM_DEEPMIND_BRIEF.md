# Independent Audit — *LISM: Non-Circular Empirical Calibration & Selective-Abstention Audit*

**Subject:** Reproducible Technical Brief for Google DeepMind Science, 31 December 2026
**Audit date:** 1 January 2027
**Method:** Independent re-execution against live EMBL-EBI AlphaFold DB v6, NCBI ClinVar
(2026-12-28 release) and UniProt. No artifact was taken on trust; every claim was either
recomputed from source or marked unverifiable.
**Evidence:** [`clinvar-lism/`](clinvar-lism/) — pre-registration, frozen fixture, offline
verifier, Colab notebook, full-length SHA-256 manifest.

---

## 1. Verdict summary

| # | Claim | Verdict |
|---|---|---|
| 1 | AFDB v6 live ingestion (`providerId=GDM`, v6, 4,232 residues, N=80,408) | ✅ **Reproduced to 1 ULP**, three times, two hosts |
| 2 | DMD isoform guard (`NO_CANONICAL_ENTRY_ONLY_14_ISOFORMS`) | ✅ **Verified true** |
| 3 | Abstention effect (9.26% → 3.40%, drop +0.0586) | ✅ **Reproduced**, three runs |
| 4 | Cohort definition (4,637 genes) | ✅ **Recovered** to within 0.4% |
| 5 | ClinVar channel `VIF = CONST` | ⚠️ **Operationalization artifact** — live VIF ≈ 1.0003 |
| 6 | **ClinVar ΔAIC +176.08 "quad favored"** | ⛔ **Single-hop — cannot bear the claim** |
| 7 | Headline `N = 177,033` | ⛔ **45.4% is null control** |
| 8 | Pooled PoseBusters ΔAIC +6.45 | ⛔ **Averages opposite-signed subgroups** |
| 9 | "Locked SHA-256 content fingerprints" | ⛔ **64-bit truncations; cover nothing** |
| 10 | "preventing 70,015 unverified isoform rows" | ⚠️ **Mislabelled** (actual: 283,670) |

**Bottom line.** The brief's ingestion layer is real and independently verified to
floating-point precision — the strongest asset in the package, and currently undersold.
Its abstention result replicates. Its headline coupling result does not survive audit, for
a structural reason that no re-fit can repair.

---

## 2. What verified

### 2.1 The AFDB v6 pipeline reproduces exactly

Hop definitions were *inferred from the artifacts*, pre-registered, then computed from live
files. Against `lism_afdb_v6_repro_manifest.json`:

```
             independent reconstruction   published manifest        diff
r            0.24379173637873397          0.24379173637873394       2.8e-17
r²           0.05943441072655812          0.059434410726558105      1.4e-17
VIF          1.0631900756357346           1.0631900756357346        0
N            80408                        80408                     0
```

One floating-point ULP; the residual is summation order. Reproduced **three times on two
independent hosts**. An outside party recovered the hop construction from the published
artifacts alone and hit the numbers to the last bit.

This also establishes the hops as **the brief's own**, not substitutes:
`D_enc = |am_pathogenicity − 0.5| × 2`, `D_dec = pLDDT / 100`.

Structural claims confirmed against live data: `providerId = GDM` and AFDB v6 on all five
accessions; TP53+BRAF+BRCA1+EGFR canonical = **4,232 residues exactly**; 4,232 × 19 =
**80,408**.

### 2.2 The isoform guard is real

P11532 (DMD) has **14 AFDB entries, all isoform-suffixed (`P11532-2` … `-18`), zero
canonical**. The skip reason is literally true and the guard is correct behaviour. Credit
where due — this is the kind of check most pipelines omit.

### 2.3 The abstention effect replicates

First, a decoding note the brief should state explicitly: **`fail` is predictor error, not
pathogenicity.** ClinVar is ~48% pathogenic while the brief's base failure rate is 9.26% —
the quantity is AlphaMissense disagreeing with ClinVar. On that reading:

| Run | N | Base | After 20% | Absolute drop |
|---|---:|---:|---:|---:|
| A (500 genes) | 15,456 | 0.1074 | 0.0503 | **+0.0571** |
| B | 41,687 | 0.1227 | 0.0624 | **+0.0603** |
| C | 95,509 | 0.1170 | 0.0573 | **+0.0597** |
| **Published** | 59,666 | 0.0926 | 0.0340 | **+0.0586** |

The absolute drop — the headline quantity — reproduces in all three runs to within 0.0017,
and the published 0.0340 endpoint corresponds to ~30% abstention. **This result is sound.**

### 2.4 The cohort definition is recoverable

ClinVar GRCh38, P/LP vs B/LB missense, genes with ≥10 qualifying variants → **4,656 genes**
(4,629 mapping to reviewed UniProt). Published: **4,637**. Within 0.4%.

---

## 3. Finding 1 (critical) — ΔAIC +176.08 is a single-hop number

### The construction, identified

Two clues fix it. `VIF = CONST` means one hop had *literally zero variance*, so `D_dec` was
constant. And the 9.26% failure rate means the outcome is AlphaMissense/ClinVar agreement.
Scoring a grid against the published fingerprint (AUC is the sharpest discriminator):

| Construction | N | fail | AUC | ΔLL | ΔAIC/1k |
|---|---:|---:|---:|---:|---:|
| threshold 0.5, all variants | 15,456 | 0.1074 | 0.8232 | −0.0651 | +10.18 |
| `am_class`, Amb = miss | 15,456 | 0.1376 | 0.8795 | −0.1468 | −16.48 |
| **`am_class`, Amb excluded** | **14,555** | **0.0842** | **0.7940** | **−0.0406** | **+7.46** |
| **Published** | 59,666 | 0.0926 | 0.8069 | −0.0595 | +2.95 |

AUC matches to **1.6%**, failure rate to **9%**. The brief's own arithmetic is consistent:
`ΔAIC = 2N(ll_lin − ll_quad) = 167.1` vs reported 176.08, within 4-dp rounding.

### The consequence

**With `D_dec` constant, the two-hop product is mathematically identical to a single-hop
fit on `D_enc` alone.** Since `D = D_enc · c` and logistic features are standardised, the
constant is absorbed. Verified numerically at c ∈ {1.0, 0.73, 0.5}: **ΔAIC = 157.3839 in
every case**, identical to 1e-6.

The manuscript's *only* stated rationale for expecting quadratic over linear is two-hop
compounding — that `D = D_enc · D_dec` punishes degradation super-linearly. A constant
`D_dec` removes the second hop entirely.

> **+176.08 cannot support or refute a two-hop coupling claim, whatever its sign or
> magnitude.** It measures the curvature of AlphaMissense call confidence against
> calibration success. That is a real and interesting quantity — but not the one it is
> cited for.

This is not a defect the number can be re-fitted out of. It requires a live `D_dec`.

### The channel is repairable

Good news: the collapse is **not structural**. On live data with a genuine decoding hop:

| Run | Variants | VIF | Per-gene failures |
|---|---:|---:|---:|
| A | 15,456 | **1.000113** | 0 / 432 |
| B | 41,687 | **1.000548** | 3 / 1,305 |
| C | 95,509 | **1.000275** | 10 / 2,899 (0.3%) |

The hops are near-orthogonal (r = −0.0106 to −0.0234). Clinical ascertainment selects
well-studied, high-pLDDT regions and *decorrelates* them, so the channel is more intact on
the cohort that matters, not less.

**Recommended action:** withdraw +176.08 from the results table; re-fit on the intact
channel with `U` specified; report the new value as a single pre-registered number.

---

## 4. Finding 2 — `U` is undefined

`E = U·D` requires a capacity term that appears in no supplied artifact: not the brief, the
AFDB manifest, the RFC 8259 JSON, or the repository. Rather than select one post hoc, a
pre-declared specification curve over five candidates was run. Normalised to ΔAIC per 1,000
observations (the only quantity comparable across runs of different N):

| `U` | A (N=15,456) | B (N=41,687) | C (N=95,509) |
|---|---:|---:|---:|
| `1` | +47.96 | +46.01 | +45.60 |
| `log(1+variants_in_gene)` | −7.84 | +24.32 | +22.73 |
| `log(1+protein_length)` | +64.07 | +60.77 | +62.02 |
| `mean_pLDDT/100` | +29.62 | +27.49 | +26.05 |
| `log(1+len) × mean_pLDDT/100` | +40.57 | +38.89 | +37.57 |

Runs B and C agree to within **0.40–1.59 per 1k on every specification** despite coverage
differing by 2.2×. **Sign stability is supported**; an earlier audit finding of
specification-dependence rested on run A alone and is retracted (see §7).

`U` should nonetheless be stated. The *magnitude* varies by a factor of ~2.7 across
specifications, so no single figure is quotable without it.

**Note on ΔAIC:** it scales linearly with N. Four specifications scale at 2.50–2.59 between
runs A and B against an N ratio of 2.70 — the same per-observation effect on more data.
Larger ΔAIC on a larger cohort is not stronger evidence. Report ΔAIC per 1,000 observations.

---

## 5. Findings 3–6 — presentation and provenance

**Headline `N = 177,033` is 45.4% null control.** 96,625 real rows + 80,408 rows that carry
zero inferential content by construction. The brief correctly labels row 4 `NULL_CONTROL`,
but the front-page total merges them. *Lead with 96,625 and cite the null control
separately.*

**Pooled PoseBusters ΔAIC +6.45 averages opposite signs.** The brief's own §2 decomposition
shows DeepDock +8.73, EquiBind +3.92, Uni-Mol +1.37 favouring quadratic while **DiffDock
−5.38 and TankBind −3.23 favour linear**, with GOLD/Vina tied. *The decomposition is the
finding; the pooled figure should not appear as a verdict.*

**Provenance does not hold.** The "locked SHA-256 content fingerprints"
(`40c825bf2ab7d2dc`, `8e1d6cdc538cc7ec`, `b756654ff735af3f`, `da7de92a34fbd760`) are **16
hex characters = 64 bits**, not 256 — roughly 2³² collision resistance, and they live
*inside* the files they would authenticate. `MANIFEST.sha256` contains exactly one line,
for `RESULTS.md`, which is about LLM fabrication gating and contains no LISM content. **No
LISM artifact is covered by any manifest.** *Publish full 64-character digests over every
artifact.*

**`70,015` is mislabelled.** Described as "unverified isoform rows" prevented, but
70,015 = 3,685 × 19, where 3,685 is the *canonical* DMD length — which is not in AFDB at
all. The isoform rows actually present total 14,930 residues → **283,670 rows**. Both are
defensible quantities; the label attaches the wrong one.

---

## 6. Reproducing this audit

```bash
python3 clinvar-lism/test_clinvar_gate.py     # offline, stdlib only, no network
```

Exits non-zero on failure. For the live rebuild, `clinvar-lism/LISM_ClinVar_Gate_Colab.ipynb`
runs all four tests against source APIs.

Two traps that will break a naive re-implementation:

1. **EMBL-EBI's file CDN may return HTTP 403 without a browser `User-Agent`** — the JSON API
   works, `/files/*.csv` may not. This is IP- and region-dependent, not universal.
2. **EBI throttles concurrency.** At 16 workers a full-cohort run retained only 30.6% of
   proteins, silently. Use ≤6 workers; the notebook now aborts below 85% coverage.

---

## 7. Corrections to this audit's own earlier findings

Recorded rather than quietly amended, on the same standard applied above.

- **"ΔAIC is specification-dependent" — retracted.** Based on run A (459 genes), where
  `U = log(1+variants_in_gene)` gave −7.84 per 1k. Two larger runs give +24.32 and +22.73.
  Run A was underpowered for that term specifically: `variants_in_gene` is a gene-level
  covariate, so its effective sample size is the gene count (459), not the variant count.
- **"The 403 requires a browser User-Agent" — narrowed.** IP/region-dependent; one host
  received HTTP 200 without it.
- **"The 8–21× effect-size gap is unexplained" — resolved** (§3). It was this audit using
  the wrong outcome and an intact channel where the brief used a collapsed one.
- **Coverage gate claim.** Run C was reported as executed with the 85% gate in place. It
  was not: its printed spec lacks the `validity_gates` key and its SPEC SHA-256
  (`6ce86975…`) is byte-identical to the pre-patch run. The result stands on the B/C
  convergence argument; the gate remains unexercised.

---

## 8. Recommended changes to the brief

1. **Withdraw ΔAIC +176.08** from the ClinVar row pending a re-fit on an intact channel
   with `U` specified. Replace with "channel collapsed — not a two-hop test".
2. **State `U` explicitly** wherever `E = U·D` appears, and report ΔAIC per 1,000
   observations so figures are comparable across cohorts.
3. **Change the headline to `N = 96,625`**, citing the 80,408-row null control separately.
4. **Replace pooled PoseBusters +6.45** with the per-engine decomposition.
5. **Publish full 64-character SHA-256 digests** covering every artifact, in a manifest
   external to them.
6. **Define `fail` explicitly** as predictor/ClinVar disagreement. It currently reads as
   pathogenicity and is 5× off under that reading.
7. **Correct the 70,015 figure** or relabel it as the canonical-length count.
8. **Lead with the reproduction result.** That an independent party recovered the hop
   construction from the artifacts and matched r, r² and VIF to one ULP is the most
   credible thing in the package, and it currently appears nowhere.

---

## 9. Reconciliation with the selective-abstention package

A parallel workstream produced a selective-abstention battery, a test protocol, and a
second short memo. Its direction — **retire the curvature headline, lead with selective
abstention** — is correct and was reached independently. Its protocol §2.1 converges with
§4 above on the N-scaling point. Three items need resolving before anything circulates.

**(a) The short `LISM_Audit_Memo.md` contradicts this audit and must not ship.** It states
"Test D: VERIFIED (quadratic coupling favored across all 5 candidate U definitions under
full-scale cohort estimation)". That conflates two different analyses: Test D's sign
stability holds for *this reconstruction's* intact channel with outcome = benign, whereas
the brief's +176.08 used a collapsed single-hop channel with outcome = calibration success
(§3). Sign agreement between different analyses is not confirmation of either. It also
describes a **67.4%-coverage run on the pre-patch notebook** as full-scale. Its Tests A–C
are sound and are covered with fuller evidence here. Superseded.

**(b) The protocol understates the ClinVar case.** §2.1 treats the ΔAIC as real-but-
negligible curvature inflated by N — true for ProteinGym and PoseBusters, too weak for
ClinVar, where a constant `D_dec` makes it not a two-hop measurement at any magnitude. A
replacement clause is proposed in [`selective-abstention/README.md`](selective-abstention/README.md).

**(c) The battery's decisive statistic has an unexplained sign discrepancy.** Point
estimate `AURC(D) − AURC(BLOSUM62) = −0.0022` (wrapper better) against a bootstrap mean of
`+0.0019` (wrapper worse) — ~40 standard errors of the bootstrap mean apart, so not Monte
Carlo noise. Cluster-bootstrap bias was tested on synthetic grouped data and **rejected**
(−0.00011 on a −0.013 effect); stable-sort tie-breaking on BLOSUM62's ~20 distinct values
explains only ~0.001. The Test 1 conclusion is unaffected — both readings span zero, so
"native suffices" stands — but the cause should be found before the number is published.

**What the battery establishes, and it is worth having:** on 696,311 real ProteinGym single
mutants across 217 assays, selective abstention carries genuine signal (risk 0.427 → 0.351
at 50% coverage, permutation p = 0.000, out-of-group ECE 0.009), while a calibrated wrapper
does **not** out-rank the best single native predictor. That negative is the credible
result, and it generalises the recommendation in §8: the defensible claim is that LISM
*quantifies* what a confidence head buys, two-directionally — not that it beats one.

---

## 10. Assessment

The brief is not overstated everywhere, and the parts that hold are genuinely strong: the
ingestion layer is verifiable and verified, the isoform guard is correct, the abstention
result replicates across three independent runs. These are real contributions.

The coupling result is the problem, and the problem is structural rather than numerical.
`VIF = CONST` was not a reporting quirk — it records that the analysis ran on a collapsed
single-hop channel, which makes the resulting ΔAIC mathematically incapable of bearing the
two-hop claim it is cited for. The channel-intact gate in the manuscript (§2.2) was
designed to catch exactly this, and it did; the row was published anyway.

That gate is the project's best methodological instrument. Honouring it here costs one
number and strengthens everything around it.
