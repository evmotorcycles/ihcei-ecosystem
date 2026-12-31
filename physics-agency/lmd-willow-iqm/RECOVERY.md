# Step 1 — free recovery of run #1 (0 credits)

**Status: NOT YET EXECUTED. Requires a machine that can reach IQM.**

Run #1's raw counts were lost with the container that produced them. IQM still
holds the results server-side, so they are recoverable by job ID at **no credit
cost**. This is the only piece of lost evidence that is retrievable.

## Why this cannot run from the Claude Code web session

Two independent blockers, both verified rather than assumed:

1. **Network.** All IQM hosts are refused by this session's egress policy:
   `cocos.resonance.meetiqm.com`, `resonance.iqm.tech` and
   `api.resonance.iqm.com` each return `connect_rejected, HTTP 403`.
2. **Credentials.** The web session cannot hold a raw token at all; secrets live
   on the egress proxy, which injects them — the same substitution architecture
   that produced the original `401 Missing or invalid authentication
   credentials`.

Allowing the hosts would not fix the second problem. Run it where a plain
environment variable works.

## The command

```bash
export IQM_TOKEN='<fresh Resonance token>'
python3 run_lmd_willow.py --prereg v2 fetch \
  --jobs 01a2cdc0-7d0b-7267-92ba-74c678879678,01a2cdc0-9163-720a-9982-86425a2b231f
```

`--prereg v2` is required: run #1 was a 185-circuit run. Under the v3 default the
manifest would be 245 and every count would land in the wrong slot.

## The attribution problem, and how it is checked

The shot data coming back from IQM is genuine. **v1's circuit ordering was never
recorded**, so if v2's reconstructed manifest orders circuits differently, the
counts are real but assigned to the wrong slots — and the re-analysis would be
confidently wrong.

`fetch` therefore runs `check_run1_attribution()` automatically when it sees run
#1's job IDs, comparing re-derived figures against what run #1 actually reported:

| quantity | recorded in run #1 |
|---|---|
| `n_valid` | 0 |
| G6 calibration r | 0.8025 |
| vacuum W0(k=1) | 0.453 |
| vacuum W0(k=2) | 0.112 |
| vacuum W0(k=3) | 0.034 |
| w1_surv range | 0.106 – 0.156 |
| chain | `[0, 1, 3, 4, 5]` |
| report SHA | `9659c497c13fc095d8f3770b77e586a705a7e79036f174c979e749dc622662fa` |

On a match it prints `ATTRIBUTION CONSISTENT`. On a mismatch it prints
`ATTRIBUTION MISMATCH`, forces the verdict to `HOLD`, and records the reason —
**archive the raw counts, discard the per-circuit re-analysis.** A mismatch is not
a failure of the recovery; it is the expected outcome if v1 ordered its manifest
differently, and the raw shot data is still worth preserving.

## What to commit afterwards

- `lmd_willow_iqm_refetch_raw.json` — the recovered counts, with SHA
- `lmd_willow_iqm_refetch_report.json` — re-analysis plus the attribution verdict
- the printed `ATTRIBUTION CONSISTENT` / `MISMATCH` line, pasted below

```
RESULT (paste here after running):

  date:
  attribution:
  notes:
```

Run #1's verdict stands at **HOLD** under v1 regardless of what the recovery
shows. Recovery restores evidence; it does not re-open the result.
