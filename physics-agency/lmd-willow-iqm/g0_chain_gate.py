"""G0 — chain-health gate, upstream of the sweep.

Run #1 failed because a lexicographic chain pick landed on degraded qubits and
edges. The excitation never propagated: the vacuum arm collapsed 1.000 -> 0.453
(k=1) -> 0.112 (k=2) -> 0.034 (k=3), and every "arrival" was noise. No amount of
care downstream recovers from that, so chain selection is now a gate with teeth.

Two stages, deliberately asymmetric in authority:

  score_chain  HEURISTIC ONLY. Predicts vacuum survival W0(k=3) from calibration
               fidelities. It is optimistic -- it predicted 0.615 for the chain
               that empirically returned 0.034, an ~18x overestimate. It is used
               ONLY to order candidates.

  g0_probe     THE HARD GATE. Three vacuum circuits (k=1,3,6) actually submitted.
               PASS iff measured W0(k=3) >= 0.70. Costs <=6 circuits for the top
               two candidates, which is the cheapest honest question available.

If no candidate passes, the verdict is HOLD_G0 and the 185-circuit sweep is NOT
submitted. Depth the hardware cannot survive produces noise, not physics.
"""

from __future__ import annotations

import itertools
import json

import numpy as np

import lmd_willow_iqm as m

G0_W0_K3_MIN = m.G0_W0_K3_MIN
CZ_PER_XY = 2                      # one XY bond compiles to two CZ on Garnet
XY_PER_STEP_PER_EDGE = 2           # ascending half + descending half


def connected_chains(coupling_edges, length=m.N_CHAIN):
    """Every simple path of `length` qubits in the coupling graph (undirected)."""
    adj = {}
    for a, b in coupling_edges:
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)

    found, seen = [], set()

    def walk(path):
        if len(path) == length:
            key = tuple(min(path, path[::-1]))
            if key not in seen:
                seen.add(key)
                found.append(list(path))
            return
        for nxt in sorted(adj.get(path[-1], ())):
            if nxt not in path:
                walk(path + [nxt])

    for start in sorted(adj):
        walk([start])
    return found


def score_chain(chain, metrics, k=3):
    """HEURISTIC predicted W0(k) from fidelities. Ordering only -- never a gate.

    Per Trotter step each of the 4 edges sees 2 XY gates (ascending + descending),
    and each XY compiles to 2 CZ, so k=3 implies 4*2*2*3 = 48 CZ. Multiplying
    independent fidelities ignores correlated error, leakage and crosstalk, which
    is exactly why it runs optimistic.
    """
    cz_uses = XY_PER_STEP_PER_EDGE * CZ_PER_XY * k
    p = 1.0
    worst_cz = 1.0
    for a, b in zip(chain, chain[1:]):
        f = metrics["cz"].get(tuple(sorted((a, b))))
        if f is None:
            return None, None
        worst_cz = min(worst_cz, f)
        p *= f ** cz_uses
    for q in chain:
        p *= metrics["readout"].get(q, 1.0)
        p *= metrics["prx"].get(q, 1.0) ** 2
    return p, worst_cz


def rank_chains(backend, metrics, top=10, verbose=True):
    edges = [tuple(sorted(e)) for e in backend.coupling_map.get_edges()]
    edges = sorted(set(edges))
    chains = connected_chains(edges)
    scored = []
    for c in chains:
        s, worst = score_chain(c, metrics)
        if s is not None:
            scored.append({"chain": c, "pred_w0_k3": s, "worst_cz": worst})
    scored.sort(key=lambda d: -d["pred_w0_k3"])
    if verbose:
        print(f"[G0] {len(chains)} connected 5-chains, {len(scored)} fully scored")
        for i, d in enumerate(scored[:top], 1):
            print(f"[G0]  #{i:<3} chain={d['chain']}  predW0(k=3)={d['pred_w0_k3']:.4f}"
                  f"  worst_cz={d['worst_cz']:.4f}")
        print("[G0] NOTE heuristic is optimistic (~18x on the run #1 chain); "
              "the probe decides.")
    return scored


def build_probe_circuits(chain, ks=(1, 3, 6, 12), theta_idx=4, probe_signal=True,
                         signal_k=12):
    """Probe circuits for one candidate chain.

    Vacuum arm: start in |00000>, evolve, measure -- pure noise accumulation.
    Signal arm (default ON, one circuit at k=12): start with a real excitation
    and measure weight-1 survival at v2's full depth. Vacuum cannot stand in for
    this, because T1 protects |00000> while it damps a prepared excitation.

    Returns [(kind, k, circuit)] -- 4 vacuum + 1 signal = 5 per chain.
    """
    out = [("vacuum", k, m.build_qiskit_circuit(m.CircuitSpec("vacuum", theta_idx, k)))
           for k in ks]
    if probe_signal:
        out.append(("signal", signal_k,
                    m.build_qiskit_circuit(m.CircuitSpec("signal", theta_idx, signal_k))))
    for kind, k, qc in out:
        qc.name = f"g0probe_{kind}_k{k}"
    return out


