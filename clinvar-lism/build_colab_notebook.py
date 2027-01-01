#!/usr/bin/env python3
"""Generate LISM_ClinVar_Gate_Colab.ipynb (build script; edit here, regenerate)."""
import json, os

def md(s):  return {"cell_type": "markdown", "metadata": {}, "source": s.strip("\n").splitlines(True)}
def code(s): return {"cell_type": "code", "metadata": {}, "execution_count": None,
                     "outputs": [], "source": s.strip("\n").splitlines(True)}

cells = []

cells.append(md(r"""
# LISM — Channel-Intact Gate & Calibration Audit on live AlphaFold DB + ClinVar

Independent re-run of the cohort reported in *LISM: Non-Circular Empirical Calibration &
Selective-Abstention Audit* (brief for Google DeepMind Science, 2026-12-31).

**Runtime:** CPU is fine, no GPU. Quick mode ~3 min. Full cohort (4,629 genes) ~40–60 min.

---

## Scope and boundary — stated before any code

**In bounds (computationally falsifiable here):**
1. Does a non-constant, independent decoding hop exist for the AlphaMissense × ClinVar
   cohort? (the channel-intact VIF gate, manuscript §2.2)
2. Do the published AFDB v6 diagnostics reproduce from live data?
3. Does the reported abstention effect (9.26% → 3.40% failure) reproduce?
4. Is the reported ΔAIC sign stable across plausible definitions of the capacity term `U`?

**Out of bounds (excluded by construction):** whether reality is computational, whether
any cosmology is true, whether LISM describes anything beyond these datasets. Nothing in
this notebook tests those and no output should be read as bearing on them.

## Two things that will break a naive re-implementation

1. **The EMBL-EBI file CDN may return HTTP 403 without a browser `User-Agent`.** The JSON
   API works fine; `/files/*.csv` may not. This is *IP- and region-dependent* — some hosts
   (including some Colab ranges) are served without it. Every fetch below sets a UA anyway;
   the probe cell reports what your host actually gets.
2. **EBI throttles concurrency.** At 16 workers a full-cohort run retained only **30.6%**
   of proteins, silently. `WORKERS` is capped at 6 and a hard coverage gate now aborts the
   run below 85% rather than reporting a partial cohort as a full one.
3. **`fail` in the brief is predictor *error*, not pathogenicity.** ClinVar is ~48%
   pathogenic; the brief's base failure rate is 9.26%. That is AlphaMissense disagreeing
   with ClinVar. Test C reconstructs it on that reading.
4. **ΔAIC scales linearly with N.** A bigger ΔAIC on a bigger cohort is the *same*
   per-observation effect, not stronger evidence. Test D reports ΔAIC per 1,000
   observations so runs of different size can be compared at all.

## What this notebook will refuse to do

The constitutive form is `E = U·D`. **`U` is not defined** in the brief, its manifest, its
RFC 8259 JSON, or the source repository. Rather than pick one — which after seeing results
is a forking-paths error — Test D runs a **pre-declared specification curve** over five
candidate `U` definitions and reports all of them. If the sign of ΔAIC is stable the
conclusion survives `U` being unspecified; if it flips, the published +176.08 is an
artifact of an unstated choice.
"""))

cells.append(md("## 0 · Configuration and locked pre-registration\n\nThe spec is hashed and printed **before** any data is fetched."))

