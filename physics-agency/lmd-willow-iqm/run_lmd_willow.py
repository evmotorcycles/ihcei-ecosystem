#!/usr/bin/env python3
"""Deterministic runner for the LMD Willow-IQM test.

Credits are only ever spent by an explicit flag. The default run is free.

    python3 run_lmd_willow.py verify                 # 0 credits, no network
    python3 run_lmd_willow.py connect                # 0 credits, read-only
    python3 run_lmd_willow.py metrics                # 0 credits, read-only
    python3 run_lmd_willow.py g0 --i-accept-credit-spend     # <=8 circuits
    python3 run_lmd_willow.py sweep --chain 7,12,13,14,18 --i-accept-credit-spend
    python3 run_lmd_willow.py fetch --jobs ID1,ID2           # re-fetch a past run

`submit` is accepted as an alias for `sweep`, and --prereg / --qpu /
--i-accept-credit-spend may be given before OR after the subcommand.

IQM access: before ANY network command the runner asks where the token should
come from (hidden getpass / .iqm_token / exported IQM_TOKEN) and WAITS for your
answer, then runs the 0-credit connection check. The token is never echoed,
logged, written to shell history, or committed.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

import lmd_willow_iqm as m

TOKEN_FILE = ".iqm_token"


# ----------------------------------------------------------- token acquisition
def _load_token_file(workdir="."):
    """Read .iqm_token if present. Refuses a world/group-readable file."""
    path = os.path.join(workdir, TOKEN_FILE)
    if not os.path.exists(path):
        return None
    mode = os.stat(path).st_mode & 0o077
    if mode:
        sys.exit(f"ABORT: {TOKEN_FILE} is group/world readable. "
                 f"Run: chmod 600 {TOKEN_FILE}")
    tok = open(path).read().strip()
    return tok or None


TOKEN_MENU = """
IQM token needed. Choose where to put it (I will wait):
 [1] Paste hidden now via getpass (recommended; not echoed, not stored)
 [2] You write .iqm_token (chmod 600) yourself, then reply '2'
 [3] You export IQM_TOKEN in your shell, then reply '3'
 I never echo, log, or commit the token."""

NON_INTERACTIVE_HELP = f"""
stdin is not interactive, so I cannot wait for your choice. Do one of these in
your own terminal, then re-run the same command:

  [2] write a private token file next to the runner:
        install -m 600 /dev/null {TOKEN_FILE} && read -rs T && \
          printf %s "$T" > {TOKEN_FILE} && unset T

  [3] export it for this shell (hidden, no shell history):
        read -rs IQM_TOKEN && export IQM_TOKEN

  [1] or run from an interactive terminal and choose 1 at the menu.

