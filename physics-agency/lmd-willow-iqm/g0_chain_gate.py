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


def build_probe_circuits(chain, ks=(1, 3, 6), theta_idx=4):
    """Vacuum circuits at matched depth: start in |00000>, evolve, measure."""
    out = []
    for k in ks:
        spec = m.CircuitSpec("vacuum", theta_idx, k)
        qc = m.build_qiskit_circuit(spec)
        qc.name = f"g0probe_k{k}"
        out.append((k, qc))
    return out


def w0_from_counts(counts):
    """P(|00000>) — the vacuum survival probability."""
    total = sum(counts.values())
    if not total:
        return float("nan")
    zero = sum(c for b, c in counts.items() if set(b.replace(" ", "")) == {"0"})
    return zero / total


def g0_probe(backend, chain, shots=m.SHOTS, ks=(1, 3, 6), verbose=True):
    """Submit the probe for one candidate chain. Returns (passed, detail)."""
    from qiskit import transpile

    pairs = build_probe_circuits(chain, ks)
    circuits = [transpile(qc, backend, initial_layout=list(chain)) for _, qc in pairs]
    job = backend.run(circuits, shots=shots)
    res = job.result()

    w0 = {}
    for i, (k, _) in enumerate(pairs):
        w0[k] = w0_from_counts(res.get_counts(i))
    passed = bool(w0.get(3, 0.0) >= G0_W0_K3_MIN)
    detail = {"chain": list(chain), "w0": w0, "threshold": G0_W0_K3_MIN,
              "passed": passed, "job_id": str(job.job_id())}
    if verbose:
        pretty = "  ".join(f"W0(k={k})={v:.3f}" for k, v in sorted(w0.items()))
        print(f"[G0] chain={list(chain)}  {pretty}  -> "
              f"{'PASS' if passed else 'FAIL'} (need W0(k=3) >= {G0_W0_K3_MIN})")
    return passed, detail


def run_gate(backend, metrics, n_candidates=2, workdir=".", verbose=True):
    """Rank, then probe the top candidates. Returns (chain or None, record)."""
    ranked = rank_chains(backend, metrics, verbose=verbose)
    record = {"calibration_set_id": metrics.get("calibration_set_id"),
              "ranked_top": ranked[:10], "probes": []}
    chosen = None
    for cand in ranked[:n_candidates]:
        passed, detail = g0_probe(backend, cand["chain"], verbose=verbose)
        detail["pred_w0_k3"] = cand["pred_w0_k3"]
        record["probes"].append(detail)
        if passed:
            chosen = cand["chain"]
            break
    record["chosen_chain"] = chosen
    with open(f"{workdir}/g0_probe.json", "w") as fh:
        json.dump(record, fh, indent=2, default=str)
    if verbose:
        print(f"[G0] {'CHOSEN ' + str(chosen) if chosen else 'HOLD_G0 — no candidate passed'}")
    return chosen, record
