# clinvar-lism — re-run of the LISM channel-intact (VIF) gate

Re-runs the channel-intact gate on the **AlphaMissense × ClinVar** cohort reported in
*LISM: Non-Circular Empirical Calibration & Selective-Abstention Audit*
(Reproducible Technical Brief for Google DeepMind Science, 2026-12-31).

## Why

The brief reports that cohort (N = 59,666, 4,637 genes) with **`VIF = CONST`** and
**ΔAIC(lin − quad) = +176.08**, marked *quad favored*. A constant hop means the
two-hop channel has collapsed. By the manuscript's own gate (§2.2) — and by the
precedent it set for the legislative corpus (§3.3, *"dead-channel non-test"*) — such a
row must be reported as **inconclusive** and excluded from inference, not published as
evidence. It is also the largest real cohort in the brief (62% of the non-null N).

This asks one question: **is that collapse structural, or an artifact of how the hops
were operationalized?**

## Result

| | Brief | This re-run |
|---|---|---|
| VIF | **`CONST`** (collapsed → non-test) | **1.000113** (intact) |
| r(D_enc, D_dec) | — | **−0.010607** (near-orthogonal) |
| Per-gene failures | — | **0 of 432** genes with ≥10 variants |
| Variants | 59,666 | 15,456 (500-gene sample) |

**Gate: PASS.** The `CONST` is an artifact of the brief's hop operationalization, not a
structural property of the cohort. A live, non-constant, near-orthogonal decoding hop
exists on this data.

### Exact reproduction of the brief's own pipeline

The hop definitions below were *inferred and pre-registered*, then computed from live
AlphaFold DB files. Against the brief's `lism_afdb_v6_repro_manifest.json`:

```
             this reconstruction       brief manifest            diff
r            0.24379173637873397       0.24379173637873394       2.8e-17
r²           0.05943441072655812       0.059434410726558105      1.4e-17
VIF          1.0631900756357346        1.0631900756357346        0
```

One floating-point ULP — the residual is summation order. This independently
confirms the brief's AFDB v6 ingestion layer is real and faithfully reported, and
establishes that the hops used here are the brief's own, not substitutes chosen for
this test.

### Cohort reconstruction

ClinVar 2026-12-28, GRCh38, P/LP vs B/LB missense, genes with ≥10 qualifying
variants → **4,656 genes** (4,629 mapping to reviewed human UniProt). The brief
reports **4,637**. Within 0.2%.

### Note on ascertainment

On the full 4-protein AFDB set the hops correlate at r = **+0.244**; on the
ClinVar-ascertained subset they fall to r = **−0.011**. Clinical ascertainment selects
well-studied, high-pLDDT regions (mean D_dec 0.751 vs 0.590) and decorrelates the
hops. The channel is *more* intact on the cohort that matters, not less.

## Colab notebook — full cohort, four tests

[`LISM_ClinVar_Gate_Colab.ipynb`](LISM_ClinVar_Gate_Colab.ipynb) runs the whole audit
against live APIs with no host restrictions, so it can do the **full 4,629-gene cohort**
rather than the 500-gene sample frozen here. `QUICK = True` gives a ~3-minute run;
`QUICK = False` the full cohort in ~40–60 minutes.

Two traps it handles that a naive re-implementation will hit:

1. **The EMBL-EBI file CDN returns HTTP 403 without a browser `User-Agent`.** The JSON API
   works; `/files/*.csv` does not. The notebook demonstrates both and asserts on it.
2. **`fail` in the brief is predictor *error*, not pathogenicity.** ClinVar is ~48%
   pathogenic while the brief's base failure rate is 9.26% — it is AlphaMissense
   disagreeing with ClinVar.

### Test C — the abstention effect reproduces

| | Brief | This run |
|---|---|---|
| Base failure | 0.0926 | **0.1074** |
| After abstention | 0.0340 | **0.0503** @20%, **0.0350** @30% |
| Absolute drop | +0.0586 | **+0.0571** @20% |

The absolute drop — the quantity the brief headlines — reproduces to within 0.0015, and
the brief's 0.0340 endpoint corresponds to ~30% abstention. **This result is real.**

### Test D — the ΔAIC sign is specification-dependent

`E = U·D` needs a capacity term `U` that no supplied artifact defines. Rather than pick
one, the notebook runs a pre-declared specification curve over five candidates:

| `U` specification | ΔAIC (lin − quad) | Favours |
|---|---:|---|
| `U = 1` (null capacity) | **+741.28** | quadratic |
| `U = log(1+variants_in_gene)` | **−121.10** | **linear** |
| `U = log(1+protein_length)` | **+990.23** | quadratic |
| `U = mean_pLDDT/100` | **+457.83** | quadratic |
| `U = log(1+len) × mean_pLDDT/100` | **+627.06** | quadratic |

**On this draw the sign is not stable.** Four specifications favour quadratic, one
favours linear, and none lands near the published **+176.08**.

### The 2027-01-01 scale-up run — why it is not yet a confirmation

