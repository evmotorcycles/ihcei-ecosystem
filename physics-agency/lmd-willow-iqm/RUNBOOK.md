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

### Getting the token in, without it touching chat, history or the repo

**Before any network command the runner asks where the token should come from and
waits for your answer.** It never assumes:

```
IQM token needed. Choose where to put it (I will wait):
 [1] Paste hidden now via getpass (recommended; not echoed, not stored)
 [2] You write .iqm_token (chmod 600) yourself, then reply '2'
 [3] You export IQM_TOKEN in your shell, then reply '3'
 I never echo, log, or commit the token.
Choice for the connection check [1/2/3]:
```

It flags what it can already see (`IQM_TOKEN` set, or `.iqm_token` present), and
if you pick an option whose source is missing it says so and asks again rather
than failing later with an opaque 401. Nothing proceeds until you answer **and**
the 0-credit connect check passes.

```
$ python3 run_lmd_willow.py connect
[prereg] v2 PRE_LAB_WILLOW_IQM_v2.md verified (b29799f42ac868e4…)  K_MAX=12  manifest=185
IQM Resonance token for the connection check (hidden):
[auth] token accepted (hidden input; not stored, not logged)
[connect] CONNECTED  name=garnet  num_qubits=19  (0 credits)
```

`getpass` keeps it off the screen and out of shell history. It lives in the
process environment only — never a command line, a log, a report or the repo.
`.iqm_token` must be `chmod 600`; a group- or world-readable file is **refused**,
and the filename is in `.gitignore`.

On a non-interactive stdin the runner cannot wait for a choice, so it prints the
menu plus these and stops:

```bash
read -rs IQM_TOKEN && export IQM_TOKEN          # hidden, no shell history
# or
install -m 600 /dev/null .iqm_token && read -rs T && printf %s "$T" > .iqm_token && unset T
```

**On a 401** the runner says so plainly and prompts once for a fresh token — a new
Resonance token invalidates older ones, so a stale value fails every time and
retrying it is pointless. It never loops on a stale credential.

There is no proxy substitution on your machine, so a plain environment variable
is the right mechanism here; the `IQM_TOKEN_RAW` proxy-swap that caused the
original 401 does not apply.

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

Prompts for the token if needed, then does the read-only check. **Every command
that touches the network runs this check first and aborts if it fails**, so no
credit-spending path can start on a bad credential.

### Flags work in either position

`--prereg`, `--qpu` and `--i-accept-credit-spend` are accepted **before or after**
the subcommand, and **`submit` is an alias for `sweep`**. All of these are valid:

```bash
python3 run_lmd_willow.py g0 --i-accept-credit-spend
python3 run_lmd_willow.py --i-accept-credit-spend g0
python3 run_lmd_willow.py submit --prereg v3 --chain 7,12,13,14,18 --i-accept-credit-spend
python3 run_lmd_willow.py --prereg v3 sweep --chain 7,12,13,14,18 --i-accept-credit-spend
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

## Step 3 — G0. The execution gate *and* the protocol decision. 10 circuits.

```bash
python3 run_lmd_willow.py g0 --i-accept-credit-spend
```

**No sweep is submitted without a G0 pass.** Probes the top-2 ranked chains with
**5 circuits each — 4 vacuum at k = 1, 3, 6, 12 and 1 signal at k = 12** — reading
three distinct things:

- **W0(k=3) ≥ 0.70 — the health gate.** Pass/fail for G0. Frozen, unmoved.
- **signal w1_surv(k=12) — the upgrade indicator.** A *real excitation* carried
  through v2's full depth of 192 CZ. This is what decides v2 vs v3.
- **W0(k=12) — recorded only.** Kept because the gap between it and the signal
  number measures how optimistic a vacuum proxy is on this hardware.

### Why the indicator is a signal circuit, not vacuum

T1 drives |1⟩→|0⟩, which is the direction that *protects* |00000⟩. Vacuum is
therefore blind to the relaxation of a prepared excitation. At ~48 sequential CZ
a chain at W0(k=12)=0.50 implies signal survival nearer **0.39–0.48** depending
on T1 — and that shortfall appears as **censoring** at large k (θ=0.22 arrives at
k≈11.93 and simply never crosses 0.30), *not* as a G5 failure, because G5's
survival term is a max over k and reads the shallowest circuit. A vacuum proxy
could thus have bought v3 and returned the very n=4 result v2 gives, at +32%
cost. The probe now measures the quantity that governs censoring.

This changes the **indicator** only. G0 (0.70) and G5 (0.50) are frozen and
untouched.

The ranking heuristic is optimistic — it predicted 0.615 for the chain that
empirically gave 0.034 — so the probe, not the score, decides. Failure ⇒
`HOLD_G0`, exit code 2, sweep not submitted.

Candidates carried over: `[7,12,13,14,18]` and `[7,8,9,14,18]`. The run #1 chain
`[0,1,3,4,5]` ranked #8/213 and empirically failed.

### The upgrade rule, applied automatically

```
among chains that PASSED G0:
    best measured signal w1_surv(k=12) ≥ 0.50  →  v3  (K_MAX=16, 245 circuits)
    otherwise                                  →  v2  (K_MAX=12, 185 circuits)
```

The logic: if a chain cannot hold v2's *own* full depth at 50%, v3's longer tails
will censor, and paying +32% buys nothing.

**The indicator is not a gate.** It selects the protocol only. The actual gate on
the signal is **G5** (`max(signal − vacuum) ≥ 0.08` and `w1_surv ≥ 0.50`),
computed in `evaluate_gates`, which never sees any probe value. The indicator
decides what you pay for; G5 decides what counts; and the n=4 fallback covers
θ=0.22 censoring either way.

`g0_probe.json` records both depth numbers, the decision, the reason, and
`vacuum_optimism_gap = W0(k=12) − w1_surv(k=12)`. `decide_protocol()` applies this and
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
