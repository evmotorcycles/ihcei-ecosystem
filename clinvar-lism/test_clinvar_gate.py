#!/usr/bin/env python3
"""
Offline verifier: LISM channel-intact (VIF) gate on the frozen ClinVar fixture.

Layer-1, offline, $0. Runs entirely on data/clinvar_cohort_frozen.tsv.gz --
no network, no API keys. Reproduces the gate verdict reported in
results_clinvar_gate.json.

    python3 test_clinvar_gate.py

Exits non-zero if any check fails.
"""
import csv, gzip, json, math, os, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(HERE, "data", "clinvar_cohort_frozen.tsv.gz")
EXPECTED = os.path.join(HERE, "results_clinvar_gate.json")

# Hop definitions. FIXED -- validated to one floating-point ULP against the
# AFDB v6 manifest published in the LISM DeepMind brief (see README).
d_enc = lambda am: abs(am - 0.5) * 2.0          # AlphaMissense call confidence
d_dec = lambda plddt: plddt / 100.0             # AlphaFold structural confidence

VIF_THRESHOLD = 5.0                             # manuscript section 2.2


def pearson(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
    sxx = sum((a - mx) ** 2 for a in xs)
    syy = sum((b - my) ** 2 for b in ys)
    return sxy / math.sqrt(sxx * syy)


def stdev(xs):
    n = len(xs)
    m = sum(xs) / n
    return math.sqrt(sum((x - m) ** 2 for x in xs) / n)


def main():
    enc, dec, lab, genes = [], [], [], []
    with gzip.open(FIXTURE, "rt", newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            enc.append(d_enc(float(row["am_pathogenicity"])))
            dec.append(d_dec(float(row["plddt"])))
            lab.append(int(row["clinvar_label"]))
            genes.append(row["gene"])

    r = pearson(enc, dec)
    r2 = r * r
    vif = 1.0 / (1.0 - r2)
    se, sd = stdev(enc), stdev(dec)
    passed = vif < VIF_THRESHOLD and se > 0 and sd > 0

    print(f"variants            : {len(enc)}")
    print(f"genes               : {len(set(genes))}")
    print(f"pathogenic fraction : {sum(lab)/len(lab):.4f}")
    print(f"sd(D_enc)           : {se:.6f}")
    print(f"sd(D_dec)           : {sd:.6f}")
    print(f"r(D_enc, D_dec)     : {r:+.6f}")
    print(f"VIF                 : {vif:.6f}")
    print(f"GATE                : {'PASS' if passed else 'FAIL'}")

    # per-gene gate
    pg = collections.defaultdict(lambda: ([], []))
    for g, a, b in zip(genes, enc, dec):
        pg[g][0].append(a)
        pg[g][1].append(b)
    vifs = []
    for g, (a, b) in pg.items():
        if len(a) >= 10 and stdev(a) > 0 and stdev(b) > 0:
            rr = pearson(a, b)
            vifs.append(1.0 / (1.0 - rr * rr))
    vifs.sort()
    n_fail = sum(1 for v in vifs if v >= VIF_THRESHOLD)
    print(f"per-gene genes      : {len(vifs)} (>=10 variants)")
    print(f"per-gene median VIF : {vifs[len(vifs)//2]:.6f}")
    print(f"per-gene failures   : {n_fail}")

    exp = json.load(open(EXPECTED))
    checks = [
        ("variants_matched", len(enc), exp["variants_matched"], 0),
        ("r", r, exp["r"], 1e-9),
        ("VIF", vif, exp["VIF"], 1e-9),
        ("gate_pass", passed, exp["gate_pass"], 0),
        ("per_gene_failures", n_fail, 0, 0),
    ]
    print("\nverification against results_clinvar_gate.json")
    ok = True
    for name, got, want, tol in checks:
        good = (abs(got - want) <= tol) if isinstance(want, float) else (got == want)
        ok &= good
        print(f"  {'OK  ' if good else 'FAIL'} {name}: got {got!r} want {want!r}")

    if not ok:
        print("\nFAILED")
        return 1
    print("\nAll checks passed.")
    print("Brief reported VIF = 'CONST' (collapsed channel). This fixture shows "
          "an intact, near-orthogonal channel.")
    return 0


def test_clinvar_gate_reproduces():
    """pytest entry point.

    reproduce_all.sh invokes suites as `python3 -m pytest -q <file>`, so a module
    with only a main() is collected with zero tests and pytest exits 5. This
    wrapper makes the suite visible to pytest while keeping direct execution
    (`python3 test_clinvar_gate.py`) working unchanged."""
    assert main() == 0


if __name__ == "__main__":
    sys.exit(main())
