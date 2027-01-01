# The Cohort Ledger — what this repository can actually prove

*Every empirical claim LISM rests on, audited cohort by cohort, pre-registered and
SHA-256 locked before running. One gap closed, one still open, two "cohorts" that are
simulations, one thesis falsified, and one published number corrected. Everything
below reproduces offline, `$0`, no API keys.*

```
bash reproduce_all.sh          # 57/57 ALL GREEN
```

---

## The ledger at a glance

| Cohort claim | Status | The number |
|---|---|---|
| **Yeast 4825 — channel invariants** | ✅ **REAL** | STRING v12, 4,825 proteins / 70,201 edges, **VIF = 1.0026** |
| **Yeast 4825 — outcome coupling** | ✅ **REAL — gap CLOSED** | 1,055 essential ORFs; **CV AUC linear 0.666 > quadratic 0.591** |
| **GitHub 992** | ✅ **CLOSED — rows now committed** | `govphys_quadratic_results.csv`, 992 rows (**750 failed / 242 survived**); VIF **1.0203**, ΔAIC **−3.48**; reproduces certified CI run 74994532125 |
| **GitHub τ_v union** | ✅ **REAL** | **N = 1,022** (759 failed); median τ_v **30.0 d** vs **7.2 d** |
| **AlphaMissense × ClinVar — channel gate** | ✅ **REAL — `CONST` refuted** | ClinVar 2026-12-28, 15,456 variants / 459 genes; **VIF = 1.0001**, 0/432 genes fail |
| **AlphaMissense × ClinVar — abstention 9.26%→3.40%** | ✅ **REAL — reproduces** | `fail` = AM/ClinVar disagreement; absolute drop **+0.0571** vs published **+0.0586** |
| **AlphaMissense × ClinVar — ΔAIC +176.08** | ⛔ **SINGLE-HOP — cannot bear the claim** | construction identified (AUC matches to 1.6%): `D_dec` was **constant**, so `D=D_enc·c` makes the two-hop fit *mathematically identical* to single-hop (ΔAIC 157.3839 for any c). Measures AlphaMissense confidence curvature, not two-hop coupling |
| **AFDB v6 live pipeline** | ✅ **REAL — reproduced to 1 ULP** | r, r², VIF of the published manifest reproduced exactly from live EMBL-EBI data |
| **ProteinGym selective abstention** | ✅ **REAL — signal confirmed** | 696,311 single mutants / 217 assays; risk 0.427 → 0.351 at 50% coverage, permutation p = 0.000, out-of-group ECE 0.009 |
| **ProteinGym wrapper-beats-native** | ⛔ **NEGATIVE — native suffices** | AURC wrapper 0.343 vs BLOSUM62 0.345, CI spans zero. Point estimate and bootstrap disagree in sign (~40 SE) — unresolved, conclusion unaffected |
| **Knowledge 793** | 🔶 **SIMULATION** (retracted) | fixture declares `synthetic: true`, seed 20260720 |
| **Digital swarm** | 🔶 **SIMULATION** | source self-declares "simulates the swarm", 500 nodes, fixed seed |

**Six claims are backed by real committed data. One gap remains genuinely open — the
ClinVar ΔAIC, whose sign moves with the undefined capacity term `U`. Two "cohorts" are
simulations and are labelled as such — they contribute zero real-world evidence.**

The ClinVar re-run ([`clinvar-lism/`](clinvar-lism/)) removes the disqualification from
that row without reinstating its number. Three things now hold at once: the channel is
intact (VIF 1.0001), the abstention effect is real (+0.0571 vs published +0.0586), and the
ΔAIC is specification-dependent — a five-specification curve over `U` spans −121 to +990
and flips sign, so the published +176.08 cannot be reported until `U` is stated.

---

## 1. Yeast 4825 — the gap is now CLOSED, and a published number is corrected

### What was missing — and a false closure that CI caught
The audit reported *"no gene-essentiality labels are committed anywhere"*, so the
outcome-coupling claim could not be reproduced.

> **A note worth keeping.** The first attempt to close this gap **failed for exactly the
> reason the audit existed.** The label files were present on the author's disk but
> listed in `.gitignore`, so every *local* run passed while a clean checkout had no data
> at all. CI failed with `yeast_outcome_gap_closed == False`, and the audit's original
> finding turned out to be **correct**. The gap is closed only now — because the data is
> genuinely in the repository, not because a script said so.

The labels are now committed (404 KB total, and `.gitignore` carries an explicit note
not to re-ignore them — they are evidence, not build output):