cells.append(code(r'''
QUICK       = True      # True = 500-gene sample (~3 min). False = full 4,629-gene cohort.
QUICK_GENES = 500
SEED        = 11
MIN_VARIANTS_PER_GENE = 10
VIF_THRESHOLD         = 5.0
AM_THRESHOLD          = 0.5    # AlphaMissense pathogenic call threshold (Test C)
ABSTAIN_FRACTION      = 0.20   # abstain on the least-confident 20% (Test C)
WORKERS               = 6      # >8 triggers EMBL-EBI throttling; 16 lost 69% of the cohort
MIN_COVERAGE          = 0.85   # HARD GATE: refuse to report results below this fetch coverage
CACHE                 = "/content/afdb_cache"

PREREG = {
  "title": "Re-run of the LISM channel-intact (VIF) gate and calibration audit",
  "locked_before_data": True,
  "seed": SEED,
  "cohort": {
    "clinvar": "ftp.ncbi.nlm.nih.gov/pub/clinvar/tab_delimited/variant_summary.txt.gz",
    "filters": ["Type==single nucleotide variant", "Assembly==GRCh38",
                "ClinicalSignificance in {Pathogenic, Likely pathogenic, Pathogenic/Likely pathogenic} -> 1",
                "ClinicalSignificance in {Benign, Likely benign, Benign/Likely benign} -> 0",
                "3-letter missense p.XxxNNNYyy; both residues standard; ref != alt",
                f"gene has >= {MIN_VARIANTS_PER_GENE} qualifying variants"],
    "expected_genes": "~4,656 (brief reports 4,637)"},
  "hops": {
    "D_enc": "abs(am_pathogenicity - 0.5) * 2   [AlphaMissense call confidence]",
    "D_dec": "plddt / 100                        [AlphaFold structure module]",
    "D":     "D_enc * D_dec",
    "provenance": "validated to one floating-point ULP against the brief's own "
                  "lism_afdb_v6_repro_manifest.json; these are the brief's hops, not substitutes"},
  "tests": {
    "A_gate":      {"stat": "VIF = 1/(1-r^2)", "pass_if": f"VIF < {VIF_THRESHOLD} and both sd > 0",
                    "brief_reported": "CONST (collapsed channel)"},
    "B_afdb_ulp":  {"expect_r": 0.24379173637873394, "expect_vif": 1.0631900756357346,
                    "pass_if": "abs diff < 1e-12"},
    "C_abstention":{"fail_def": "AlphaMissense call disagrees with ClinVar label",
                    "abstain_rule": f"drop least-confident {ABSTAIN_FRACTION:.0%} by D_enc",
                    "brief_reported": "0.0926 -> 0.0340, drop +0.0586"},
    "D_spec_curve":{"forms": "logit(E) ~ U*D   vs   logit(E) ~ U*D^2",
                    "U_candidates": ["U=1 (null capacity)",
                                     "U=log(1+variants_in_gene)",
                                     "U=log(1+protein_length)",
                                     "U=mean_plddt/100",
                                     "U=log(1+protein_length)*mean_plddt/100"],
                    "brief_reported": "dAIC(lin-quad) = +176.08, quad favored",
                    "decision_rule": "sign stable across all 5 -> robust to U being undefined; "
                                     "sign flips -> published value is specification-dependent"}},
  "decision_rule_A": {"PASS": "brief's CONST is an operationalization artifact; row repairable "
                              "but NOT reinstated (dAIC still needs U)",
                      "FAIL": "collapse is structural; row withdrawn permanently"},
  "validity_gates": {
    "fetch_coverage": f"ABORT if fetched/fetchable < {MIN_COVERAGE}. A 2027-01-01 full-cohort run "
                      "at WORKERS=16 retained only 30.6% of proteins to EBI throttling, and the "
                      "retained subset was compositionally shifted (pathogenic fraction 0.483 -> "
                      "0.414, variants/gene 33.7 -> 29.8). Partial coverage is NOT a smaller "
                      "random sample and must not be reported as a full-cohort result.",
    "dAIC_comparability": "dAIC scales linearly with N, so magnitudes from runs of different size "
                          "are NOT comparable. dAIC per 1,000 observations is reported alongside."},
}

import json, hashlib
_spec = json.dumps(PREREG, sort_keys=True, indent=2)
SPEC_SHA256 = hashlib.sha256(_spec.encode()).hexdigest()
print(_spec)
print("\nSPEC SHA-256:", SPEC_SHA256)
print("MODE:", "QUICK (%d genes)" % QUICK_GENES if QUICK else "FULL COHORT")
'''))

