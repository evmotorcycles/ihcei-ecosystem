# PRE-LAB — LMD Willow-IQM hardware test, v2 (supersedes lost v1)

**Status: FROZEN on commit. No gate, threshold or parameter in this document may be
edited after the first circuit of run #2 is submitted.**

---

## 0. Why there is a v2 at all

v1 of this document had SHA-256
`295eb8c36e3883dda348fafb4f3442a7f8682a0359e2adbbca769a11e7c21095`.
Its **text is permanently lost**: it lived only on the container that produced run
#1, was never pushed to a repository, and that container has been reclaimed.

A pre-registration cannot be restored from its hash — that is the entire point of a
hash. Any document that claimed to be v1 would be a forgery, and any "verified
against `295eb8c3…`" claim made from here on would be false. This file therefore
does **not** impersonate v1. It is a new pre-registration with its own hash, and it
records honestly what is inherited and what is reconstructed.

**v1's hash remains the correct citation for run #1.** Run #1's verdict (HOLD) was
reached under v1 and is not re-opened here.

### What is inherited with high confidence

The operative design was recorded outside the lost file, and this reconstruction
reproduces **all four** of v1's published reference values from first principles
(`verify_design.py`, zero cost, no hardware):

| v1 published | v2 recomputed | agreement |
|---|---|---|
| `pred_kstar = [11.93, 9.506, 7.574, 6.029, 4.814]` | identical | max rel. dev **0.0045%** |
| `pred_slope = −0.4956` | −0.4956, R² 0.999996 | exact |
| `calib sin²(θ/2) = [0.0121, 0.019, 0.0299, 0.0471, 0.0737]` | identical | exact |
| `L1 ratio null = 1.72` | 1.7219 | exact |

Four independent values matching to four significant figures is strong evidence
that the recorded design faithfully describes v1's physics. It is **not** evidence
about v1's exact text, and no such claim is made.

### What is reconstructed and may differ from v1

1. **The 185-circuit decomposition.** v1's breakdown was not recorded. v2 uses
   37 circuits per θ — 12 signal, 12 vacuum, 12 single-bond calibration, 1
   zero-depth SPAM reference — which totals exactly 185 over five θ. Both legs
   (0,2) and (0,4) are read from the *same* signal shots, since the XY evolution
   conserves excitation number and all five qubits are measured. If v1 instead ran
   the legs as separate circuit sets, v2's manifest differs while the physics does
   not.
2. **Engine source.** `lmd_willow_iqm.py` and `g0_chain_gate.py` are rewritten from
   the recorded design, not recovered. They carry forward the Antigravity fixes
   (§6) explicitly.

---

## 1. The hypothesis

    d(i,j)² = κ · τ_rt(i,j)

Two probe sites are pinned so they cannot move. Only the information coupling J is
swept. The symmetric null is genuine and pre-committed:

- **slope ≈ −0.5** → distance contracts with coupling → emergent (LMD)
- **slope ≈ 0** → distance invariant to coupling → fixed container

