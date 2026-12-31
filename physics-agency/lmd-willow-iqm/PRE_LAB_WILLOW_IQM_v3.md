# PRE-LAB — LMD Willow-IQM hardware test, v3

**Status: FROZEN on commit. No gate, threshold or parameter in this document may be
edited after the first circuit of a v3 run is submitted.**

**v3 differs from v2 in exactly one parameter: `K_MAX = 12 → 16`.** Everything
else — Hamiltonian, Trotter scheme, θ grid, threshold, shots, chain length, legs,
arms, gates G0–G6, verdict table — is carried over unchanged.

---

## 0. Lineage. No document is edited, ever.

| version | SHA-256 | status |
|---|---|---|
| v1 | `295eb8c36e3883dda348fafb4f3442a7f8682a0359e2adbbca769a11e7c21095` | text **lost**; citation for run #1 only; not runnable |
| v2 | `b29799f42ac868e4a5536805fd5b4ffea5653cfe15d92de75f35f2d3302a8498` | frozen, **still runnable** via `--prereg v2` |
| v3 | this document | frozen; the active protocol |

v3 **does not supersede v2's data.** Any run executed under v2 is cited under
v2's hash and is reproduced exactly by `set_protocol("v2")`, which restores
K_MAX=12 and the 185-circuit manifest. A later protocol never rewrites an earlier
run's provenance.

v2 §0 records why v1's text is unrecoverable and what in the engine is
reconstruction rather than recovery. That record is inherited here in full and is
not restated.

## 1. The hypothesis

    d(i,j)² = κ · τ_rt(i,j)

Two probe sites are pinned so they cannot move; only the information coupling J is
swept. The null is symmetric and pre-committed:

- **slope ≈ −0.5** → distance contracts with coupling → emergent (LMD)
- **slope ≈ 0** → distance invariant to coupling → fixed container

On a *simulated* discrete graph the −1/2 exponent is an algebraic identity and
settles nothing (`../lmd/RED_TEAM.md`, Objection 1). Hardware is the referee. This
document governs the hardware run only.

## 2. Frozen physics

```
H      = J · Σ_bonds (XX + YY)/2          excitation-conserving XY, NOT pure XX
θ      = 2·J·Δt,   Δt = 0.5   ⇒   J = θ
bond   = exp(−i·φ·(XX+YY)/2),  φ = θ/4
step   = ascending half sweep, then descending half sweep (symmetric Strang)
         ⇒ each bond accumulates θ/2 per step
```

```
THETAS  = geomspace(0.22, 0.55, 5) = [0.2200, 0.2766, 0.3479, 0.4374, 0.5500]
K_MAX   = 16          K_VALUES = 1..16          <-- the only change from v2
P_TH    = 0.30        postselected weight-1 occupancy
SHOTS   = 1000        N_CHAIN = 5
LEGS    = primary (0,2), L1 (0,4)
ARMS    = signal, vacuum floor, single-bond calibration, zero-depth SPAM
TOTAL   = 245 circuits  (49 per θ: 16 + 16 + 16 + 1), submitted as 100+100+45
```

## 3. Why K_MAX = 16 — the justification, recorded before the run

v2 §5 pre-registered a power analysis showing that **θ = 0.22 could not yield a
reliable arrival under K_MAX = 12, even on flawless hardware**: its ideal peak
was P₂ = 0.3038 against a 0.30 threshold, a margin of +0.0038 ≈ **+0.3σ** at 1000
shots, and it was censored in the noiseless dress rehearsal. The cause was never
decoherence — K_MAX = 12 simply stopped short of that θ's arrival peak.

Extending the window to k = 16 resolves it. Verified noiselessly, this run:

| quantity | value |
|---|---|
| θ=0.22 peak P₂ | **0.4422** at k = 17 |
| θ=0.22 P₂ at k = 16 | **0.4421** |
| margin over P_TH at k=16 | **+0.1421 ≈ +9.8σ** at 1000 shots |

That places θ=0.22 alongside every other point (+8.8σ to +9.6σ) instead of at
+0.3σ.

### The longer tail disturbs nothing else — verified, not assumed

A longer observation window can only add samples *after* the first threshold
crossing, so no k\* should move. Confirmed exactly:

| θ | k\* at K_MAX=12 | k\* at K_MAX=16 | Δ |
|---|---|---|---|
| 0.2200 | 11.9303 | 11.9303 | 0.00e+00 |
| 0.2766 | 9.5059 | 9.5059 | 0.00e+00 |
| 0.3479 | 7.5738 | 7.5738 | 0.00e+00 |
| 0.4374 | 6.0289 | 6.0289 | 0.00e+00 |
| 0.5500 | 4.8142 | 4.8142 | 0.00e+00 |

All five identical to machine zero. v3 therefore changes what is *observable*, not
what is *predicted*: `pred_kstar`, `pred_slope = −0.4956` and the L1 null 1.72 are
inherited unchanged from v2 and are re-derived at zero cost by `verify_design.py`.

### Expected gain

v2's realistic ceiling was n_valid = 4, exactly G4's minimum, with zero tolerance
for one further loss. v3's target is **n_valid = 5**, restoring one point of
margin against G4.

## 4. Declared cost and depth risk (new in v3)

Recorded before the run so neither can be presented afterwards as a surprise.

**Cost.** 245 circuits × 1000 shots = 245,000 shots in 3 jobs, against v2's
185,000 in 2 — a **+32% credit increase**.