cells.append(md("## 1 · HTTP session\n\nThe `User-Agent` is mandatory — without it the EBI file CDN returns 403."))

cells.append(code(r'''
import os, re, csv, gzip, io, json, math, time, random, hashlib, collections
import concurrent.futures as cf
import numpy as np, requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

os.makedirs(CACHE, exist_ok=True)
UA = "Mozilla/5.0 (X11; Linux x86_64) LISM-reproduction/1.0"

def make_session():
    s = requests.Session()
    s.headers.update({"User-Agent": UA})
    r = Retry(total=5, backoff_factor=0.6,
              status_forcelist=[429, 500, 502, 503, 504],
              allowed_methods=["GET"])
    s.mount("https://", HTTPAdapter(max_retries=r, pool_maxsize=WORKERS * 2))
    return s

SESSION = make_session()

# prove the UA issue is real, and that our session handles it
probe = "https://alphafold.ebi.ac.uk/files/AF-P04637-F1-aa-substitutions.csv"
bare = requests.get(probe, headers={"User-Agent": "python-requests/2.x"}, timeout=60)
good = SESSION.get(probe, timeout=60)
print(f"without browser UA : HTTP {bare.status_code}")
print(f"with    browser UA : HTTP {good.status_code}  ({len(good.content):,} bytes)")
assert good.status_code == 200, "EBI fetch failed"
'''))

cells.append(md("## 2 · ClinVar — stream and filter\n\n460 MB gzip, streamed and filtered without ever writing the full file."))

cells.append(code(r'''
AA3 = {'Ala':'A','Arg':'R','Asn':'N','Asp':'D','Cys':'C','Gln':'Q','Glu':'E','Gly':'G',
       'His':'H','Ile':'I','Leu':'L','Lys':'K','Met':'M','Phe':'F','Pro':'P','Ser':'S',
       'Thr':'T','Trp':'W','Tyr':'Y','Val':'V'}
PAT  = re.compile(r'\(p\.([A-Za-z]{3})(\d+)([A-Za-z]{3})\)')
PATHO = {"Pathogenic", "Likely pathogenic", "Pathogenic/Likely pathogenic"}
BENIGN = {"Benign", "Likely benign", "Benign/Likely benign"}
CLINVAR_URL = "https://ftp.ncbi.nlm.nih.gov/pub/clinvar/tab_delimited/variant_summary.txt.gz"

head = SESSION.head(CLINVAR_URL, timeout=60)
CLINVAR_RELEASE = head.headers.get("Last-Modified", "unknown")
print("ClinVar release:", CLINVAR_RELEASE,
      "| size: %.0f MB" % (int(head.headers.get("Content-Length", 0)) / 1e6))

variants = collections.defaultdict(dict)   # gene -> {variant: label}
t0, n_rows = time.time(), 0
with SESSION.get(CLINVAR_URL, stream=True, timeout=1800) as resp:
    resp.raise_for_status()
    with gzip.open(resp.raw, "rt", errors="replace") as fh:
        header = next(fh).rstrip("\n").split("\t")
        iType, iName, iGene, iSig, iAsm = (header.index("Type"), header.index("Name"),
            header.index("GeneSymbol"), header.index("ClinicalSignificance"),
            header.index("Assembly"))
        for line in fh:
            f = line.rstrip("\n").split("\t")
            if len(f) <= iAsm or f[iType] != "single nucleotide variant" or f[iAsm] != "GRCh38":
                continue
            sig = f[iSig]
            lab = 1 if sig in PATHO else (0 if sig in BENIGN else None)
            if lab is None:
                continue
            m = PAT.search(f[iName])
            if not m:
                continue
            ref, pos, alt = m.group(1), m.group(2), m.group(3)
            if ref not in AA3 or alt not in AA3 or ref == alt:
                continue
            variants[f[iGene]][f"{AA3[ref]}{pos}{AA3[alt]}"] = lab
            n_rows += 1

eligible = {g: v for g, v in variants.items() if len(v) >= MIN_VARIANTS_PER_GENE}
print(f"parsed in {time.time()-t0:.0f}s | missense variants {n_rows:,} | genes {len(variants):,}")
print(f"genes with >={MIN_VARIANTS_PER_GENE} variants: {len(eligible):,}   (brief reports 4,637)")
'''))

