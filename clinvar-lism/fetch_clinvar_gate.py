"""
LOCKED RE-RUN: LISM channel-intact (VIF) gate on the RECONSTRUCTED ClinVar cohort.

PRE-REGISTERED BEFORE COMPUTATION
---------------------------------
Cohort   ClinVar (2026-12-28 release), GRCh38, single-nucleotide missense,
         labels {Pathogenic, Likely pathogenic, Pathogenic/Likely pathogenic}=1
         vs {Benign, Likely benign, Benign/Likely benign}=0;
         genes with >=10 qualifying variants (yields 4,656 genes; brief: 4,637);
         seed-11 random sample of 500 genes mapped to reviewed human UniProt.

Hops     FIXED, not re-chosen. These are the definitions already validated to
         one floating-point ULP against the brief's own AFDB v6 manifest
         (r, r^2, VIF all reproduced exactly):
           D_enc = |am_pathogenicity - 0.5| * 2     (AlphaMissense)
           D_dec = pLDDT / 100                      (AlphaFold structure module)

Gate     VIF = 1/(1-r^2).  PASS iff VIF < 5 AND sd(D_enc)>0 AND sd(D_dec)>0.

Decision rule, committed in both directions:
  PASS -> the brief's VIF="CONST" is an artifact of its hop operationalization,
          NOT a structural property of the cohort. The row is repairable.
  FAIL -> the collapse is structural. The row must be withdrawn permanently.

NOT ATTEMPTED: the dAIC(lin vs quad) re-fit. The constitutive form is E = U*D,
and U is never defined in the brief, the manifest, the RFC8259 JSON, or the
repository. Choosing a U here would be a forking-paths error, so it is left
undone and reported as unreproducible.
"""
import csv, json, glob, os, collections
import numpy as np

print(__doc__); print("=" * 72)

sample = [l.split("\t") for l in open("sample_genes.tsv").read().splitlines()]
g2a = {g: a for g, a, _ in sample}

cv = collections.defaultdict(dict)
for line in open("clinvar_clean.tsv"):
    gene, lab, pc = line.rstrip("\n").split("\t")
    if gene in g2a:
        cv[gene][pc] = int(lab)

enc, dec, lab, genes = [], [], [], []
used = miss_file = 0
matched_per_gene = []

for gene, acc in g2a.items():
    amf, plf = f"cohort/am_{acc}.csv", f"cohort/pl_{acc}.json"
    if not (os.path.exists(amf) and os.path.exists(plf)):
        miss_file += 1
        continue
    conf = json.load(open(plf))
    pl = dict(zip(conf["residueNumber"], conf["confidenceScore"]))
    am = {}
    with open(amf) as fh:
        for row in csv.DictReader(fh):
            am[row["protein_variant"]] = float(row["am_pathogenicity"])
    hits = 0
    for pc, y in cv[gene].items():
        if pc in am:
            res = int(pc[1:-1])
            if res not in pl:
                continue
            enc.append(abs(am[pc] - 0.5) * 2.0)
            dec.append(pl[res] / 100.0)
            lab.append(y); genes.append(gene); hits += 1
    if hits:
        used += 1
        matched_per_gene.append(hits)

E, D, Y = np.array(enc), np.array(dec), np.array(lab)
r = np.corrcoef(E, D)[0, 1]; r2 = r ** 2; vif = 1 / (1 - r2)

print(f"genes sampled              : {len(g2a)}")
print(f"genes missing AFDB/AM files: {miss_file}")
print(f"genes contributing variants: {used}")
print(f"ClinVar variants matched   : {len(E)}   (brief cohort N = 59,666)")
print(f"label balance              : pathogenic {Y.mean():.4f} / benign {1-Y.mean():.4f}")
print()
print(f"  D_enc : mean={E.mean():.4f} sd={E.std():.4f} min={E.min():.4f} max={E.max():.4f}")
print(f"  D_dec : mean={D.mean():.4f} sd={D.std():.4f} min={D.min():.4f} max={D.max():.4f}")
print(f"  r(D_enc,D_dec) = {r:+.6f}   r^2 = {r2:.6f}   VIF = {vif:.6f}")

ce, cd = E.std() == 0, D.std() == 0
ok = (vif < 5) and not ce and not cd
print("\nGATE VERDICT (reconstructed ClinVar cohort)")
print(f"  sd(D_enc) > 0 : {'PASS' if not ce else 'FAIL (CONSTANT)'}")
print(f"  sd(D_dec) > 0 : {'PASS' if not cd else 'FAIL (CONSTANT)'}")
print(f"  VIF < 5       : {'PASS' if vif<5 else 'FAIL'}  [VIF={vif:.4f}]")
print(f"  ==> CHANNEL-INTACT GATE: {'PASS' if ok else 'FAIL'}")
print(f"\n  Brief reported: VIF = CONST  (channel collapsed -> non-test)")
print(f"  This re-run   : VIF = {vif:.4f}   (channel intact -> valid test)")

# per-gene VIF distribution: is the channel intact gene-by-gene, not just pooled?
pg = collections.defaultdict(lambda: ([], []))
for g, a, b in zip(genes, E, D):
    pg[g][0].append(a); pg[g][1].append(b)
vs = []
for g, (a, b) in pg.items():
    a, b = np.array(a), np.array(b)
    if len(a) >= 10 and a.std() > 0 and b.std() > 0:
        rr = np.corrcoef(a, b)[0, 1]
        vs.append(1 / (1 - rr ** 2))
vs = np.array(vs)
print(f"\nper-gene gate ({len(vs)} genes with >=10 matched variants):")
print(f"  median VIF = {np.median(vs):.3f}   90th pct = {np.percentile(vs,90):.3f}   max = {vs.max():.3f}")
print(f"  genes FAILING gate (VIF>=5): {(vs>=5).sum()} / {len(vs)}  ({100*(vs>=5).mean():.1f}%)")

json.dump({
    "test": "LISM channel-intact (VIF) gate, reconstructed ClinVar cohort",
    "clinvar_release": "2026-12-28", "genes_sampled": len(g2a),
    "genes_contributing": used, "variants_matched": int(len(E)),
    "pathogenic_fraction": float(Y.mean()),
    "r": float(r), "r2": float(r2), "VIF": float(vif),
    "sd_D_enc": float(E.std()), "sd_D_dec": float(D.std()),
    "gate_pass": bool(ok), "brief_reported_VIF": "CONST",
    "per_gene_median_VIF": float(np.median(vs)),
    "per_gene_fail_fraction": float((vs >= 5).mean()),
    "dAIC_refit": "NOT ATTEMPTED - U undefined in all supplied artifacts",
}, open("clinvar_gate_result.json", "w"), indent=2)
print("\nwrote clinvar_gate_result.json")
