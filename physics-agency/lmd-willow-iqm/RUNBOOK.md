# RUNBOOK — running the LMD Willow-IQM test on your own machine

**Default protocol: v2** (`K_MAX=12`, 185 circuits). **v3 is an upgrade that must
be earned by measurement** — the G0 depth probe decides, not a forecast. See
§ "Step 3" below.

Three pre-registrations exist and **none is ever edited**:

| version | SHA-256 | status |
|---|---|---|
| v1 | `295eb8c3…` | text **lost**; citation for run #1 only; not runnable |
| v2 | `b29799f4…` | frozen, **still runnable**: `--prereg v2` (K_MAX=12, 185 circuits) |
| v3 | `398d2b40…` | frozen, **earned on demand** (K_MAX=16, 245 circuits) |

A later protocol never rewrites an earlier run's provenance. Read
`PRE_LAB_WILLOW_IQM_v3.md` §0 and §3 before running; v2 §0 records why v1's text
is unrecoverable and which parts of the engine are reconstruction.

## Why you run this, not the cloud session

Claude Code on the web cannot hold a raw API token. Secrets there live on the
egress proxy, which injects them into outbound requests — the same substitution
architecture that produced `401 Missing or invalid authentication credentials`.
On your machine a plain environment variable works, which is what `iqm-client`
expects.

```bash
export IQM_TOKEN='<fresh Resonance token>'   # a new token invalidates the old ones
```

Never commit it, never echo it. Nothing here writes it anywhere.

## Install

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install numpy scipy qiskit qiskit-aer qiskit-iqm
```

## Step 0 — verify. 0 credits, no network.

```bash
python3 run_lmd_willow.py verify                 # v2 (default)
python3 run_lmd_willow.py --prereg v3 verify     # v3, if the probe earns it
```

Must end `ALL CHECKS PASSED`. The pre-registration hash is checked on every
invocation and aborts on any edit — tested against a single appended blank line.
Every paid command re-runs this first, under the same protocol, and refuses to
spend if it fails.

What it proves locally: the XY bond equals `exp(-iφ(XX+YY)/2)` to 1.11e-16; the
Qiskit `XXPlusYYGate` convention matches an independent exact simulator to
**0.00e+00**; all four v1 reference values reproduce; the manifest is exactly 245
(v3) or 185 (v2); and the full analysis path returns `CONFIRM_CONTRACTION` on
noiseless data.

| protocol | K_MAX | circuits | n_valid | slope | R² |
|---|---|---|---|---|---|
| **v2 (default)** | **12** | **185** | **4** | **−0.4973** | 0.999925 |
| v3 (earned) | 16 | 245 | 5 | −0.4954 | 0.999947 |

n_valid=4 under v2 is already a usable fork test: −0.5 against 0 is an enormous
separation, so the burden of proof sits on the upgrade, not on staying put.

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
`enumerate(arch.qubits)` shifts QB5 upward by one. That off-by-one put run #1 on
degraded qubits. The engine reads `backend._qb_to_idx` and raises rather than
guessing.

## Step 3 — G0. The execution gate *and* the protocol decision. ≤8 circuits.

```bash
python3 run_lmd_willow.py g0 --i-accept-credit-spend
```

**No sweep is submitted without a G0 pass.** Probes the top-2 ranked chains with
4 vacuum circuits each at **k = 1, 3, 6, 12**, reading two different things from
the same 8 circuits:

- **W0(k=3) ≥ 0.70 — the health gate.** Pass/fail for G0. Unchanged, and not
  moved to suit anything.
- **W0(k=12) — the depth indicator.** k=12 is v2's *full* depth, 192 CZ. This is
  not a gate; it feeds the upgrade rule below.

The ranking heuristic is optimistic — it predicted 0.615 for the chain that
empirically gave 0.034 — so the probe, not the score, decides. Failure ⇒
`HOLD_G0`, exit code 2, sweep not submitted.

### The upgrade rule, applied automatically

```
among chains that PASSED G0:
    best measured W0(k=12) ≥ 0.50  →  v3  (K_MAX=16, 245 circuits)
    otherwise                      →  v2  (K_MAX=12, 185 circuits)
```

The logic: if a chain cannot hold v2's *own* full depth at 50%, v3's longer tails
will censor, and paying +32% buys nothing. `decide_protocol()` applies this and
prints the verdict plus the exact next command, so the decision is recorded in
`g0_probe.json` rather than made by judgement at the keyboard. It also reports the
implied survival at v3's 256 CZ (`W0(k=12)^(256/192)`) for context.

Candidates carried over: `[7,12,13,14,18]` and `[7,8,9,14,18]`. The run #1 chain
`[0,1,3,4,5]` ranked #8/213 and empirically failed.

## Step 4 — the sweep. Use the protocol step 3 chose.

```bash
# whichever of these `g0` printed:
python3 run_lmd_willow.py --prereg v2 sweep --chain <chain> --i-accept-credit-spend
python3 run_lmd_willow.py --prereg v3 sweep --chain <chain> --i-accept-credit-spend
```

v2 submits 185 circuits as 100+85; v3 submits 245 as 100+100+45 (Resonance caps a
job at 100), costing **+32%**.
Writes `last_job_garnet.json` keyed on the manifest SHA-256; v2 and v3 manifests
hash differently, so the guard cannot confuse the two runs and an identical
manifest refuses to resubmit. Raw counts and the report are written with their own
SHA-256.

## Recovering run #1 — no new circuits, no credits

Run #1's raw counts were lost locally but **IQM still holds them**:

```bash
python3 run_lmd_willow.py --prereg v2 fetch \
  --jobs 01a2cdc0-7d0b-7267-92ba-74c678879678,01a2cdc0-9163-720a-9982-86425a2b231f
```

Use `--prereg v2`: run #1 was a 185-circuit run. `fetch` now runs the attribution
check automatically against run #1's recorded figures and forces `HOLD` on a
mismatch, so a mis-ordered manifest cannot produce a confident wrong answer. Full
detail and a place to record the result: **`RECOVERY.md`**.

## What to expect under v3

θ=0.22 was the point v3 exists to recover. Under v2 its ideal peak was 0.3038
against a 0.30 threshold — **+0.3σ**, censored even on noiseless data. At k=16 it
reaches **0.4421, +9.8σ**, and the noiseless rehearsal now resolves it at
k\*=12.043. All five first-crossings are unchanged by the longer window (verified
to 0.00e+00), so v3 changes what is *observable*, not what is *predicted*.

**G4 still requires n_valid ≥ 4, not 5.** If θ=0.22 depth-censors on hardware —
the live risk above — the run falls back to the n=4 fork test exactly as under v2,
and that is a valid result. Raising G4 to 5 would turn v3's upside into a new
single point of failure, and the pre-registration explicitly rejects it.

## Reading the verdict

- `CONFIRM_CONTRACTION` / `FIXED_CONTAINER` — only with all gates passing.
  `FIXED_CONTAINER` additionally requires G5 **and** G6, so a noise-flattened slope
  can never be reported as a fixed container.
- `HOLD_NOISE` — signal never cleared the vacuum floor. Run #1 returned this, and
  it was the gates working: noise produced false arrivals at k\*≈2.4–2.9 against an
  ideal 5–12, and G5 rejected them.
- `HOLD_CENSORED` — fewer than 4 uncensored arrivals.
- `HOLD_G0` — no chain passed the health probe; sweep not submitted.

A HOLD is a successful execution of the protocol, not a failed experiment. No
hardware number becomes a physics claim unless every frozen gate passes.