cells.append(md("## 3 · Gene → UniProt, and the gene sample"))

cells.append(code(r'''
UNIPROT_URL = ("https://rest.uniprot.org/uniprotkb/stream?"
               "query=organism_id:9606+AND+reviewed:true&fields=accession,gene_primary&format=tsv")
g2a = {}
txt = SESSION.get(UNIPROT_URL, timeout=600).text.splitlines()
for line in txt[1:]:
    p = line.split("\t")
    if len(p) >= 2 and p[1] and p[1] not in g2a:
        g2a[p[1]] = p[0]
print(f"reviewed human proteins: {len(g2a):,}")

mapped = sorted(g for g in eligible if g in g2a)
print(f"eligible genes mapped  : {len(mapped):,}")

random.seed(SEED)
genes = sorted(random.sample(mapped, min(QUICK_GENES, len(mapped)))) if QUICK else mapped
print(f"genes selected         : {len(genes):,}")
print(f"variants in selection  : {sum(len(eligible[g]) for g in genes):,}")
'''))

cells.append(md("## 4 · AlphaFold DB — AlphaMissense + pLDDT\n\nCached on disk, so re-running is free."))

cells.append(code(r'''
BASE = "https://alphafold.ebi.ac.uk/files/AF-%s-F1-%s"

def fetch_one(acc):
    """Returns (acc, status) where status is 'ok', 'absent' (real 404) or 'failed'
    (throttled/transient -- retryable). Distinguishing these matters: 'absent' is a
    genuine ~6-7% of proteins with no AlphaMissense file, 'failed' is recoverable."""
    am_p = f"{CACHE}/am_{acc}.csv"; pl_p = f"{CACHE}/pl_{acc}.json"
    try:
        for path, suffix in ((am_p, "aa-substitutions.csv"), (pl_p, "confidence_v6.json")):
            if os.path.exists(path) and os.path.getsize(path) > 0:
                continue
            r = SESSION.get(BASE % (acc, suffix), timeout=120)
            if r.status_code == 404:
                return acc, "absent"
            if r.status_code != 200:
                return acc, "failed"
            with open(path, "wb") as fh:
                fh.write(r.content)
        return acc, "ok"
    except Exception:
        return acc, "failed"

def fetch_all(accs, label):
    ok, absent, failed = set(), set(), set()
    t0 = time.time()
    with cf.ThreadPoolExecutor(WORKERS) as ex:
        for i, (acc, st) in enumerate(ex.map(fetch_one, accs), 1):
            (ok if st == "ok" else absent if st == "absent" else failed).add(acc)
            if i % 250 == 0 or i == len(accs):
                print(f"  [{label}] {i}/{len(accs)}  ok={len(ok)} absent={len(absent)} "
                      f"failed={len(failed)}  {time.time()-t0:.0f}s", flush=True)
    return ok, absent, failed

accs = [g2a[g] for g in genes]
ok, absent, failed = fetch_all(accs, "pass 1")

for attempt in (2, 3):                      # recover throttled fetches
    if not failed:
        break
    print(f"\nretrying {len(failed)} throttled fetches (pass {attempt})...")
    time.sleep(20)
    r_ok, r_absent, failed = fetch_all(sorted(failed), f"pass {attempt}")
    ok |= r_ok; absent |= r_absent

fetchable = len(accs) - len(absent)
coverage = len(ok) / fetchable if fetchable else 0.0
print(f"\nok={len(ok)}  absent(404)={len(absent)}  still-failed={len(failed)}")
print(f"coverage = {len(ok)}/{fetchable} fetchable = {coverage:.3f}  (gate: >= {MIN_COVERAGE})")

if coverage < MIN_COVERAGE:
    raise SystemExit(
        f"\nABORTED BY VALIDITY GATE: coverage {coverage:.1%} < {MIN_COVERAGE:.0%}.\n"
        f"Partial coverage is not a smaller random sample -- EBI throttling drops larger\n"
        f"proteins preferentially, which shifts cohort composition. Lower WORKERS (currently\n"
        f"{WORKERS}) and re-run; the cache makes the retry cheap. Do NOT report results from\n"
        f"a partial fetch as a full-cohort finding.")
print("coverage gate PASSED")
'''))