On a *simulated* discrete graph the −1/2 exponent is an algebraic identity and
proves nothing (see `../lmd/RED_TEAM.md`, Objection 1). Hardware is the referee.
This document governs the hardware run only.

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
K_MAX   = 12          K_VALUES = 1..12
P_TH    = 0.30        postselected weight-1 occupancy
SHOTS   = 1000        N_CHAIN = 5
LEGS    = primary (0,2), L1 (0,4)
ARMS    = signal, vacuum floor, single-bond calibration, zero-depth SPAM
TOTAL   = 185 circuits
```

## 3. Frozen gates

| Gate | Condition |
|---|---|
| **G1** Trotter | worst-case Trotter error ≤ 0.05 vs continuous evolution |
| **G2** threshold | p_th = 0.30 on the postselected weight-1 sector |
| **G3** arrival | τ = k·Δt, linearly interpolated at the first upward crossing |
| **G4** fit | R² ≥ 0.99 **and** n_valid ≥ 4 |
| **G5** floor | max(signal − vacuum) ≥ 0.08 **and** w1_surv ≥ 0.50 |
| **G6** calibration | single-bond log-log r > 0.90 |
| **G0** chain health | W0(k=3) ≥ 0.70 on the empirical vacuum probe, *upstream of the sweep* |

## 4. Frozen verdicts

- `CONFIRM_CONTRACTION` — slope within 0.05 of −0.5, all gates pass
- `FIXED_CONTAINER` — slope within 0.05 of 0, **only if G5 and G6 both pass**
- `INTERMEDIATE` — slope between the two, gates pass
- `HOLD_NOISE` — G5 fails: signal never cleared the floor
- `HOLD_CENSORED` — n_valid < 4
- `HOLD` — anything else

**A noise-flattened slope is `HOLD_NOISE`, never `FIXED_CONTAINER`.** Run #1
demonstrated this gate working: noise produced false arrivals at k*≈2.4–2.9 against
an ideal 5–12, and the G5 floor margin correctly rejected them.

## 5. Declared pre-run power analysis (new in v2)

Computed before run #2, recorded here so it cannot be presented as a post-hoc
excuse. On a **perfect, noiseless** device at 1000 shots:

| θ | ideal peak P₂ | margin over P_TH | margin in σ |
|---|---|---|---|
| **0.2200** | **0.3038** | **+0.0038** | **+0.3σ** |
| 0.2766 | 0.4278 | +0.1278 | +8.8σ |
| 0.3479 | 0.4395 | +0.1395 | +9.6σ |
| 0.4374 | 0.4398 | +0.1398 | +9.6σ |
| 0.5500 | 0.4363 | +0.1363 | +9.4σ |

**θ = 0.22 cannot yield a reliable arrival under this design, even on flawless
hardware.** Shot noise at 1000 shots is σ ≈ 0.0145, nearly 4× the entire margin;
the noiseless dress rehearsal in `verify_design.py` censors it. The cause is not
decoherence: K_MAX = 12 truncates 5 steps before that θ's arrival peak at k = 17,
and the k=12 value merely grazes the threshold. K_MAX = 16 would lift the margin to
+0.1421 (≈ +9.8σ) and bring it in line with every other point.

**Consequence, pre-committed:** the expected ceiling for run #2 is **n_valid = 4**,
exactly G4's minimum. The design has **zero tolerance for any further censoring** —
one additional loss gives n_valid = 3 and `HOLD_CENSORED` automatically.

**K_MAX is nevertheless held at 12 for v2, deliberately.** Run #1's only identified
defect was a degraded chain. Run #2 changes that one variable and nothing else, so
a differing outcome is attributable to chain health. Raising K_MAX at the same time
would confound the replication, and deeper circuits cost fidelity besides. Any
K_MAX change belongs in a separate v3, pre-registered before it is run, and
justified by what G0 shows about depth tolerance.

## 6. Mandatory engineering fixes (carried forward, must not regress)

1. **Qubit index mapping.** `architecture.qubits` lists all 20 names *including the
   offline QB4*, while the Qiskit backend exposes 19. `enumerate(arch.qubits)`
   therefore shifts QB5 and everything above it by one. **This is what put run #1
   on degraded qubits.** `backend._qb_to_idx` is the only authority; the engine
   raises rather than guessing if it is absent.
2. **Unheralded readout** — `ssro.measure.constant.QBX.fidelity`.
3. **iqm-client 37.1.1 env conflict** — exactly one auth source; competing
   `IQM_TOKENS_FILE` / `IQM_AUTH_*` variables are cleared before connecting.
4. **≤100 circuits per job** (Resonance hard limit) ⇒ 185 submits as 100 + 85.
5. **Fail fast** on any terminal job state.
6. **Raw counts captured and hashed** alongside the report.
7. **Double-submit guard** — `last_job_garnet.json` keyed on the manifest SHA-256.
   Credits are real money; an identical manifest refuses to resubmit.

## 7. Execution order (credits spent only after each check passes)

0. `python3 verify_design.py` — **0 credits.** Must print `ALL CHECKS PASSED`.
1. Read-only connection check — **0 credits.**
2. Fetch metrics, print the name→index map, **confirm QB4 is excluded**, rank all
   connected 5-chains — **0 credits.**
3. **G0 probe**, top-2 chains, ≤6 circuits. Pass iff W0(k=3) ≥ 0.70.
4. If a chain passes: pin it, submit 185 circuits as 100 + 85, record job IDs and
   the guard, fetch, analyse under G1–G6, write the signed report.
5. If no chain passes: **`HOLD_G0`. Do not submit the sweep.** Recalibrate the
   heuristic against probe data at 0 credits and probe further candidates, or
   report hardware-not-ready-for-depth.

Note on the ranking heuristic: it predicted W0 = 0.615 for the chain that
empirically gave 0.034 — an ~18× overestimate. **The empirical probe is the hard
gate; the score only orders candidates.**

## 8. Evidence tiering

Every reported number carries one of: `established` / `verified-in-simulation` /
`empirical-hardware` / `hypothesis`. A hardware number is never promoted to a
physics claim unless all frozen gates pass.