{TOKEN_FILE} is in .gitignore and must stay chmod 600."""


def choose_token_location(workdir=".", reason="IQM access"):
    """Ask where the token lives, and WAIT. Never assumes, never echoes.

    Called before any network command. The token is placed in this process's
    environment only -- never a command line, a log, a report, the guard file or
    the repo.
    """
    if not sys.stdin.isatty():
        print(TOKEN_MENU)
        sys.exit(NON_INTERACTIVE_HELP)

    for attempt in range(3):
        print(TOKEN_MENU)
        if os.environ.get("IQM_TOKEN"):
            print(" (detected: IQM_TOKEN is already set in this environment "
                  "— choose 3 to use it)")
        if os.path.exists(os.path.join(workdir, TOKEN_FILE)):
            print(f" (detected: {TOKEN_FILE} exists — choose 2 to use it)")
        try:
            choice = input(f"Choice for {reason} [1/2/3]: ").strip()
        except EOFError:
            sys.exit("ABORT: no choice received.")

        if choice == "1":
            import getpass
            tok = getpass.getpass("IQM Resonance token (hidden): ").strip()
            if not tok:
                print("  empty token; try again.")
                continue
            os.environ["IQM_TOKEN"] = tok
            print("[auth] token accepted (hidden input; not stored, not logged)")
            return "prompt"

        if choice == "2":
            tok = _load_token_file(workdir)   # exits if group/world readable
            if not tok:
                print(f"  {TOKEN_FILE} not found or empty. Write it, then "
                      f"choose 2 again.")
                continue
            os.environ["IQM_TOKEN"] = tok
            print(f"[auth] token loaded from {TOKEN_FILE} (chmod 600)")
            return "file"

        if choice == "3":
            if not os.environ.get("IQM_TOKEN"):
                print("  IQM_TOKEN is not set in this process. Export it in the "
                      "shell you launch this from, then choose 3 again.")
                continue
            print("[auth] using IQM_TOKEN from the environment")
            return "environment"

        print("  please answer 1, 2 or 3.")

    sys.exit("ABORT: no usable token source after 3 attempts. Nothing was spent.")


def _is_auth_error(exc):
    text = f"{type(exc).__name__}: {exc}".lower()
    return any(t in text for t in ("401", "unauthorized", "authentication",
                                   "invalid token", "credentials"))


def connect_checked(qpu, workdir=".", reason="IQM access"):
    """Acquire a token if needed, then do the 0-credit read-only connection check.

    One retry only, and only on a credential error: a Resonance token is
    invalidated when a new one is generated, so a stale value fails every time
    and retrying it is pointless. Any other failure aborts immediately.
    """
    choose_token_location(workdir, reason)
    try:
        be = m.get_backend(qpu)
        print(f"[connect] CONNECTED  name={be.name}  num_qubits={be.num_qubits}  "
              f"(0 credits)")
        return be
    except Exception as exc:
        if not _is_auth_error(exc):
            sys.exit(f"ABORT: could not reach the backend — {type(exc).__name__}: {exc}")
        print(f"[auth] credential rejected by IQM ({type(exc).__name__}). A new "
              f"Resonance token invalidates older ones, so a stale value will "
              f"never succeed.")
        if not sys.stdin.isatty():
            sys.exit("ABORT: cannot prompt for a fresh token (stdin not interactive).")
        import getpass
        tok = getpass.getpass("Fresh IQM Resonance token (hidden): ").strip()
        if not tok:
            sys.exit("ABORT: empty token.")
        os.environ["IQM_TOKEN"] = tok
        try:
            be = m.get_backend(qpu)
        except Exception as exc2:
            sys.exit(f"ABORT: still rejected after a fresh token — "
                     f"{type(exc2).__name__}: {exc2}")
        print(f"[connect] CONNECTED  name={be.name}  num_qubits={be.num_qubits}  "
              f"(0 credits)")
        return be


def assert_prereg(workdir="."):
    """Abort on any pre-registration mismatch. No exceptions, no override flag."""
    import hashlib
    proto = m.PROTOCOLS[m.ACTIVE_PROTOCOL]
    path = os.path.join(workdir, proto["prereg"])
    if not os.path.exists(path):
        sys.exit(f"ABORT: {proto['prereg']} missing — cannot run without a "
                 f"pre-registration")
    got = hashlib.sha256(open(path, "rb").read()).hexdigest()
    if got != proto["sha"]:
        sys.exit(f"ABORT: pre-registration hash mismatch for {m.ACTIVE_PROTOCOL}\n"
                 f"  expected {proto['sha']}\n  got      {got}\n"
                 f"The frozen design has been edited. Stop.")
    print(f"[prereg] {m.ACTIVE_PROTOCOL} {proto['prereg']} verified ({got[:16]}…)  "
          f"K_MAX={m.K_MAX}  manifest={proto['n_circuits']}")


def require_verify(workdir="."):
    """Gate every paid action behind a passing zero-cost verification."""
    # The protocol MUST be propagated to the subprocess. Without it the child
    # defaults to the active-protocol constant and would verify a different
    # K_MAX than the one the parent just hash-verified -- reporting "verified
    # under v2" while actually exercising v3.
    print(f"[verify] running verify_design.py under {m.ACTIVE_PROTOCOL} (0 credits)…")
    r = subprocess.run([sys.executable, "verify_design.py", m.ACTIVE_PROTOCOL],
                       cwd=workdir)
    if r.returncode != 0:
        sys.exit("ABORT: verify_design.py failed. Not spending credits on a design "
                 "that cannot reproduce its own reference values.")


def cmd_verify(a):
    assert_prereg()
    require_verify()
    print("\n[ok] design verified. 0 credits spent.")


def cmd_connect(a):
    assert_prereg()
    be = connect_checked(a.qpu, reason="the connection check")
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
        print("\nVERDICT: HOLD_G0 — no chain passed W0(k=3) >= 0.70. "
              "Sweep NOT submitted, 0 sweep credits spent.")
        sys.exit(2)

    dec = rec["protocol_decision"]
    proto, detail = dec["protocol"], dec.get("detail", {})
    n_circ = m.PROTOCOLS[proto]["n_circuits"]
    print(f"\n[g0] PASSED on chain {chain}")
    print(f"[g0] DECISION RULE -> {proto}  ({dec['reason']})")
    if "w0_k12" in detail:
        print(f"[g0]   measured W0(k=3)={detail['w0_k3']:.3f}  "
              f"W0(k=12)={detail['w0_k12']:.3f}  "
              f"threshold={detail['threshold']}")
    print(f"\n[g0] next, after you have read the cost ({n_circ} circuits x "
          f"{m.SHOTS} shots):")
    print(f"       python3 run_lmd_willow.py --prereg {proto} sweep "
          f"--chain {','.join(map(str, chain))} --i-accept-credit-spend")


def cmd_sweep(a):
    assert_prereg()
    require_verify()
    chain = [int(x) for x in a.chain.split(",")]
    if len(chain) != m.N_CHAIN:
        sys.exit(f"ABORT: need {m.N_CHAIN} qubits, got {len(chain)}")

    expected = m.PROTOCOLS[m.ACTIVE_PROTOCOL]["n_circuits"]
    specs = m.build_circuit_specs()
    if len(specs) != expected:
        sys.exit(f"ABORT: manifest is {len(specs)} circuits, expected {expected} "
                 f"under {m.ACTIVE_PROTOCOL}")
    sha = m.manifest_sha256(specs, chain)
    m.check_double_submit(".", sha)

    n_jobs = -(-len(specs) // m.MAX_CIRCUITS_PER_JOB)
    print(f"\n[credit] ABOUT TO SPEND: {len(specs)} circuits x {m.SHOTS} shots "
          f"= {len(specs) * m.SHOTS:,} shots, in {n_jobs} jobs, on chain {chain}.")
    if not a.i_accept_credit_spend:
        sys.exit("[credit] refusing without --i-accept-credit-spend")

    be = connect_checked(a.qpu, reason="the sweep")
    from qiskit import transpile
    circuits = [transpile(m.build_qiskit_circuit(s), be, initial_layout=chain)
                for s in specs]
    jobs, job_ids = m.submit_batched(be, circuits)
    m.record_submission(".", sha, job_ids, chain,
                        {"qpu": a.qpu, "protocol": m.ACTIVE_PROTOCOL,
                         "prereg_sha": m.PROTOCOLS[m.ACTIVE_PROTOCOL]["sha"]})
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
    rep["prereg_sha"] = m.PROTOCOLS[m.ACTIVE_PROTOCOL]["sha"]
    rep["protocol"] = m.ACTIVE_PROTOCOL
    m.write_signed_report(rep, counts)


def cmd_fetch(a):
    """Re-fetch a completed run by job id — recovers lost raw counts."""
    assert_prereg()
    be = connect_checked(a.qpu, reason="the free re-fetch")
    specs = m.build_circuit_specs()
    counts, i = {}, 0
    for jid in a.jobs.split(","):
        res = be.retrieve_job(jid.strip()).result()
        for n in range(len(res.results)):
            counts[specs[i].name] = res.get_counts(n)
            i += 1
        print(f"[fetch] {jid.strip()} -> {len(res.results)} circuits")
    rep = m.analyze_counts(counts)
    rep["job_ids"] = [j.strip() for j in a.jobs.split(",")]
    rep["prereg_sha"] = m.PROTOCOLS[m.ACTIVE_PROTOCOL]["sha"]
    rep["protocol"] = m.ACTIVE_PROTOCOL
    rep["note"] = "re-fetched from IQM by job id"

    if set(rep["job_ids"]) == set(m.RUN1_RECORDED["job_ids"]):
        ok, checks = m.check_run1_attribution(rep, counts)
        rep["run1_attribution_ok"] = ok
        rep["run1_attribution_checks"] = [
            {"name": n, "recorded": e, "rederived": gv, "match": h}
            for n, e, gv, h in checks]
        if not ok:
            rep["verdict"] = "HOLD"
            rep["reason"] = ("re-fetched shot data is genuine but circuit "
                             "attribution does not match run #1; per-circuit "
                             "re-analysis is not trustworthy")
    m.write_signed_report(rep, counts, prefix="lmd_willow_iqm_refetch")


def main():
    # Global flags are attached to BOTH the top-level parser and every
    # subparser, with default=SUPPRESS on the copies so a value given before the
    # subcommand is not overwritten by the subparser's default. Without this,
    # `g0 --i-accept-credit-spend` is rejected outright -- which is exactly the
    # kind of trap you hit at a terminal with a live token already typed.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--qpu", default=argparse.SUPPRESS)
    common.add_argument("--prereg", choices=sorted(m.PROTOCOLS),
                        default=argparse.SUPPRESS,
                        help="frozen protocol. DEFAULT v2 (K_MAX=12, 185 circuits): "
                             "n_valid=4 is already a usable fork test. v3 "
                             "(K_MAX=16, 245 circuits) must be EARNED by the G0 "
                             "depth probe — `g0` prints the decision.")
    common.add_argument("--i-accept-credit-spend", action="store_true",
                        dest="i_accept_credit_spend", default=argparse.SUPPRESS)

    p = argparse.ArgumentParser(
        prog="run_lmd_willow.py", parents=[common], description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    # NOTE: do NOT use p.set_defaults() for these. parents=[common] shares the
    # SAME action objects with every subparser, and set_defaults() mutates
    # action.default in place -- flipping SUPPRESS to "v2" on the subparsers too,
    # so `--prereg v3 sweep` would silently run v2. Defaults are resolved after
    # parsing instead, where nothing is shared.
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("verify", parents=[common],
                   help="0 credits, no network").set_defaults(func=cmd_verify)
    sub.add_parser("connect", parents=[common],
                   help="0 credits, read-only").set_defaults(func=cmd_connect)
    sub.add_parser("metrics", parents=[common],
                   help="0 credits, read-only").set_defaults(func=cmd_metrics)

    g = sub.add_parser("g0", parents=[common],
                       help="<=8 circuits; health gate + protocol decision")
    g.add_argument("--candidates", type=int, default=2)
    g.set_defaults(func=cmd_g0)

    # `submit` is accepted as an alias: it is the word the protocol notes use.
    sw = sub.add_parser("sweep", parents=[common], aliases=["submit"],
                        help="the full manifest; spends credits")
    sw.add_argument("--chain", required=True)
    sw.set_defaults(func=cmd_sweep)

    f = sub.add_parser("fetch", parents=[common],
                       help="re-fetch a completed run by job id; 0 credits")
    f.add_argument("--jobs", required=True)
    f.set_defaults(func=cmd_fetch)

    a = p.parse_args()
    # With default=SUPPRESS everywhere, an absent flag leaves no attribute at
    # all, so whichever position it was given in is the one that survives.
    a.prereg = getattr(a, "prereg", None) or "v2"
    a.qpu = getattr(a, "qpu", None) or m.QPU
    a.i_accept_credit_spend = getattr(a, "i_accept_credit_spend", False)
    m.set_protocol(a.prereg)
    a.func(a)


if __name__ == "__main__":
    main()