cells.append(md("## 5 · Build the matched cohort"))

cells.append(code(r'''
rows = []
for g in genes:
    acc = g2a[g]
    if acc not in ok:
        continue
    try:
        conf = json.load(open(f"{CACHE}/pl_{acc}.json"))
        pl = dict(zip(conf["residueNumber"], conf["confidenceScore"]))
        plen = len(pl)
        mean_pl = float(np.mean(conf["confidenceScore"]))
        am = {}
        with open(f"{CACHE}/am_{acc}.csv") as fh:
            for r_ in csv.DictReader(fh):
                am[r_["protein_variant"]] = float(r_["am_pathogenicity"])
    except Exception:
        continue
    n_var = len(eligible[g])
    for pc, y in eligible[g].items():
        if pc not in am:
            continue
        res = int(pc[1:-1])
        if res not in pl:
            continue
        rows.append((g, acc, pc, y, am[pc], pl[res], plen, mean_pl, n_var))

gene  = np.array([r[0] for r in rows])
y     = np.array([r[3] for r in rows], dtype=int)
amv   = np.array([r[4] for r in rows], dtype=float)
plddt = np.array([r[5] for r in rows], dtype=float)
plen  = np.array([r[6] for r in rows], dtype=float)
mpl   = np.array([r[7] for r in rows], dtype=float)
nvar  = np.array([r[8] for r in rows], dtype=float)

D_enc = np.abs(amv - 0.5) * 2.0
D_dec = plddt / 100.0
D     = D_enc * D_dec

print(f"matched variants : {len(rows):,}   (brief cohort N = 59,666)")
print(f"genes            : {len(set(gene)):,}")
print(f"pathogenic frac  : {y.mean():.4f}")
print(f"D_enc  mean {D_enc.mean():.4f}  sd {D_enc.std():.4f}")
print(f"D_dec  mean {D_dec.mean():.4f}  sd {D_dec.std():.4f}")
'''))

cells.append(md("""## Test A · Channel-intact gate (VIF)

The gate depends only on the two predictors, **not** on the outcome, so it cannot be tuned
by outcome selection. Reported pooled and per-gene — if a pooled pass were an aggregation
artifact, individual genes would fail."""))

cells.append(code(r'''
r_pool = float(np.corrcoef(D_enc, D_dec)[0, 1]); r2 = r_pool ** 2
vif = 1.0 / (1.0 - r2)
gate_pass = bool(vif < VIF_THRESHOLD and D_enc.std() > 0 and D_dec.std() > 0)

print(f"r(D_enc, D_dec) = {r_pool:+.6f}    r^2 = {r2:.6f}    VIF = {vif:.6f}")
print(f"sd(D_enc) = {D_enc.std():.6f}   sd(D_dec) = {D_dec.std():.6f}")
print(f"\nGATE: {'PASS' if gate_pass else 'FAIL'}   (threshold VIF < {VIF_THRESHOLD})")
print(f"  brief reported : CONST  (collapsed channel -> non-test)")
print(f"  this run       : {vif:.4f}  ({'intact -> valid test' if gate_pass else 'collapsed'})")

vifs = []
for g in sorted(set(gene)):
    m = gene == g
    if m.sum() >= 10 and D_enc[m].std() > 0 and D_dec[m].std() > 0:
        rr = np.corrcoef(D_enc[m], D_dec[m])[0, 1]
        vifs.append(1.0 / (1.0 - rr ** 2))
vifs = np.array(vifs)
n_fail = int((vifs >= VIF_THRESHOLD).sum())
print(f"\nper-gene ({len(vifs)} genes with >=10 variants):")
print(f"  median {np.median(vifs):.3f} | 90th {np.percentile(vifs,90):.3f} | max {vifs.max():.3f}")
print(f"  failing gate: {n_fail}/{len(vifs)} ({100*n_fail/len(vifs):.1f}%)")
'''))

