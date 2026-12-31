# Live 0-credit findings from IQM Garnet

**Status: `HOLD_NO_CREDITS`. No probe ran. No sweep ran. Nothing was measured on a
chain, and nothing was spent.**

Provenance: these come from a live read-only session run by the Antigravity agent
on its own machine and codebase (`/home/antigravity/lmd-willow-iqm/`), not from
this repository's engine. Its `fetch_metrics` uses different key names
(`name2idx`, `ro`, `cal_id`). The numbers are genuine live measurements; the code
paths differ. Recorded here because they are the first real data since run #1 and
they change what we expect.

## What the read-only path established

| finding | value |
|---|---|
| online qubits | 19 of 20 — **QB4 offline, confirmed live** |
| connected 5-chains | **213** |
| top candidates | `[7,12,13,14,18]` = QB9–QB14–QB15–QB16–QB20<br>`[7,8,9,14,18]` = QB9–QB10–QB11–QB16–QB20 |
| run #1 chain `[0,1,3,4,5]` | = QB1–QB2–QB5–QB6–QB7, ranked **#8 / 213** |

**The off-by-one is real on live hardware.** `arch.qubits` returns all 20 names
including the offline QB4, shifting QB5 and above by one against Qiskit's 19-qubit
indexing. `backend._qb_to_idx` is the authority. This repository's engine already
raises rather than guessing if that mapping is absent, and the live run confirms
the trap it guards.

The quality-metric call that works live is
`client.get_quality_metric_set(calibration_set_id=...)`; `fetch_metrics` now passes
the id and falls back to the no-arg form.

## The heuristic is 18× optimistic, measured

The run #1 chain was ranked **8th best of 213** and still died:

```
predicted W0(k=3) = 0.615      observed W0(k=3) = 0.034      ratio = 18.1x
reported worst CZ fidelity     = 0.9906
effective per-CZ from observed = 0.9320   (48 CZ at k=3)
excess error per CZ beyond IRB = 0.0586
```

Reported fidelities over-predict deep-circuit survival by roughly an order of
magnitude. Multiplying independent IRB numbers ignores correlated error, leakage
and crosstalk, and on this hardware that gap is the dominant term, not a
correction.

### Two branches, and the probe separates them

Passing G0 (`W0(k=3) ≥ 0.70` over 48 CZ) needs an **effective** per-CZ fidelity of
**≥ 0.99260**.

- **If the excess error is universal**, a chain would need a *reported* CZ
  fidelity of `0.99260 + 0.0586 = 1.0512`. Impossible. No chain can pass, and the
  hardware does not support this depth at this threshold.
- **If it is localised** to the run #1 qubits (QB2/QB5 were under investigation
  for `error_0_to_1` / leakage / seepage when the session stopped), a clean chain
  at reported 0.9906 yields `W0(k=3) ≈ 0.636` — still short of 0.70, so the top
  chains must be materially better than the old one, which is consistent with
  them outranking it.

Nothing in the 0-credit data decides between these. That is exactly what the
10-circuit probe is for, and it is the cheapest way to find out.

## Consequent change: a free gate before the gate

Because the heuristic is **optimistic** — now verified, not assumed — a one-sided
inference is sound: *if even the optimistic model puts the best chain below 0.70,
the real value is below 0.70 too.* `run_gate()` therefore checks the best
predicted `W0(k=3)` first and, if it is under the threshold, returns
**`HOLD_G0_PREDICTED`** without submitting anything. `force_probe=True` overrides.

So before buying the probe, read the top-5 `pred_w0_k3` values. If none reaches
0.70, the probe's outcome is already determined and those 10 circuits are
avoidable.

## `HOLD_NO_CREDITS` is now a distinct outcome

The probe did not fail. It never ran:

```
ForbiddenError: Account does not have any credits to run PAYG jobs
```

That is a commercial stop, not a hardware verdict, and conflating it with
`HOLD_G0` would claim the chains were measured and failed when they were never
measured at all. `is_no_credit_error()` recognises credit/quota/billing refusals,
and `run_gate()` records `HOLD_NO_CREDITS` with the error text in
`g0_probe.json`, leaving the chains explicitly **untested, not failed**.

## What unblocks this

Adding IQM credits. The blocker is no longer technical: the engine, the gates, the
probe, the decision rule and the token path are all built and tested. The next
real measurement is the 10-circuit G0 probe, and it needs a funded account.

---

## Precomputed: what the top-5 ranking has to show

The top-5 `pred_w0_k3` values were printed in the live session but not captured,
so the question "can any chain pass?" is still open. The threshold is computable
now, from the one live point we do hold.

Calibrating the score model against it — worst CZ 0.9906 → predicted 0.615 over
48 CZ — implies a lumped readout×prx factor of 0.9677. Inverting:

| uniform CZ fidelity | predicted W0(k=3) | ≥ 0.70? |
|---|---|---|
| 0.9906 *(run #1 chain)* | 0.615 | no |
| 0.9930 | 0.691 | no |
| **0.99328** | **0.700** | **threshold** |
| 0.9950 | 0.761 | yes |
| 0.9970 | 0.838 | yes |

**A chain needs all four edges at CZ ≥ 0.99328.** The run #1 chain's worst edge
was 0.9906 — short by 27×10⁻⁴, about 1.4× the error budget. That is a *small*
gap, so it is entirely plausible that better-ranked chains clear it. Nothing
here forecloses the probe.

### The inference is one-sided, and only one direction is sound

- **best `pred_w0_k3` < 0.70** → certain fail. The model is optimistic (measured
  18.1×), so reality is worse. `HOLD_G0_PREDICTED` fires, nothing is submitted,
  and funding the account would buy a foregone conclusion.
- **best `pred_w0_k3` ≥ 0.70** → **unknown**, and genuinely worth measuring. A
  chain predicting 0.70 could still measure ≈0.04 if the 18× optimism is
  universal rather than localised. That is precisely the branch the 10-circuit
  probe resolves, and it is the only way to resolve it.

Read the number off the free ranking before deciding to fund:

```bash
python3 run_lmd_willow.py metrics     # 0 credits, read-only; prints top-10 predW0
```