A subsequent run over all 4,618 genes returned all five specifications positive
(+1013.88 to +2533.29) and was read as confirming robustness. Three problems block that
reading, and they are recorded here rather than resolved away.

**(a) It was not the full cohort — it was 30.6% of it.** The run fetched
**1,413 of 4,618** proteins. Probing the missing accessions directly: **39/40 succeed at
concurrency 1** and **56/60 at concurrency 8** (the 4 failures there being genuine 404s —
about 6–7% of proteins have no AlphaMissense file). The loss was **EMBL-EBI throttling at
16 workers**, not absence. The data is there; the run dropped it.

**(b) The retained subset is compositionally shifted**, so it is not a smaller random
sample: pathogenic fraction **0.483 → 0.414**, variants per gene **33.7 → 29.8**. Larger,
variant-rich proteins have larger files and drop out preferentially under throttling.

**(c) ΔAIC scales with N, so the larger numbers are not stronger evidence.** Against an
N ratio of 2.70 between the two runs:

| `U` specification | 500-gene | scale-up | ratio |
|---|---:|---:|---:|
| `U = 1` | +741.28 | +1917.90 | 2.59 |
| `U = log(1+protein_length)` | +990.23 | +2533.29 | 2.56 |
| `U = mean_pLDDT/100` | +457.83 | +1146.02 | 2.50 |
| `U = log(1+len) × mean_pLDDT/100` | +627.06 | +1621.24 | 2.59 |
| **`U = log(1+variants_in_gene)`** | **−121.10** | **+1013.88** | **−8.37** |

Four specifications scale at 2.50–2.59 — the *same per-observation effect* on more data,
carrying no new information. Only the specification that was already in doubt breaks the
pattern, and it breaks it by **changing sign between two subsets of the same cohort**.

**That is instability across draws, not robustness.** The honest status is unchanged:
one specification gives two different answers on two different subsets, and the question
stays open until a run with ≥85% coverage settles it. Compare **ΔAIC per 1,000
observations**, never raw ΔAIC, across runs of different size.

A further unresolved point: the brief's **+176.08 at N = 59,666** is **+2.95 per 1k**,
while these reconstructions give **+24 to +61 per 1k** — an effect 8–20× stronger than
published. Combined with the channel difference (brief `VIF = CONST`, here ≈ 1.0), this
reconstruction is **not** reproducing the brief's ClinVar analysis; it is a different
analysis on a differently-constructed channel, and should not be cited as confirming it.

The notebook now enforces `WORKERS = 6` and a hard **85% coverage gate** that aborts
rather than reporting a partial fetch as a full-cohort result.

## What this does and does not license

It **removes the disqualification**. It does **not** reinstate the +176.08.

The ΔAIC re-fit was **not attempted**. The constitutive form is `E = U·D`, and the
capacity term **`U` is not defined** in the brief, the AFDB manifest, the RFC 8259
ProteinGym JSON, or anywhere in this repository. Without `U` that number cannot be
reproduced by anyone. Selecting a `U` after seeing the gate result would be a
forking-paths error, so it is left undone.

**Status of the row: gate-eligible, still unreproducible.** It should stay out of the
results table until `U` is specified and the fit re-run on the intact channel — at
which point it may return larger, smaller, or with the opposite sign.

## Layout

```
clinvar-lism/
├── README.md
├── prereg/
│   ├── clinvar_gate_prereg.json     pre-registration, locked before execution
│   └── MANIFEST.sha256.json         full 64-char SHA-256 of spec + fixture
├── data/
│   ├── clinvar_cohort_frozen.tsv.gz 15,456 matched variants (the fixture)
│   └── sample_genes.tsv             the seed-11 500-gene sample
├── test_clinvar_gate.py             offline verifier — no network, no deps
├── fetch_clinvar_gate.py            live rebuild of the cohort from source
├── fetch_afdb_reproduction.py       live ULP-exact reproduction of the AFDB manifest
├── results_clinvar_gate.json
└── results_afdb_reproduction.json
```

## Reproducing

Offline, from the frozen fixture — no network, no dependencies beyond the standard
library:

```bash
python3 clinvar-lism/test_clinvar_gate.py
```

Exits non-zero if any check fails. To rebuild from live sources instead (requires
network access to `ftp.ncbi.nlm.nih.gov`, `rest.uniprot.org`, `alphafold.ebi.ac.uk`),
see `fetch_clinvar_gate.py`; note ClinVar is a rolling release, so a later snapshot
will not reproduce these counts exactly.

## Fixture schema

`data/clinvar_cohort_frozen.tsv.gz` — tab-separated, gzipped, 15,456 rows:

| column | meaning |
|---|---|
| `gene` | HGNC symbol |
| `uniprot` | reviewed human accession |
| `variant` | 1-letter protein change, e.g. `N430S` |
| `clinvar_label` | 1 = pathogenic/likely, 0 = benign/likely |
| `am_pathogenicity` | AlphaMissense score, AFDB v6 |
| `plddt` | AlphaFold pLDDT at the substituted residue |

Hops are derived, not stored: `D_enc = |am_pathogenicity − 0.5| × 2`,
`D_dec = plddt / 100`.