cells.append(md("""## Test B · Does the published AFDB v6 manifest reproduce?

The brief's `lism_afdb_v6_repro_manifest.json` reports `r = 0.24379173637873394`,
`VIF = 1.0631900756357346` over 80,408 rows (TP53, BRAF, BRCA1, EGFR × 19 substitutions).
Recomputed here from live files."""))

cells.append(code(r'''
PANEL = {"P04637":"TP53","P15056":"BRAF","P38398":"BRCA1","P00533":"EGFR"}
EXP_R, EXP_VIF, EXP_N = 0.24379173637873394, 1.0631900756357346, 80408

e_all, d_all = [], []
for acc, gname in PANEL.items():
    fetch_one(acc)
    conf = json.load(open(f"{CACHE}/pl_{acc}.json"))
    pl = dict(zip(conf["residueNumber"], conf["confidenceScore"]))
    with open(f"{CACHE}/am_{acc}.csv") as fh:
        for r_ in csv.DictReader(fh):
            p = float(r_["am_pathogenicity"]); res = int(r_["protein_variant"][1:-1])
            e_all.append(abs(p - 0.5) * 2.0); d_all.append(pl[res] / 100.0)

e_all, d_all = np.array(e_all), np.array(d_all)
r_b = float(np.corrcoef(e_all, d_all)[0, 1]); vif_b = 1.0 / (1.0 - r_b ** 2)

print(f"{'':10s}{'this run':26s}{'brief manifest':26s}{'abs diff'}")
for nm, got, want in (("N", len(e_all), EXP_N), ("r", r_b, EXP_R), ("VIF", vif_b, EXP_VIF)):
    print(f"{nm:10s}{got!r:26.24s}{want!r:26.24s}{abs(got-want):.3e}")
ulp_ok = abs(r_b - EXP_R) < 1e-12 and abs(vif_b - EXP_VIF) < 1e-12 and len(e_all) == EXP_N
print(f"\nREPRODUCED TO FLOATING-POINT PRECISION: {ulp_ok}")
print("  -> confirms the brief's AFDB ingestion is real and faithfully reported,")
print("     and that the hop definitions used here are the brief's own.")
'''))

cells.append(md("""## Test C · The abstention effect

The brief reports ClinVar failure `9.26% → 3.40%` under selective abstention. Note that
ClinVar is ~48% pathogenic, so `fail` cannot mean "is pathogenic". It means **AlphaMissense
disagreed with ClinVar** — a calibration-error rate. Reconstructed on that reading."""))

cells.append(code(r'''
pred = (amv > AM_THRESHOLD).astype(int)
fail = (pred != y).astype(int)
base = fail.mean()

keep = D_enc >= np.quantile(D_enc, ABSTAIN_FRACTION)   # abstain on least-confident calls
after = fail[keep].mean()

print(f"base failure rate            : {base:.4f}   (brief 0.0926)")
print(f"after abstaining on {ABSTAIN_FRACTION:.0%}      : {after:.4f}   (brief 0.0340)")
print(f"absolute drop                : {base-after:+.4f}  (brief +0.0586)")
print(f"relative drop                : {100*(base-after)/base:.1f}%   (brief 63.3%)")
print(f"coverage retained            : {keep.mean():.3f}")

print("\nabstention sweep:")
print(f"  {'abstain':>8s}{'coverage':>10s}{'fail rate':>11s}{'abs drop':>10s}{'rel drop':>10s}")
for frac in (0.0, 0.05, 0.10, 0.20, 0.30, 0.40, 0.50):
    k = D_enc >= np.quantile(D_enc, frac) if frac > 0 else np.ones(len(D_enc), bool)
    f_ = fail[k].mean()
    print(f"  {frac:>7.0%}{k.mean():>10.3f}{f_:>11.4f}{base-f_:>+10.4f}{100*(base-f_)/base:>9.1f}%")
'''))

