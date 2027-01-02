"""
RE-RUN OF THE LISM CHANNEL-INTACT (VIF) GATE ON LIVE AlphaFold DB v6 DATA.

PRE-REGISTERED BEFORE COMPUTATION
---------------------------------
Question: can a LIVE, non-constant decoding hop be constructed for the
AlphaMissense cohort, so that the channel-intact gate (manuscript 2.2) is
satisfied -- or is the reported VIF="CONST" a structural property that
permanently disqualifies the row?

Hop definitions (fixed before seeing any result):
  D_enc  encoding hop, AlphaMissense classifier:
         |am_pathogenicity - 0.5| * 2   in [0,1]
         = confidence of the variant-effect call. Ambiguous (0.5) -> 0 fidelity.
  D_dec  decoding hop, AlphaFold structure module:
         pLDDT(residue) / 100           in [0,1]
         Independent SOURCE: structure predictor, not the missense classifier.

Gate (manuscript 2.2):  VIF = 1/(1 - r^2)
  PASS  if VIF < 5  AND  sigma(D_enc) > 0  AND  sigma(D_dec) > 0
  FAIL  otherwise (channel collapsed -> row is a non-test)

Decision rule, committed in both directions:
  PASS -> a live decoding hop EXISTS; the ClinVar row can be legitimately
          re-fit once ClinVar outcome labels are attached.
  FAIL -> the collapse is structural; the row must be withdrawn permanently,
          not re-tuned.

This script tests the GATE ONLY. The gate is a property of the two predictors
and does NOT involve the outcome, so it is computable without ClinVar labels.
The dAIC(lin vs quad) re-fit is a SEPARATE question requiring ClinVar and is
deliberately NOT attempted here.
"""
import json, csv, numpy as np

ACC = {"P04637": "TP53", "P15056": "BRAF", "P38398": "BRCA1", "P00533": "EGFR"}
RAW = "afdb_raw"

print(__doc__)
print("=" * 72)

all_enc, all_dec, all_path, all_plddt, all_grp = [], [], [], [], []

for acc, gene in ACC.items():
    conf = json.load(open(f"{RAW}/plddt_{acc}.json"))
    plddt_by_res = dict(zip(conf["residueNumber"], conf["confidenceScore"]))

    enc, dec, path, pl = [], [], [], []
    with open(f"{RAW}/am_{acc}.csv") as fh:
        for row in csv.DictReader(fh):
            v = row["protein_variant"]                 # e.g. M1A
            res = int(v[1:-1])
            p = float(row["am_pathogenicity"])
            q = plddt_by_res[res]
            enc.append(abs(p - 0.5) * 2.0)
            dec.append(q / 100.0)
            path.append(p)
            pl.append(q)

    enc, dec = np.array(enc), np.array(dec)
    r = np.corrcoef(enc, dec)[0, 1]
    vif = 1.0 / (1.0 - r**2)
    print(f"{gene:6s} ({acc})  n={len(enc):6d}  "
          f"sd(D_enc)={enc.std():.4f}  sd(D_dec)={dec.std():.4f}  "
          f"r={r:+.4f}  VIF={vif:.4f}")

    all_enc += list(enc); all_dec += list(dec)
    all_path += path; all_plddt += pl
    all_grp += [gene] * len(enc)

E = np.array(all_enc); D = np.array(all_dec)
P = np.array(all_path); L = np.array(all_plddt)
r = np.corrcoef(E, D)[0, 1]
r2 = r**2
vif = 1.0 / (1.0 - r2)

print("-" * 72)
print(f"POOLED  N = {len(E)}   groups = {len(ACC)}")
print(f"  D_enc : mean={E.mean():.4f}  sd={E.std():.4f}  min={E.min():.4f}  max={E.max():.4f}")
print(f"  D_dec : mean={D.mean():.4f}  sd={D.std():.4f}  min={D.min():.4f}  max={D.max():.4f}")
print(f"  r(D_enc,D_dec) = {r:+.6f}    r^2 = {r2:.6f}    VIF = {vif:.6f}")
print(f"  [secondary, untransformed] r(am_pathogenicity, pLDDT) = "
      f"{np.corrcoef(P, L)[0,1]:+.6f}")

const_enc = E.std() == 0
const_dec = D.std() == 0
passed = (vif < 5) and not const_enc and not const_dec

print("\nGATE VERDICT")
print(f"  sigma(D_enc) > 0 : {'PASS' if not const_enc else 'FAIL (CONSTANT)'}")
print(f"  sigma(D_dec) > 0 : {'PASS' if not const_dec else 'FAIL (CONSTANT)'}")
print(f"  VIF < 5          : {'PASS' if vif < 5 else 'FAIL'}   [VIF={vif:.4f}]")
print(f"  ==> CHANNEL-INTACT GATE: {'PASS' if passed else 'FAIL'}")
print("\n  Brief reported VIF = 'CONST' (collapsed channel) for this cohort.")
print(f"  Live reconstruction gives VIF = {vif:.4f} with both hops varying.")

json.dump({
    "test": "LISM channel-intact (VIF) gate, live AFDB v6 reconstruction",
    "N": int(len(E)), "groups": sorted(set(all_grp)),
    "D_enc": "abs(am_pathogenicity-0.5)*2 (AlphaMissense)",
    "D_dec": "pLDDT/100 (AlphaFold structure module)",
    "r": float(r), "r2": float(r2), "VIF": float(vif),
    "sd_D_enc": float(E.std()), "sd_D_dec": float(D.std()),
    "gate_pass": bool(passed),
    "brief_reported_VIF": "CONST",
}, open("gate_rerun_result.json", "w"), indent=2)
print("\nwrote gate_rerun_result.json")