def w0_from_counts(counts):
    """P(|00000>) — the vacuum survival probability."""
    total = sum(counts.values())
    if not total:
        return float("nan")
    zero = sum(c for b, c in counts.items() if set(b.replace(" ", "")) == {"0"})
    return zero / total


def g0_probe(backend, chain, shots=m.SHOTS, ks=(1, 3, 6, 12), verbose=True,
             probe_signal=True, signal_k=12):
    """Submit the probe for one candidate chain. Returns (passed, detail).

    5 circuits per chain by default (4 vacuum + 1 signal), so 10 for the top-2.
    """
    from qiskit import transpile

    triples = build_probe_circuits(chain, ks, probe_signal=probe_signal,
                                   signal_k=signal_k)
    circuits = [transpile(qc, backend, initial_layout=list(chain))
                for _, _, qc in triples]
    job = backend.run(circuits, shots=shots)
    res = job.result()

    w0, w1_surv_k12 = {}, None
    for i, (kind, k, _) in enumerate(triples):
        counts = res.get_counts(i)
        if kind == "vacuum":
            w0[k] = w0_from_counts(counts)
        else:
            _pops, surv = m.weight1_populations(counts)
            w1_surv_k12 = surv
    # G0 is decided by k=3 vacuum health ALONE. Frozen, unchanged.
    passed = bool(w0.get(3, 0.0) >= G0_W0_K3_MIN)
    detail = {"chain": list(chain), "w0": w0, "threshold": G0_W0_K3_MIN,
              "passed": passed, "job_id": str(job.job_id()),
              # Both depth numbers at v2's full depth (192 CZ) are recorded. The
              # SIGNAL one decides the v3 upgrade; the vacuum one is kept because
              # the gap between them measures how optimistic the old proxy was.
              # Neither is a health gate: G0 is decided by W0(k=3) alone.
              "w0_k12": w0.get(12),
              "w1_surv_k12": w1_surv_k12}
    if verbose:
        pretty = "  ".join(f"W0(k={k})={v:.3f}" for k, v in sorted(w0.items()))
        sig = ("  signal w1_surv(k=12)=n/a" if w1_surv_k12 is None
               else f"  signal w1_surv(k=12)={w1_surv_k12:.3f}")
        print(f"[G0] chain={list(chain)}  {pretty}{sig}  -> "
              f"{'PASS' if passed else 'FAIL'} (need W0(k=3) >= {G0_W0_K3_MIN})")
    return passed, detail


def run_gate(backend, metrics, n_candidates=2, workdir=".", verbose=True,
             probe_signal=True, force_probe=False):
    """Rank, then probe the top candidates. Returns (chain or None, record)."""
    ranked = rank_chains(backend, metrics, verbose=verbose)
    record = {"calibration_set_id": metrics.get("calibration_set_id"),
              "ranked_top": ranked[:10], "probes": []}
    chosen = None

    # Gate before the gate, and it costs nothing. The ranking heuristic is
    # OPTIMISTIC -- measured 18x so on the run #1 chain (predicted W0(k=3)=0.615,
    # observed 0.034). A one-sided inference follows: if even the optimistic
    # model puts the best chain below the G0 threshold, the real value is below
    # it too, and submitting the probe would buy a foregone conclusion.
    best_pred = ranked[0]["pred_w0_k3"] if ranked else 0.0
    if ranked and best_pred < G0_W0_K3_MIN and not force_probe:
        record["probe_status"] = "HOLD_G0_PREDICTED"
        record["reason"] = (
            f"best predicted W0(k=3)={best_pred:.3f} < {G0_W0_K3_MIN}, and the "
            f"heuristic is optimistic, so no chain can pass. Probe not submitted; "
            f"0 credits spent. Use force_probe=True to measure anyway.")
        record["protocol_decision"] = {"protocol": None, "reason": record["reason"],
                                       "detail": {}}
        with open(f"{workdir}/g0_probe.json", "w") as fh:
            json.dump(record, fh, indent=2, default=str)
        if verbose:
            print(f"[G0] {record['reason']}")
        return None, record
    for cand in ranked[:n_candidates]:
        try:
            passed, detail = g0_probe(backend, cand["chain"], verbose=verbose,
                                      probe_signal=probe_signal)
        except Exception as exc:
            if not m.is_no_credit_error(exc):
                raise
            record["probe_status"] = "HOLD_NO_CREDITS"
            record["probe_error"] = f"{type(exc).__name__}: {exc}"
            record["reason"] = (
                "IQM refused to run billable work (no credits / quota). NOTHING "
                "was measured, so this is NOT a HOLD_G0 -- the chains are "
                "untested, not failed. Add credits and re-run the probe.")
            record["protocol_decision"] = {"protocol": None,
                                           "reason": record["reason"], "detail": {}}
            with open(f"{workdir}/g0_probe.json", "w") as fh:
                json.dump(record, fh, indent=2, default=str)
            if verbose:
                print(f"[G0] HOLD_NO_CREDITS — {record['probe_error']}")
                print(f"[G0] {record['reason']}")
            return None, record
        detail["pred_w0_k3"] = cand["pred_w0_k3"]
        record["probes"].append(detail)
        if passed:
            chosen = cand["chain"]
            break
    record["chosen_chain"] = chosen
    proto, reason, detail = decide_protocol(record)
    record["protocol_decision"] = {"protocol": proto, "reason": reason, "detail": detail}
    with open(f"{workdir}/g0_probe.json", "w") as fh:
        json.dump(record, fh, indent=2, default=str)
    if verbose:
        print(f"[G0] {'CHOSEN ' + str(chosen) if chosen else 'HOLD_G0 — no candidate passed'}")
        print(f"[G0] protocol decision: {proto or 'NONE'} — {reason}")
    return chosen, record