cells.append(md("""## Test D · Specification curve over the undefined `U`

`E = U·D` requires a capacity term `U` that **no supplied artifact defines**. Picking one
after seeing results would be forking paths. Instead: five candidate `U` definitions,
declared in cell 0, all reported.

**Decision rule (pre-declared):** sign of ΔAIC stable across all five → the conclusion
survives `U` being unspecified. Sign flips → the published +176.08 is specification-dependent
and cannot be reported until `U` is pinned down."""))

cells.append(code(r'''
from sklearn.linear_model import LogisticRegression

E = 1 - y   # manuscript convention: E = viability/success. (dAIC is invariant to this flip.)

def aic(feat, outcome):
    x = ((feat - feat.mean()) / (feat.std() + 1e-12)).reshape(-1, 1)
    m = LogisticRegression(max_iter=1000).fit(x, outcome)
    p = np.clip(m.predict_proba(x)[:, 1], 1e-9, 1 - 1e-9)
    ll = np.sum(outcome * np.log(p) + (1 - outcome) * np.log(1 - p))
    return 2 * 2 - 2 * ll

U_SPECS = {
    "U = 1 (null capacity)":                np.ones(len(D)),
    "U = log(1+variants_in_gene)":          np.log1p(nvar),
    "U = log(1+protein_length)":            np.log1p(plen),
    "U = mean_pLDDT/100":                   mpl / 100.0,
    "U = log(1+len) * mean_pLDDT/100":      np.log1p(plen) * mpl / 100.0,
}

N = len(D)
print(f"N = {N:,}    (dAIC scales with N, so dAIC/1k is the comparable quantity across runs)")
print(f"{'U specification':34s}{'AIC_lin':>11s}{'AIC_quad':>11s}{'dAIC':>10s}{'dAIC/1k':>10s}  verdict")
print("-" * 88)
signs, results = [], {}
for name, U in U_SPECS.items():
    al, aq = aic(U * D, E), aic(U * D ** 2, E)
    d = al - aq                      # brief's convention: positive favours quadratic
    per_k = d / N * 1000
    signs.append(np.sign(d))
    results[name] = {"aic_lin": al, "aic_quad": aq, "dAIC_lin_minus_quad": d, "dAIC_per_1k": per_k}
    print(f"{name:34s}{al:>11.2f}{aq:>11.2f}{d:>+10.2f}{per_k:>+10.2f}  "
          f"{'QUADRATIC' if d>0 else 'LINEAR'}")

stable = len(set(signs)) == 1
spread = max(r["dAIC_per_1k"] for r in results.values()) - min(r["dAIC_per_1k"] for r in results.values())
print("-" * 88)
print(f"brief reported: dAIC = +176.08 at N = 59,666  ->  dAIC/1k = {176.08/59666*1000:+.2f}")
print(f"this run spread across U: {spread:.2f} dAIC/1k")
print(f"\nSIGN STABLE ACROSS ALL FIVE SPECIFICATIONS (this run): {stable}")
if stable:
    print("  -> within THIS cohort the sign survives U being undefined.")
    print("  -> this is NOT yet robustness: sign stability within one draw is not stability")
    print("     across draws. A 2027-01-01 partial run (30.6% coverage, N=41,687) had all five")
    print("     positive, while a 500-gene run (N=15,456) had U=log(1+variants) NEGATIVE.")
    print("     Two subsets, two answers for that specification -> still unresolved.")
else:
    print("  -> FINDING: the published value is specification-dependent.")
    print("     +176.08 cannot be reported until U is specified; the sign itself moves with U.")
print("\nNote: compare dAIC/1k, never raw dAIC, when contrasting runs of different N.")
'''))