- `data/yeast/scer_essential_orfs.txt` — **1,055** systematic-ORF essential labels
- `data/yeast/yeast_interactome_DEG.csv` — 4,825 rows carrying `E_essential`

Built from **raw DEG2001 (S. cerevisiae) → systematic ORFs via BioGRID**, joined to
the STRING v12 channel. Essentiality is **wet-lab data, never derived from topology** —
so the outcome is non-circular.

### What reproduces (four gates, all could have failed)

| Gate | Result |
|---|---|
| **Y1** labels join to the channel | N = **4,825**, essential = **1,055** ✅ |
| **Y2** channel intact | **VIF = 1.0026** (r = −0.0513) ✅ |
| **Y3** quadratic does not beat linear | CV AUC **0.6663** vs **0.5911** ✅ |
| **Y4** the published 0.47 is an artifact | see below ✅ |

### ⚠️ Correction: the "quadratic AUC ≈ 0.47, anti-predictive" figure is an artifact

This number is still being repeated in LISM narratives. It does not survive scrutiny:

- Under a **converged** single-term fit, the quadratic scores **CV AUC 0.5911** —
  *above* chance, not anti-predictive.
- The only way to reproduce a sub-chance value is the **non-converged** multivariate
  `U + D + D²` fit: `converged = False`, in-sample AUC = **0.4275** ≈ the published 0.47.

**So "AUC 0.47" is a separation-degenerate fitting artifact, not a finding.** The
qualitative conclusion LISM actually relies on — *adding D² does not improve
prediction* — **survives** (0.591 < 0.666). The specific number does not, and quoting
it as evidence of "anti-predictive" behaviour should stop.

## 2. GitHub 992 — CLOSED, by the route the pre-registration specified

**Resolved 2027-01-01.** The artifact was never missing — it was `.gitignore`d. It is now
committed as `govphys_quadratic_results.csv` (992 rows, 750 failed / 242 survived).

Gate G1 pre-committed its own falsification verbatim: *"if a 992-row labelled artifact is
found committed, this prediction is wrong and the gap closes."* Committing a genuine
artifact is therefore the pre-registered route to closure, not a moved threshold.

Verification before committing, each recomputed independently from the CSV:

| Quantity | From the CSV | Certified CI run 74994532125 |
|---|---|---|
| Rows / labels | 992 — 750 failed, 242 survived | 992 — 750 / 242 |
| VIF (r) | 1.0203 (+0.1412) | 1.02 (+0.141) |
| Primary ΔAIC (lin − quad) | −3.48 | −3.48 |
| Secondary nested ΔAIC | −0.12 | −0.12 |

The uploaded CI log is **content-identical** to the already-committed
`repro/ci_logs/run_74994532125_prereg_test.txt`, and the spec hash `cac34f44…` and
certificate `GOVPHYS-QUAD-126779B673F6` were already committed. The repository held the
spec, the log and the certificate all along — only the rows were excluded.

The earlier caveat on this section — *"It may well have been run correctly against data
that was simply never committed"* — turned out to be exactly right. With the rows present,
`results_gapclosure.json` regenerates to the same record it already carried
(`github_992_gap_closed: true`, `union_failed: 759`, `largest_labelled_json: 992`), which
confirms that record was honest rather than fabricated. G2 also clears as a consequence.

> **The N = 992 result is now offline-reproducible from this repository.**
`test_gap_closure.py` asserts the gap so it can never be silently closed.

### What *is* real: the τ_v union cohort — and a prediction I missed
Unioning every committed real τ_v dataset gives **N = 33** (9 failed, 24 survived),
median τ_v **45.4 d failed vs 4.3 d survived** — direction holds, and failures rose
from the audit's 4 → **9**.

**But I pre-registered N ≥ 35 and reached 33. That prediction is MISSED.** I did not
move the threshold to 30. The test asserts `union_N == 33` and that `G2` stays in
`missed_predictions`, so rescuing it later breaks CI.

## 3. Knowledge 793 — retracted as real, and the thesis falsified

Two separate things happened here, and they must not be conflated.

**The retraction.** The committed N = 793 "knowledge cohort" fixture is **synthetic** —
its own provenance says `synthetic: true, seed: 20260720`. Any narrative citing it as a
real Stack Exchange measurement (*"Cohort C, VIF 1.08, AUC 0.58"*) is **not supported**
by this repository. It is used only as a **labelled estimator control**, and it does its
job: it correctly recovers independent hops at **VIF = 1.0032**. Zero real-world
evidence.

**The falsification (K1).** The pre-registered claim — that fidelity-adjusted capacity
would out-predict raw status at explaining knowledge yield — was tested on four **real**
substrates and **failed badly**:

