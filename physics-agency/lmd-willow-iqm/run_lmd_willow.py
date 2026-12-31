#!/usr/bin/env python3
"""Deterministic runner for the LMD Willow-IQM test.

Credits are only ever spent by an explicit flag. The default run is free.

    python3 run_lmd_willow.py verify                 # 0 credits, no network
    python3 run_lmd_willow.py connect                # 0 credits, read-only
    python3 run_lmd_willow.py metrics                # 0 credits, read-only
    python3 run_lmd_willow.py g0                     # <=6 circuits
    python3 run_lmd_willow.py sweep --chain 7,12,13,14,18 --i-accept-credit-spend
    python3 run_lmd_willow.py fetch --jobs ID1,ID2   # re-fetch a past run

Requires IQM_TOKEN in the environment. It is never printed or written anywhere.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

import lmd_willow_iqm as m

PREREG = "PRE_LAB_WILLOW_IQM_v2.md"
PREREG_SHA = "b29799f42ac868e4a5536805fd5b4ffea5653cfe15d92de75f35f2d3302a8498"


def assert_prereg(workdir="."):
    """Abort on any pre-registration mismatch. No exceptions, no override flag."""
    import hashlib
    path = os.path.join(workdir, PREREG)
    if not os.path.exists(path):
        sys.exit(f"ABORT: {PREREG} missing — cannot run without a pre-registration")
    got = hashlib.sha256(open(path, "rb").read()).hexdigest()
    if got != PREREG_SHA:
        sys.exit(f"ABORT: pre-registration hash mismatch\n  expected {PREREG_SHA}\n"
                 f"  got      {got}\nThe frozen design has been edited. Stop.")
    print(f"[prereg] {PREREG} verified ({got[:16]}…)")


def require_verify(workdir="."):
    """Gate every paid action behind a passing zero-cost verification."""
    print("[verify] running verify_design.py (0 credits)…")
    r = subprocess.run([sys.executable, "verify_design.py"], cwd=workdir)
    if r.returncode != 0:
        sys.exit("ABORT: verify_design.py failed. Not spending credits on a design "
                 "that cannot reproduce its own reference values.")


def cmd_verify(a):
    assert_prereg()
    require_verify()
    print("\n[ok] design verified. 0 credits spent.")


def cmd_connect(a):
    assert_prereg()
    be = m.get_backend(a.qpu)
    print(f"[connect] CONNECTED  name={be.name}  num_qubits={be.num_qubits}")
    print("[connect] 0 credits spent.")
    return be


def cmd_metrics(a):
    be = cmd_connect(a)
    qb2idx = m.qubit_name_to_index(be)
    print(f"[metrics] name→index map has {len(qb2idx)} entries "
          f"(backend exposes {be.num_qubits})")
    if "QB4" in qb2idx:
        print("[metrics] WARNING: QB4 present in the map — verify it is really online")
    else:
        print("[metrics] QB4 correctly excluded ✓  (the run #1 off-by-one trap)")
    for name in ("QB1", "QB2", "QB5", "QB6", "QB7"):
        if name in qb2idx:
            print(f"[metrics]   {name} -> {qb2idx[name]}")
    mets = m.fetch_metrics(be)
    print(f"[metrics] calibration_set_id={mets['calibration_set_id']}  "
          f"observations={mets['raw_n']}  cz_edges={len(mets['cz'])}")
    import g0_chain_gate as g
    g.rank_chains(be, mets)
    print("[metrics] 0 credits spent.")
    return be, mets


def cmd_g0(a):
    be, mets = cmd_metrics(a)
    print(f"\n[credit] about to submit up to {3 * a.candidates} probe circuits "
          f"x {m.SHOTS} shots. This SPENDS CREDITS.")
    if not a.i_accept_credit_spend:
        sys.exit("[credit] refusing without --i-accept-credit-spend")
    import g0_chain_gate as g
    chain, rec = g.run_gate(be, mets, n_candidates=a.candidates)
    if chain is None:
        print("\nVERDICT: HOLD_G0 — hardware not ready for this depth. Sweep NOT submitted.")
        sys.exit(2)
    print(f"\n[g0] PASSED. Pin this chain for the sweep: --chain {','.join(map(str, chain))}")


def cmd_sweep(a):
    assert_prereg()
    require_verify()
    chain = [int(x) for x in a.chain.split(",")]
    if len(chain) != m.N_CHAIN:
        sys.exit(f"ABORT: need {m.N_CHAIN} qubits, got {len(chain)}")

    specs = m.build_circuit_specs()
    if len(specs) != 185:
        sys.exit(f"ABORT: manifest is {len(specs)} circuits, expected 185")
    sha = m.manifest_sha256(specs, chain)
    m.check_double_submit(".", sha)

    n_jobs = -(-len(specs) // m.MAX_CIRCUITS_PER_JOB)
    print(f"\n[credit] ABOUT TO SPEND: {len(specs)} circuits x {m.SHOTS} shots "
          f"= {len(specs) * m.SHOTS:,} shots, in {n_jobs} jobs, on chain {chain}.")
    if not a.i_accept_credit_spend:
        sys.exit("[credit] refusing without --i-accept-credit-spend")

    be = m.get_backend(a.qpu)
    from qiskit import transpile
    circuits = [transpile(m.build_qiskit_circuit(s), be, initial_layout=chain)
                for s in specs]
    jobs, job_ids = m.submit_batched(be, circuits)
    m.record_submission(".", sha, job_ids, chain,
                        {"qpu": a.qpu, "prereg_sha": PREREG_SHA})
    print(f"[guard] recorded {len(job_ids)} job ids in {m.GUARD_FILE}")

    results = m.wait_and_collect(jobs)
    counts = {}
    i = 0
    for res in results:
        # submission order == spec order == result order, across all batches
        for n in range(len(res.results)):
            counts[specs[i].name] = res.get_counts(n)
            i += 1
    rep = m.analyze_counts(counts)
    rep["chain"] = chain
    rep["job_ids"] = job_ids
    rep["prereg_sha"] = PREREG_SHA
    m.write_signed_report(rep, counts)


def cmd_fetch(a):
    """Re-fetch a completed run by job id — recovers lost raw counts."""
    assert_prereg()
    be = m.get_backend(a.qpu)
    specs = m.build_circuit_specs()
    counts, i = {}, 0
    for jid in a.jobs.split(","):
        res = be.retrieve_job(jid.strip()).result()
        for n in range(len(res.results)):
            counts[specs[i].name] = res.get_counts(n)
            i += 1
        print(f"[fetch] {jid.strip()} -> {len(res.results)} circuits")
    rep = m.analyze_counts(counts)
    rep["job_ids"] = a.jobs.split(",")
    rep["prereg_sha"] = PREREG_SHA
    rep["note"] = "re-fetched from IQM by job id"
    m.write_signed_report(rep, counts, prefix="lmd_willow_iqm_refetch")


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--qpu", default=m.QPU)
    p.add_argument("--i-accept-credit-spend", action="store_true",
                   dest="i_accept_credit_spend")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("verify").set_defaults(func=cmd_verify)
    sub.add_parser("connect").set_defaults(func=cmd_connect)
    sub.add_parser("metrics").set_defaults(func=cmd_metrics)
    g = sub.add_parser("g0"); g.add_argument("--candidates", type=int, default=2)
    g.set_defaults(func=cmd_g0)
    s = sub.add_parser("sweep"); s.add_argument("--chain", required=True)
    s.set_defaults(func=cmd_sweep)
    f = sub.add_parser("fetch"); f.add_argument("--jobs", required=True)
    f.set_defaults(func=cmd_fetch)
    a = p.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()
