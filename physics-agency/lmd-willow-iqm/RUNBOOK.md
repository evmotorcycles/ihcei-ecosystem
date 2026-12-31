# RUNBOOK — running the LMD Willow-IQM test on your own machine

This package is **reconstruction v2**. The v1 engine and its pre-registration were
lost with the container that produced run #1 and were never pushed; v1's text
cannot be recovered from its hash. Read `PRE_LAB_WILLOW_IQM_v2.md` §0 before you
run anything — it records exactly what is inherited and what is rebuilt.

## Why you run this, not the cloud session

Claude Code on the web cannot hold a raw API token. Secrets there live on the
egress proxy, which injects them into outbound requests — the same substitution
architecture that produced the `401 Missing or invalid authentication credentials`
on the earlier attempts. On your machine a plain environment variable works, which
is what `iqm-client` expects.

```bash
export IQM_TOKEN='<fresh Resonance token>'      # generating a new one invalidates old ones
```

Never commit it, never echo it. Nothing in this package writes it anywhere.

## Install

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install numpy scipy qiskit qiskit-aer qiskit-iqm
```

## Step 0 — verify the design. 0 credits, no network.

```bash
python3 run_lmd_willow.py verify
```

Must end `ALL CHECKS PASSED`. This proves, locally: the XY bond equals
`exp(-iφ(XX+YY)/2)` to 1e-16; the Qiskit `XXPlusYYGate` convention matches an
independent exact simulator **exactly** (dev 0.00e+00); all four v1 reference
values reproduce; the manifest is exactly 185 circuits; and the full analysis path
returns `CONFIRM_CONTRACTION` at slope −0.4973 on noiseless data.

Every paid command re-runs this first and refuses to spend if it fails. The
pre-registration hash is checked on every invocation and aborts on any edit.

## Step 1 — connect. 0 credits, read-only.

```bash
python3 run_lmd_willow.py connect
```

## Step 2 — metrics and chain ranking. 0 credits, read-only.

```bash
python3 run_lmd_willow.py metrics
```

**Check the line `QB4 correctly excluded ✓`.** `architecture.qubits` lists all 20
names including the offline QB4 while the backend exposes 19, so
`enumerate(arch.qubits)` shifts QB5 upward by one. That off-by-one is what put run
#1 on degraded qubits. The engine reads `backend._qb_to_idx` and raises rather than
guessing.

## Step 3 — G0 chain-health probe. ≤6 circuits.

```bash
python3 run_lmd_willow.py g0 --i-accept-credit-spend
```

Probes the top-2 ranked chains with 3 vacuum circuits each. **Pass iff measured
W0(k=3) ≥ 0.70.** The ranking heuristic is optimistic — it predicted 0.615 for the
chain that empirically gave 0.034 — so the probe, not the score, is the gate.

If nothing passes: **`HOLD_G0`, exit code 2, and the sweep is not submitted.**
That is the correct outcome, not a failure to work around. Candidates carried over
from the earlier session: `[7,12,13,14,18]` and `[7,8,9,14,18]`. The run #1 chain
`[0,1,3,4,5]` ranked #8/213 and empirically failed.

## Step 4 — the sweep. 185 circuits × 1000 shots.

```bash
python3 run_lmd_willow.py sweep --chain 7,12,13,14,18 --i-accept-credit-spend
```

Submits as 100 + 85 (Resonance caps a job at 100). Writes `last_job_garnet.json`
keyed on the manifest SHA-256; an identical manifest refuses to resubmit, so you
cannot pay twice by accident. Raw counts and the report are written with their own
SHA-256.

## Recovering run #1 instead — no new circuits

Run #1's raw counts were lost locally but **IQM still holds them server-side**:

```bash
python3 run_lmd_willow.py fetch \
  --jobs 01a2cdc0-7d0b-7267-92ba-74c678879678,01a2cdc0-9163-720a-9982-86425a2b231f
```

This costs nothing and restores the lost evidence. Worth doing before anything
else. Note the analysis will be applied under v2's reconstructed manifest ordering
— if v1 ordered its 185 circuits differently, the per-circuit attribution will be
wrong even though the shot data is genuine. Sanity-check against the recorded run
#1 figures (`n_valid=0`, `G6 r=0.8025`, `w1_surv≈0.106–0.156`, vacuum W0 collapsing
`1.000 → 0.453 → 0.112 → 0.034`) before trusting the re-analysis.

## What to expect, stated in advance

`PRE_LAB_WILLOW_IQM_v2.md` §5 pre-registers a power analysis you should read before
spending:

| θ | ideal peak P₂ | margin over 0.30 | margin in σ at 1000 shots |
|---|---|---|---|
| **0.2200** | **0.3038** | **+0.0038** | **+0.3σ** |
| 0.2766–0.5500 | 0.428–0.440 | +0.128 to +0.140 | +8.8σ to +9.6σ |

**θ=0.22 cannot produce a reliable arrival even on perfect hardware** — it is
censored in the noiseless dress rehearsal. The cause is not decoherence: K_MAX=12
stops 5 steps short of that θ's arrival peak at k=17. So the realistic ceiling is
**n_valid = 4, exactly G4's minimum, with zero tolerance for one more loss.**

K_MAX is held at 12 anyway, on purpose: run #1's only identified defect was the
chain, so run #2 should change that one variable. Raising K_MAX to 16 (which would
lift θ=0.22 to ≈+9.8σ) belongs in a pre-registered v3, justified by what G0 shows
about depth tolerance — not slipped into this run.

## Reading the verdict

- `CONFIRM_CONTRACTION` / `FIXED_CONTAINER` — only with all gates passing.
  `FIXED_CONTAINER` additionally requires G5 **and** G6, so a noise-flattened slope
  can never be reported as a fixed container.
- `HOLD_NOISE` — signal never cleared the vacuum floor. This is what run #1
  returned, and it was the gates working correctly: noise produced false arrivals
  at k*≈2.4–2.9 against an ideal 5–12, and G5 rejected them.
- `HOLD_CENSORED` — fewer than 4 uncensored arrivals.

A HOLD is a successful run of the protocol, not a failed experiment. Nothing here
promotes a hardware number to a physics claim unless every frozen gate passes.