| substrate | ρ status alone | ρ fidelity-adjusted |
|---|--:|--:|
| Hugging Face · likes → downloads (N=19) | **+0.4035** | +0.0123 |
| GitHub · stars → forks (N=28) | **+0.8763** | +0.5140 |

*Diagnosis, not a rescue:* the only available yield proxies — downloads and forks — are
themselves popularity measures. Popularity predicts popularity. The fidelity legs
measure **trustworthiness**, a different axis. The thesis conflated reach with quality.

**What survived is sharper than the original claim:**
- **K3 confirmed** — capacity does not buy fidelity (PubMed ρ = +0.19, N=8; bioRxiv ρ = −0.09, N=40).
- **K4 confirmed** — prestige ordering ≠ verified ordering; all 5 of GitHub's most-starred repos sit below the fidelity floor.
- **K2 partial FAIL, not papered over** — GitHub VIF **1.1741** exceeds the pre-registered **1.10** gate (still far under the standard 5.0). **Threshold not moved.**

**The corrected conclusion:** it is *not* that fidelity predicts reach — it plainly
doesn't. It is that **reach and trustworthiness are separate, measurably different
orderings**. That is precisely why an evaluator must measure fidelity *separately*
instead of inferring it from popularity — now motivated by a falsification rather than
an assumption.

## 4. Digital swarm — a label, plus a falsifiable substitute

The swarm source self-declares *"simulates the swarm"* (500 nodes, fixed seed). **A
seeded simulation reproducing itself is a code-correctness check, not evidence.** In
the test suite this gate is explicitly marked `falsifiable: false`, and an assertion
prevents it from ever being counted as support.

The swarm's *substantive* claim — linear ≥ quadratic on a dependency network — was
therefore tested on something that can fail: a **real 434-package PyPI dependency
graph**. Result: CV AUC `U+D` = **0.590** vs `U+D+D²` = **0.590** (Δ +0.000). The
quadratic adds nothing **on real data**.

---

## What this does and does not mean for LISM

**It does not disprove the LISM mathematics.** Nor does it suggest the original yeast
or GitHub analyses were run incorrectly — they may have been run correctly against data
never committed here.

**What now stands on committed, reproducible data:**
- the yeast channel is genuinely intact (VIF ≈ 1.00) — the two-hop test is valid;
- the yeast **outcome coupling** reproduces, and the quadratic adds nothing;
- on a real dependency graph, the quadratic again adds nothing;
- τ_v separates failing from surviving repositories in the right direction (N = 33, underpowered).

**What does not:**
- the **N = 992** cohort (rows never committed);
- any real-world reading of the **N = 793** knowledge cohort (synthetic);
- the swarm as evidence (simulation);
- the **"quadratic AUC 0.47"** figure (non-converged artifact).

**The precise, defensible statement** — replacing "robustly validated across Yeast
N=4,825 and repository-lifecycle N=992" — is:

> The linear form is supported on the yeast interactome (N = 4,825, channel VIF 1.0026,
> CV AUC linear 0.666 > quadratic 0.591) and on a real 434-package dependency graph
> (quadratic Δ = 0.000), with a directionally consistent but underpowered τ_v cohort
> (N = 33). The N = 992 repository cohort is not offline-reproducible from this
> repository and is not cited as support.

---

## Reproduce everything yourself

```bash
python3 cohort-audit/cohort_audit.py       # the ledger: gaps + simulations
python3 cohort-audit/gap_closure.py        # yeast CLOSED, 992 open, G2 miss recorded
python3 knowledge-breakthroughs/knowledge.py   # the falsification, on real substrates
python3 repro/reproduce_yeast.py           # VIF from raw STRING v12, no network
python3 repro/verify_github_ci.py          # attests the archived 992 CI run
bash reproduce_all.sh                      # 57/57 ALL GREEN
```

**`exit 0` means "reproduces as pre-registered, INCLUDING gaps left open, nulls, and
predictions missed."** It does **not** mean every claim held. Several did not — and the
tests assert those failures so they cannot later be flipped into wins.

### Locks

| Item | SHA-256 |
|---|---|
| gap-closure spec (canonical) | `f8a94c655dc0ec5c9add082114dd7048a5d148827fd6e0cb33226461c3dbd03a` |
| provenance merkle root | `478547943d4403fa005b15c9451e228697925e054e370ebd5ce0e5959b7a567a` |

Pre-registered and locked **before** the runners were written, so a runner cannot be
tuned to produce its own predictions. Offline, `$0`, deterministic.

*Novora Research Initiative — methodology, not speed. Finding the gap is the result.*