**Depth.** The deepest circuit grows from 192 to **256 CZ** (k·4 bonds·2 half-sweeps
·2 CZ per XY). This is the real risk of v3, and it cuts against the gain above.
Taking run #1's vacuum collapse as the model for per-CZ survival:

| requirement | K_MAX=12 (192 CZ) | K_MAX=16 (256 CZ) |
|---|---|---|
| W0(k=3) needed for 50% survival at full depth | 0.841 | **0.878** |
| W0(k=3) needed for 30% survival at full depth | 0.740 | 0.798 |
| implied survival for a chain sitting exactly at G0 = 0.70 | 0.240 | **0.149** |

**The G0 threshold is held at W0(k=3) ≥ 0.70, unchanged from v2.** It is a
chain-health gate, not a depth-sufficiency gate, and moving a frozen threshold to
suit a new parameter would be gate-shopping. But the table above is advisory and
pre-registered: **a chain that only just clears 0.70 is unlikely to deliver a
measurable arrival at k = 16.** Prefer the highest-W0 chain that passes, and treat
W0(k=3) ≥ 0.88 as the level at which K_MAX=16 is comfortable rather than marginal.

## 5. Frozen gates

| Gate | Condition |
|---|---|
| **G0** chain health | measured W0(k=3) ≥ 0.70 on the empirical vacuum probe |
| **G1** Trotter | worst-case Trotter error ≤ 0.05 vs continuous evolution |
| **G2** threshold | p_th = 0.30 on the postselected weight-1 sector |
| **G3** arrival | τ = k·Δt, linearly interpolated at the first upward crossing |
| **G4** fit | R² ≥ 0.99 **and** n_valid ≥ 4 |
| **G5** floor | max(signal − vacuum) ≥ 0.08 **and** w1_surv ≥ 0.50 |
| **G6** calibration | single-bond log-log r > 0.90 |

### G0 is the execution gate

**No sweep is submitted without a G0 pass.** The ranking heuristic orders
candidates only — it predicted W0 = 0.615 for the chain that empirically returned
0.034, an ~18× overestimate. The empirical probe decides. If no candidate chain
passes, the verdict is **`HOLD_G0`**, the 245-circuit sweep is **not** submitted,
and the correct next action is to probe further candidates at zero cost or report
hardware-not-ready-for-depth.

### G4 fallback, pre-committed

G4 keeps **n_valid ≥ 4**, not 5. v3's purpose is to make θ=0.22 *resolvable*, not
to make the run *depend* on it. If θ=0.22 depth-censors on hardware — the live risk
quantified in §4 — the run falls back to the **n = 4 fork test** on the remaining
θ, exactly as under v2, and that is a valid result rather than a failure. Raising
G4 to n ≥ 5 would convert v3's upside into a new single point of failure, and is
explicitly rejected.

## 6. Frozen verdicts

- `CONFIRM_CONTRACTION` — slope within 0.05 of −0.5, all gates pass
- `FIXED_CONTAINER` — slope within 0.05 of 0, **only if G5 and G6 both pass**
- `INTERMEDIATE` — slope between the two, gates pass
- `HOLD_NOISE` — G5 fails: signal never cleared the floor
- `HOLD_CENSORED` — n_valid < 4
- `HOLD_G0` — no chain passed the health probe; sweep not submitted
- `HOLD` — anything else

**A noise-flattened slope is `HOLD_NOISE`, never `FIXED_CONTAINER`.** Run #1
demonstrated this working: noise produced false arrivals at k\*≈2.4–2.9 against an
ideal 5–12, and the G5 floor margin rejected them.

## 7. Mandatory engineering fixes (carried forward, must not regress)

1. **Qubit index mapping.** `architecture.qubits` lists all 20 names *including the
   offline QB4* while the Qiskit backend exposes 19, so `enumerate(arch.qubits)`
   shifts QB5 and above by one. **This is what put run #1 on degraded qubits.**
   `backend._qb_to_idx` is the only authority; the engine raises rather than guesses.
2. **Unheralded readout** — `ssro.measure.constant.QBX.fidelity`.
3. **iqm-client 37.1.1 env conflict** — exactly one auth source; competing
   `IQM_TOKENS_FILE` / `IQM_AUTH_*` variables cleared before connecting.
4. **≤100 circuits per job** ⇒ 245 submits as 100 + 100 + 45.
5. **Fail fast** on any terminal job state.
6. **Raw counts captured and hashed** alongside the report.
7. **Double-submit guard** keyed on the manifest SHA-256. The v3 manifest hashes
   differently from v2's, so the guard will not confuse the two runs.

## 8. Execution order (credits spent only after each check passes)

0. `python3 run_lmd_willow.py verify` — **0 credits.** Must print `ALL CHECKS PASSED`.
1. `connect` — **0 credits**, read-only.
2. `metrics` — **0 credits.** Confirm **QB4 is excluded** from the index map; rank chains.
3. `g0 --i-accept-credit-spend` — ≤6 circuits. Pass iff W0(k=3) ≥ 0.70.
4. Only on a G0 pass **and** an explicit `--i-accept-credit-spend`: submit the 245
   circuits as 100+100+45, record job IDs and the guard, fetch, analyse under
   G1–G6, write the signed report.
5. No G0 pass ⇒ **`HOLD_G0`**, sweep not submitted.

## 9. Evidence tiering

Every reported number carries one of: `established` / `verified-in-simulation` /
`empirical-hardware` / `hypothesis`. A hardware number is never promoted to a
physics claim unless all frozen gates pass. A HOLD is a successful execution of the
protocol, not a failed experiment.