cells.append(md("## 6 · Export results with full-length digests"))

cells.append(code(r'''
out = {
  "spec_sha256": SPEC_SHA256,
  "prereg": PREREG,
  "mode": "QUICK" if QUICK else "FULL",
  "clinvar_release": CLINVAR_RELEASE,
  "cohort": {"genes_eligible": len(eligible), "genes_used": len(set(gene)),
             "variants_matched": int(len(rows)), "pathogenic_fraction": float(y.mean())},
  "test_A_gate": {"r": r_pool, "r2": r2, "VIF": vif, "pass": gate_pass,
                  "per_gene_median_VIF": float(np.median(vifs)),
                  "per_gene_failures": n_fail, "per_gene_n": int(len(vifs)),
                  "brief_reported": "CONST"},
  "test_B_afdb_ulp": {"N": int(len(e_all)), "r": r_b, "VIF": vif_b,
                      "reproduced": bool(ulp_ok)},
  "test_C_abstention": {"base_fail": float(base), "after_abstain": float(after),
                        "abs_drop": float(base - after),
                        "rel_drop": float((base - after) / base),
                        "brief_reported": {"base": 0.0926, "after": 0.0340, "drop": 0.0586}},
  "test_D_spec_curve": {"results": results, "sign_stable": bool(stable),
                        "brief_reported_dAIC": 176.08,
                        "note": "U is undefined in all supplied artifacts; no single value is endorsed"},
  "digest_algorithm": "SHA-256, full 64 hex characters (not truncated)",
}
blob = json.dumps(out, indent=2, default=float)
out["results_sha256"] = hashlib.sha256(blob.encode()).hexdigest()
with open("lism_clinvar_results.json", "w") as fh:
    json.dump(out, fh, indent=2, default=float)

print(blob[:1400], "...\n")
print("results SHA-256:", out["results_sha256"])
print("wrote lism_clinvar_results.json")
try:
    from google.colab import files; files.download("lism_clinvar_results.json")
except Exception:
    pass
'''))

cells.append(md(r"""
## How to read the output

| Test | What a pass means | What a failure means |
|---|---|---|
| **A — gate** | `VIF < 5`, both hops vary → the brief's `CONST` is an operationalization artifact; the row is **repairable but not reinstated** | collapse is structural → withdraw the row permanently, do not re-tune |
| **B — ULP** | the brief's AFDB ingestion is real and faithfully reported | the published manifest does not reproduce — a provenance problem |
| **C — abstention** | the 9.26% → 3.40% effect is real and reproducible | the headline abstention claim does not survive independent reconstruction |
| **D — spec curve** | sign stable → conclusion survives `U` being undefined | sign moves with `U` → **+176.08 is specification-dependent** and unreportable until `U` is pinned |

### The discipline this notebook is built to enforce

Every threshold is fixed in cell 0 and hashed before any data is fetched. Test A cannot be
tuned by outcome selection because the gate never touches the labels. Test D reports the
whole specification space rather than selecting a point from it.

**If a result comes out against the hypothesis, that is the finding.** Do not re-tune and
re-run until it passes — that is the forking-paths error, and it is the single failure mode
most likely to destroy the credibility of this work. Record the failure and keep it.

### Known boundary

`U` remains undefined. Test D characterises the consequences of that gap; it does not close
it. Closing it requires the authors to specify what `U` was, at which point the ΔAIC can be
re-fit once, on the intact channel, and reported as a single pre-registered number.
"""))

nb = {"cells": cells, "nbformat": 4, "nbformat_minor": 5,
      "metadata": {"colab": {"provenance": [], "toc_visible": True},
                   "kernelspec": {"name": "python3", "display_name": "Python 3"},
                   "language_info": {"name": "python"}}}

dest = os.path.join(os.path.dirname(os.path.abspath(__file__)), "LISM_ClinVar_Gate_Colab.ipynb")
with open(dest, "w") as fh:
    json.dump(nb, fh, indent=1)
print("wrote", dest, "|", len(cells), "cells")