# --------------------------------------------------- protocol decision (checked)
def decide_protocol(record):
    """Pick v2 or v3 from a MEASURED signal survival. The gate decides, not a forecast.

    Rule, fixed in advance:
        among chains that PASSED G0 (W0(k=3) >= 0.70), take the best measured
        SIGNAL weight-1 survival at k=12. If it is >= 0.50, the chain has
        demonstrably carried a real excitation through v2's full depth of 192 CZ
        and v3's deeper manifest is worth +32% credits. Otherwise stay on v2.

    This is a direct measurement, not the vacuum W0(k=12) proxy it replaced.
    Vacuum is blind to T1 relaxation of the prepared excitation -- T1 drives
    |1> -> |0>, the direction that PROTECTS |00000> -- so the proxy ran
    optimistic, and the shortfall surfaces as CENSORING at large k rather than as
    a G5 failure (G5's survival term is a max over k and reads the shallowest
    circuit). The old proxy could therefore have bought v3 and returned the same
    n=4 result v2 gives, at +32% cost.

    Defaulting to v2 is deliberate: n_valid=4 is already a usable fork test, so
    the burden of proof sits on the upgrade.

    This changes the INDICATOR only. G0 (W0(k=3) >= 0.70) and G5 (0.50) are
    frozen and untouched.

    Returns (protocol, reason, detail).
    """
    passing = [p for p in record.get("probes", []) if p.get("passed")]
    if not passing:
        return None, "no chain passed G0 (W0(k=3) >= 0.70) — HOLD_G0", {}

    best = max(passing, key=lambda p: (p.get("w1_surv_k12") or 0.0))
    s12 = best.get("w1_surv_k12")
    v12 = best.get("w0_k12")
    detail = {"chain": best["chain"], "w0_k3": best["w0"].get(3),
              "w0_k12": v12, "w1_surv_k12": s12,
              "threshold": m.DEPTH_UPGRADE_W1SURV_K12_MIN,
              "indicator": "signal w1_surv(k=12), direct measurement"}
    if s12 is not None and v12 is not None:
        detail["vacuum_optimism_gap"] = v12 - s12

    if s12 is None:
        return "v2", ("signal w1_surv(k=12) not measured; defaulting to v2 rather "
                      "than paying +32% on an unverified depth claim"), detail

    if s12 >= m.DEPTH_UPGRADE_W1SURV_K12_MIN:
        return "v3", (f"signal w1_surv(k=12)={s12:.3f} >= "
                      f"{m.DEPTH_UPGRADE_W1SURV_K12_MIN} — a real excitation "
                      f"survives v2's full depth; v3 (K_MAX=16) earned"), detail

    extra = ""
    if v12 is not None and v12 >= m.DEPTH_UPGRADE_W0_K12_MIN:
        extra = (f" NOTE vacuum W0(k=12)={v12:.3f} would have passed the old "
                 f"proxy — exactly the optimism the direct measurement removes.")
    return "v2", (f"signal w1_surv(k=12)={s12:.3f} < "
                  f"{m.DEPTH_UPGRADE_W1SURV_K12_MIN} — the excitation does not "
                  f"survive v2's own full depth, so v3's longer tails would "
                  f"censor. Staying on v2; not paying +32%.{extra}"), detail
