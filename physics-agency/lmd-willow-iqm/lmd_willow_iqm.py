"""LMD Willow-IQM hardware test — frozen engine (reconstruction v2).

Tests one equation on superconducting hardware:

    d(i,j)^2 = kappa * tau_rt(i,j)

Pin two probe sites so they cannot move. Sweep only the information coupling J.
If space is a fixed container, the arrival time of an excitation is unaffected
by J and the reconstructed distance is flat. If the operational geometry is set
by information latency, the same pinned pair contracts as d ~ J^(-1/2).

The simulation side of this question is settled and uninteresting: on a discrete
graph the -1/2 exponent is an algebraic identity (see ../lmd/RED_TEAM.md). Only
hardware can falsify it, which is what this module submits.

PROVENANCE. The v1 engine was lost with the container that produced run #1; its
pre-registration text is unrecoverable (see PRE_LAB_WILLOW_IQM_v2.md). This file
is a reconstruction from the recorded design. It is validated by reproducing v1's
four published reference values to four significant figures -- see
verify_design.py -- but it is NOT the byte-identical v1 code.

Physics conventions, frozen:
    H      = J * sum_bonds (XX + YY)/2        excitation-conserving XY
    theta  = 2*J*dt,  dt = 0.5   =>  J = theta
    bond   = exp(-i*phi*(XX+YY)/2),  phi = theta/4
    step   = ascending half sweep then descending half sweep  (symmetric Strang)
             so each bond accumulates theta/2 per step, = exp(-i*J*dt*(XX+YY)/2)
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from dataclasses import dataclass, field

import numpy as np

# ----------------------------------------------------------------- FROZEN SPEC
THETAS = np.geomspace(0.22, 0.55, 5)

# ---- protocol registry -------------------------------------------------------
# Each pre-registration is frozen under its own SHA-256 and stays independently
# runnable. v3 does NOT supersede v2's data: v2 remains the citation for any run
# executed under it, and `set_protocol("v2")` reproduces that run exactly.
#
#   v1  295eb8c3...  text LOST, citation only for run #1 (not runnable)
#   v2  b29799f4...  K_MAX=12, 185 circuits
#   v3  (see below)  K_MAX=16, 245 circuits -- resolves theta=0.22
PROTOCOLS = {
    "v2": {"k_max": 12, "n_circuits": 185,
           "prereg": "PRE_LAB_WILLOW_IQM_v2.md",
           "sha": "b29799f42ac868e4a5536805fd5b4ffea5653cfe15d92de75f35f2d3302a8498"},
    "v3": {"k_max": 16, "n_circuits": 245,
           "prereg": "PRE_LAB_WILLOW_IQM_v3.md",
           "sha": "398d2b405130efbb9707fa913841e99979241af77dba1813a19d9480289b001b"},
}
# DEFAULT IS v2. v3 is an upgrade that must be EARNED by measurement, not assumed:
# see DEPTH_UPGRADE_W0_K12_MIN and g0_chain_gate.decide_protocol(). n_valid=4 under
# v2 is already a usable fork test (-0.5 vs 0 is a ~15 sigma separation), so paying
# +32% for tails that may censor requires evidence that the chain can hold the depth.
ACTIVE_PROTOCOL = "v2"

K_MAX = PROTOCOLS[ACTIVE_PROTOCOL]["k_max"]
K_VALUES = list(range(1, K_MAX + 1))


def set_protocol(version):
    """Select a frozen protocol. Mutates the module-level frozen constants.

    This is the ONLY sanctioned way K_MAX changes. Every protocol is pinned to a
    pre-registration hash that run_lmd_willow.py verifies before any paid action,
    so switching protocols cannot silently alter a run's provenance.
    """
    global ACTIVE_PROTOCOL, K_MAX, K_VALUES
    if version not in PROTOCOLS:
        raise ValueError(f"unknown protocol {version!r}; have {sorted(PROTOCOLS)}")
    ACTIVE_PROTOCOL = version
    K_MAX = PROTOCOLS[version]["k_max"]
    K_VALUES = list(range(1, K_MAX + 1))
    return PROTOCOLS[version]

P_TH = 0.30                 # postselected weight-1 arrival threshold
SHOTS = 1000
N_CHAIN = 5
DT = 0.5
LEG_PRIMARY = (0, 2)
LEG_L1 = (0, 4)
MAX_CIRCUITS_PER_JOB = 100  # IQM Resonance hard limit
QPU = "garnet"

# Gate thresholds — frozen, never edited post hoc.
G1_TROTTER_MAX = 0.05
G4_R2_MIN, G4_N_MIN = 0.99, 4
G5_FLOOR_MARGIN_MIN, G5_W1_SURV_MIN = 0.08, 0.50
G6_R_MIN = 0.90
G0_W0_K3_MIN = 0.70         # chain-health probe, upstream of the sweep

# Exact-sim reference, recomputed by verify_design.py (not trusted from text).
PRED_KSTAR = [11.93, 9.506, 7.574, 6.029, 4.814]
PRED_SLOPE = -0.4956
PRED_L1_RATIO = 1.72

GUARD_FILE = "last_job_garnet.json"


def is_no_credit_error(exc):
    """True for an IQM refusal to run billable work (no credits / quota).

    Observed live: ForbiddenError "Account does not have any credits to run PAYG
    jobs". This is a commercial stop, not a hardware verdict, and must never be
    recorded as HOLD_G0 -- that would claim the chains were measured and failed,
    when in fact nothing was measured at all.
    """
    t = f"{type(exc).__name__}: {exc}".lower()
    return any(k in t for k in ("credit", "payg", "quota", "forbidden",
                                "payment", "billing"))

# Upgrade rule, measured not predicted. The decisive quantity is the SIGNAL's
# weight-1 survival at v2's full depth (k=12, 192 CZ), measured directly by one
# extra probe circuit.
#
# It replaced a vacuum W0(k=12) proxy, which was systematically optimistic: T1
# relaxes |1> -> |0>, the direction that PROTECTS |00000>, so vacuum is blind to
# the relaxation of a prepared excitation. At ~48 sequential CZ on the
# excitation's worldline, a chain at W0(k=12)=0.50 implies signal survival nearer
# 0.39-0.48 depending on T1 -- and the shortfall shows up as CENSORING at large k
# (theta=0.22 arrives at k~11.93 and simply never crosses), not as a G5 failure,
# because G5's survival term is a max over k and reads the shallowest circuit.
# So the vacuum proxy could "earn" v3 and still deliver only the n=4 result v2
# would have given, at +32% cost. Measure the thing that governs censoring.
DEPTH_UPGRADE_W1SURV_K12_MIN = 0.50

# Vacuum survival at the same depth is still RECORDED for diagnostics, and the
# vacuum-vs-signal gap is itself informative, but it no longer decides anything.
DEPTH_UPGRADE_W0_K12_MIN = 0.50  # recorded only; not decisive

# Run #1, as recorded in the handoff. Used to verify that a re-fetch attributes
# circuits to the right slots -- v1's circuit ORDER was never recorded, so matching
# shot data can still be mis-assigned by a reconstructed manifest.
RUN1_RECORDED = {
    "job_ids": ["01a2cdc0-7d0b-7267-92ba-74c678879678",
                "01a2cdc0-9163-720a-9982-86425a2b231f"],
    "chain": [0, 1, 3, 4, 5],
    "n_valid": 0,
    "g6_r": 0.8025,
    "vacuum_w0": {0: 1.000, 1: 0.453, 2: 0.112, 3: 0.034},
    "w1_surv_range": (0.106, 0.156),
    "report_sha": "9659c497c13fc095d8f3770b77e586a705a7e79036f174c979e749dc622662fa",
}


def check_run1_attribution(report, counts_by_name, tol_r=0.05, tol_w0=0.05):
    """Deterministic attribution check for a re-fetched run #1.

    The shot data from IQM is genuine, but v1's circuit ordering was never
    recorded. If v2's reconstructed manifest orders circuits differently, every
    count lands in the wrong slot and the re-analysis is silently wrong. This
    compares the re-derived figures against what run #1 actually reported and
    refuses to call it a match on a disagreement.
    """
    checks, ok = [], True

    g6 = report["gates"]["G6_calib"]["value"]
    hit = (g6 == g6) and abs(g6 - RUN1_RECORDED["g6_r"]) <= tol_r
    checks.append(("G6 r", RUN1_RECORDED["g6_r"], g6, hit))
    ok &= hit

    nv = report["n_valid"]
    hit = nv == RUN1_RECORDED["n_valid"]
    checks.append(("n_valid", RUN1_RECORDED["n_valid"], nv, hit))
    ok &= hit

    # vacuum W0 collapse at the slowest-coupling arm, k = 1..3
    for k, expect in sorted(RUN1_RECORDED["vacuum_w0"].items()):
        if k == 0:
            continue
        got = float("nan")
        for ti in range(len(THETAS)):
            c = counts_by_name.get(f"vacuum_t{ti}_k{k}")
            if c is not None:
                got = 1.0 - vacuum_leak(c)
                break
        hit = (got == got) and abs(got - expect) <= tol_w0
        checks.append((f"vacuum W0(k={k})", expect, got, hit))
        ok &= hit

    print("\n=== run #1 attribution check ===")
    for name, expect, got, hit in checks:
        g = "nan" if got != got else f"{got:.4f}"
        print(f"  [{'OK  ' if hit else 'MISS'}] {name:>16}: recorded {expect} vs re-derived {g}")
    if ok:
        print("  ATTRIBUTION CONSISTENT — the reconstructed manifest orders these "
              "circuits as v1 did.")
    else:
        print("  ATTRIBUTION MISMATCH — shot data is genuine but circuit ordering "
              "differs from v1.\n  Do NOT trust the per-circuit re-analysis; archive "
              "the raw counts only.")
    return ok, checks

# --------------------------------------------------------------- EXACT SIMULATOR
_X = np.array([[0, 1], [1, 0]], dtype=complex)
_Y = np.array([[0, -1j], [1j, 0]], dtype=complex)
_XXYY = np.kron(_X, _X) + np.kron(_Y, _Y)


def xy_bond_matrix(phi: float) -> np.ndarray:
    """exp(-i*phi*(XX+YY)/2) in closed form.

    (XX+YY)/2 = |01><10| + |10><01|, zero on |00> and |11>, so the exponential is
    the identity outside the single-excitation subspace and a rotation inside it.
    Excitation number is therefore exactly conserved -- the property the whole
    postselection scheme relies on.
    """
    c, s = np.cos(phi), -1j * np.sin(phi)
    return np.array([[1, 0, 0, 0],
                     [0, c, s, 0],
                     [0, s, c, 0],
                     [0, 0, 0, 1]], dtype=complex)


def _apply_bond(psi, q, U, n=N_CHAIN):
    psi = psi.reshape([2] * n)
    psi = np.moveaxis(psi, [q, q + 1], [0, 1]).reshape(4, -1)
    psi = (U @ psi).reshape([2, 2] + [2] * (n - 2))
    return np.moveaxis(psi, [0, 1], [q, q + 1]).reshape(-1)


def strang_step_exact(psi, theta, bonds=None, n=N_CHAIN):
    """One symmetric Trotter step: ascending half sweep, then descending."""
    U = xy_bond_matrix(theta / 4.0)
    bonds = list(range(n - 1)) if bonds is None else list(bonds)
    for q in bonds:
        psi = _apply_bond(psi, q, U, n)
    for q in reversed(bonds):
        psi = _apply_bond(psi, q, U, n)
    return psi


def _excite(site, n=N_CHAIN):
    psi = np.zeros(2 ** n, dtype=complex)
    idx = [0] * n
    idx[site] = 1
    psi[int("".join(map(str, idx)), 2)] = 1.0
    return psi


def exact_population(theta, k, site, bonds=None, n=N_CHAIN):
    """Ideal weight-1 population at `site` after k Trotter steps."""
    psi = _excite(0, n)
    for _ in range(k):
        psi = strang_step_exact(psi, theta, bonds, n)
    probs = np.abs(psi.reshape([2] * n)) ** 2
    idx = [0] * n
    idx[site] = 1
    return float(probs[tuple(idx)])


def exact_kstar(theta, site, k_max=K_MAX, p_th=P_TH):
    """First upward crossing of p_th, linearly interpolated in k. None if censored."""
    ks, ps = [0], [exact_population(theta, 0, site)]
    for k in range(1, k_max + 1):
        ks.append(k)
        ps.append(exact_population(theta, k, site))
    for i in range(1, len(ps)):
        if ps[i] >= p_th > ps[i - 1]:
            return ks[i - 1] + (p_th - ps[i - 1]) / (ps[i] - ps[i - 1])
    return None


def exact_continuous_population(theta, k, site, n=N_CHAIN):
    """Un-Trotterized reference, for the G1 Trotter-error gate."""
    from scipy.linalg import expm
    H = np.zeros((2 ** n, 2 ** n), dtype=complex)
    for q in range(n - 1):
        left = np.eye(2 ** q, dtype=complex)
        right = np.eye(2 ** (n - q - 2), dtype=complex)
        H += np.kron(np.kron(left, _XXYY / 2.0), right)
    J = theta  # theta = 2*J*dt with dt=0.5
    psi = expm(-1j * H * J * (k * DT)) @ _excite(0, n)
    probs = np.abs(psi.reshape([2] * n)) ** 2
    idx = [0] * n
    idx[site] = 1
    return float(probs[tuple(idx)])


# ------------------------------------------------------------ CIRCUIT BUILDING
@dataclass
class CircuitSpec:
    """One submitted circuit, tagged so results can never be mis-attributed."""
    arm: str            # "signal" | "vacuum" | "calib" | "spam"
    theta_idx: int
    k: int
    name: str = ""

    def __post_init__(self):
        if not self.name:
            self.name = f"{self.arm}_t{self.theta_idx}_k{self.k}"


def build_circuit_specs():
    """The frozen 185-circuit manifest.

    Per theta (37): 12 signal + 12 vacuum + 12 single-bond calibration + 1 SPAM
    reference at zero depth. Five thetas => 185.

    RECONSTRUCTED. v1's exact decomposition was not recorded in the handoff; this
    is the reading that reproduces the stated total of 185. Both legs (0,2) and
    (0,4) are read from the *same* signal shots, since the XY evolution conserves
    excitation number and all five qubits are measured. Declared in
    PRE_LAB_WILLOW_IQM_v2.md as a known possible divergence from v1.
    """
    specs = []
    for ti in range(len(THETAS)):
        for k in K_VALUES:
            specs.append(CircuitSpec("signal", ti, k))
        for k in K_VALUES:
            specs.append(CircuitSpec("vacuum", ti, k))
        for k in K_VALUES:
            specs.append(CircuitSpec("calib", ti, k))
        specs.append(CircuitSpec("spam", ti, 0))
    return specs


def build_qiskit_circuit(spec: CircuitSpec, n=N_CHAIN):
    """Translate one spec into a Qiskit circuit on logical qubits 0..n-1."""
    from qiskit import QuantumCircuit
    from qiskit.circuit.library import XXPlusYYGate

    theta = float(THETAS[spec.theta_idx])
    phi = theta / 4.0
    qc = QuantumCircuit(n, n, name=spec.name)

    # Qiskit's XXPlusYYGate(t) == exp(-i*(t/2)*(XX+YY)/2), so t = 2*phi.
    def bond(a, b):
        qc.append(XXPlusYYGate(2.0 * phi), [a, b])

    if spec.arm != "vacuum":
        qc.x(0)                       # one excitation at the source site
    if spec.arm == "spam":
        qc.measure(range(n), range(n))
        return qc

    bonds = [0] if spec.arm == "calib" else list(range(n - 1))
    for _ in range(spec.k):
        for q in bonds:
            bond(q, q + 1)
        for q in reversed(bonds):
            bond(q, q + 1)

    qc.measure(range(n), range(n))
    return qc


# ------------------------------------------------------------- COUNTS ANALYSIS
def _bit_at(bitstring, site, n=N_CHAIN):
    """Qiskit returns little-endian strings: rightmost char is clbit 0."""
    return bitstring[::-1][site]


def weight1_populations(counts, n=N_CHAIN):
    """Postselect onto the weight-1 sector; return per-site populations + survival."""
    total = sum(counts.values())
    if total == 0:
        return {s: float("nan") for s in range(n)}, 0.0
    w1 = {s: 0 for s in range(n)}
    w1_total = 0
    for bits, c in counts.items():
        b = bits.replace(" ", "")
        if b.count("1") == 1:
            site = b[::-1].index("1")
            w1[site] += c
            w1_total += c
    surv = w1_total / total
    pops = {s: (w1[s] / w1_total if w1_total else float("nan")) for s in range(n)}
    return pops, surv


def vacuum_leak(counts):
    """Fraction of shots NOT in |00000> — the noise floor of the vacuum arm."""
    total = sum(counts.values())
    if total == 0:
        return float("nan")
    zero = sum(c for b, c in counts.items() if set(b.replace(" ", "")) == {"0"})
    return 1.0 - zero / total


def interpolate_kstar(ks, ps, p_th=P_TH):
    """G3: tau = k*dt with linear interpolation at the first upward crossing."""
    order = np.argsort(ks)
    ks, ps = np.asarray(ks)[order], np.asarray(ps)[order]
    for i in range(1, len(ps)):
        if ps[i] >= p_th > ps[i - 1]:
            frac = (p_th - ps[i - 1]) / (ps[i] - ps[i - 1])
            return float(ks[i - 1] + frac * (ks[i] - ks[i - 1]))
    return None


# --------------------------------------------------------------- FROZEN GATES
def evaluate_gates(per_theta, w1_surv_by_theta, calib_points):
    """Apply G1-G6 exactly as frozen. Returns (gates, slope, r2, n_valid)."""
    gates = {}

    # G1 — Trotter error of the frozen step, vs continuous evolution.
    worst = 0.0
    for ti, th in enumerate(THETAS):
        for k in (1, K_MAX):
            a = exact_population(th, k, LEG_PRIMARY[1])
            b = exact_continuous_population(th, k, LEG_PRIMARY[1])
            worst = max(worst, abs(a - b))
    gates["G1_trotter"] = {"value": worst, "threshold": G1_TROTTER_MAX,
                           "pass": bool(worst <= G1_TROTTER_MAX)}

    # G2 — threshold definition is fixed; recorded, not fitted.
    gates["G2_p_th"] = {"value": P_TH, "pass": True}

    # G5 — signal must clear the vacuum floor AND the weight-1 sector must survive.
    margins = [v["floor_margin"] for v in per_theta.values() if v["floor_margin"] is not None]
    survs = [s for s in w1_surv_by_theta.values() if s is not None]
    g5_margin = max(margins) if margins else float("nan")
    g5_surv = max(survs) if survs else float("nan")
    gates["G5_floor"] = {
        "best_margin": g5_margin, "margin_threshold": G5_FLOOR_MARGIN_MIN,
        "best_w1_surv": g5_surv, "surv_threshold": G5_W1_SURV_MIN,
        "pass": bool(g5_margin >= G5_FLOOR_MARGIN_MIN and g5_surv >= G5_W1_SURV_MIN),
    }

    # G6 — single-bond calibration must track sin^2(theta/2) in log-log.
    r = float("nan")
    if len(calib_points) >= 3:
        x = np.log10([p[0] for p in calib_points])
        y = np.log10([max(p[1], 1e-12) for p in calib_points])
        if np.ptp(x) > 0 and np.ptp(y) > 0:
            r = float(np.corrcoef(x, y)[0, 1])
    gates["G6_calib"] = {"value": r, "threshold": G6_R_MIN,
                         "pass": bool(np.isfinite(r) and r > G6_R_MIN)}

    # G3/G4 — interpolated arrival, then the log-log contraction fit.
    pts = [(THETAS[ti], v["kstar"]) for ti, v in per_theta.items() if v["kstar"]]
    n_valid = len(pts)
    slope = r2 = float("nan")
    if n_valid >= 2:
        th = np.array([p[0] for p in pts])
        d = np.sqrt(np.array([p[1] for p in pts]) * DT)   # d ~ sqrt(tau)
        slope = float(np.polyfit(np.log10(th), np.log10(d), 1)[0])
        r2 = float(np.corrcoef(np.log10(th), np.log10(d))[0, 1] ** 2)
    gates["G3_interp"] = {"n_valid": n_valid, "pass": n_valid > 0}
    gates["G4_fit"] = {"slope": slope, "r2": r2, "n_valid": n_valid,
                       "r2_threshold": G4_R2_MIN, "n_threshold": G4_N_MIN,
                       "pass": bool(n_valid >= G4_N_MIN and np.isfinite(r2) and r2 >= G4_R2_MIN)}
    return gates, slope, r2, n_valid


def verdict_from(gates, slope, n_valid):
    """Frozen decision table. A noise-faked flat slope is never FIXED_CONTAINER."""
    g5, g6 = gates["G5_floor"]["pass"], gates["G6_calib"]["pass"]
    if not g5:
        return "HOLD_NOISE", "signal never cleared the vacuum floor / weight-1 sector collapsed"
    if not g6:
        return "HOLD", "single-bond calibration failed G6; hardware not behaving as modelled"
    if n_valid < G4_N_MIN:
        return "HOLD_CENSORED", f"only {n_valid} uncensored arrivals, need {G4_N_MIN}"
    if not gates["G4_fit"]["pass"]:
        return "HOLD", "fit quality below G4"
    if abs(slope + 0.5) <= 0.05:
        return "CONFIRM_CONTRACTION", f"slope {slope:.4f} consistent with -1/2 (LMD)"
    if abs(slope) <= 0.05:
        return "FIXED_CONTAINER", f"slope {slope:.4f} flat, with G5 and G6 both passing"
    return "INTERMEDIATE", f"slope {slope:.4f} between the two hypotheses"


# ------------------------------------------------------------------- BACKEND
def get_backend(qpu=QPU):
    """Connect to IQM Resonance. Requires IQM_TOKEN in the environment."""
    _clear_conflicting_iqm_env()
    from iqm.qiskit_iqm import IQMProvider
    url = os.environ.get("IQM_SERVER_URL", f"https://cocos.resonance.meetiqm.com/{qpu}")
    return IQMProvider(url).get_backend()


def _clear_conflicting_iqm_env():
    """iqm-client 37.1.1 errors if several auth env vars are set at once.

    It accepts exactly one auth source. IQM_TOKEN is the one we use, so any
    tokens-file or username/password leftovers must be removed or the client
    refuses to construct rather than falling back.
    """
    for var in ("IQM_TOKENS_FILE", "IQM_AUTH_SERVER_URL", "IQM_AUTH_USERNAME",
                "IQM_AUTH_PASSWORD"):
        os.environ.pop(var, None)


def qubit_name_to_index(backend):
    """Map IQM qubit names (QB1..QB20) to Qiskit indices.

    CRITICAL (Antigravity fix, do not regress). backend.architecture.qubits lists
    all 20 names including the offline QB4, but the Qiskit backend exposes only
    19 qubits. Using enumerate(arch.qubits) therefore shifts QB5 and everything
    above it by one, silently targeting the wrong physical qubits -- which is how
    run #1 landed on a degraded chain. The backend's own _qb_to_idx is the
    authority.
    """
    mapping = getattr(backend, "_qb_to_idx", None)
    if not mapping:
        raise RuntimeError("backend._qb_to_idx unavailable; refusing to guess the "
                           "qubit mapping (this is the run #1 failure mode)")
    return dict(mapping)


def fetch_metrics(backend):
    """Pull the live calibration set, keyed by Qiskit index.

    Prefers UNHERALDED readout (ssro.measure.constant.QBX.fidelity).
    """
    qb2idx = qubit_name_to_index(backend)
    # Live-verified on Garnet: get_quality_metric_set takes the calibration set
    # id. Fall back to the no-arg form rather than failing if a client version
    # does not accept it.
    cal_id = getattr(backend, "_calibration_set_id", None)
    if cal_id is None:
        try:
            cal_id = backend.client.get_dynamic_quantum_architecture().calibration_set_id
        except Exception:
            cal_id = None
    try:
        mset = (backend.client.get_quality_metric_set(calibration_set_id=cal_id)
                if cal_id is not None else backend.client.get_quality_metric_set())
    except TypeError:
        mset = backend.client.get_quality_metric_set()
    obs = getattr(mset, "observations", None) or mset["observations"]
    out = {"cz": {}, "prx": {}, "readout": {}, "t1": {}, "t2": {}, "raw_n": len(obs),
           "calibration_set_id": str(getattr(mset, "calibration_set_id", "unknown"))}
    for o in obs:
        field_ = getattr(o, "dut_field", None) or o.get("dut_field", "")
        value = getattr(o, "value", None) or o.get("value")
        if value is None:
            continue
        if ".irb.cz." in field_ or field_.endswith("irb.cz.fidelity"):
            out["cz"][_edge_key(field_, qb2idx)] = float(value)
        elif "rb.prx" in field_:
            out["prx"][_qb_of(field_, qb2idx)] = float(value)
        elif "ssro.measure.constant" in field_ and field_.endswith("fidelity"):
            out["readout"][_qb_of(field_, qb2idx)] = float(value)
        elif "t1_time" in field_:
            out["t1"][_qb_of(field_, qb2idx)] = float(value)
        elif "t2_time" in field_:
            out["t2"][_qb_of(field_, qb2idx)] = float(value)
    return out


def _qb_of(field_, qb2idx):
    for tok in field_.split("."):
        if tok in qb2idx:
            return qb2idx[tok]
    return None


def _edge_key(field_, qb2idx):
    idxs = [qb2idx[t] for t in field_.split(".") if t in qb2idx]
    return tuple(sorted(idxs)) if len(idxs) == 2 else None


# ------------------------------------------------------- SUBMISSION + GUARD
def _guard_path(workdir):
    return os.path.join(workdir, GUARD_FILE)


def check_double_submit(workdir, manifest_sha):
    """Refuse to resubmit an identical manifest. Credits are real money."""
    p = _guard_path(workdir)
    if not os.path.exists(p):
        return
    prev = json.load(open(p))
    if prev.get("manifest_sha") == manifest_sha:
        raise SystemExit(
            f"DOUBLE-SUBMIT GUARD: this exact 185-circuit manifest was already "
            f"submitted at {prev.get('submitted_at')} as jobs {prev.get('job_ids')}.\n"
            f"Fetch those instead, or delete {p} if you intend to pay again.")


def record_submission(workdir, manifest_sha, job_ids, chain, meta=None):
    json.dump({"manifest_sha": manifest_sha, "job_ids": job_ids, "chain": chain,
               "submitted_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "meta": meta or {}},
              open(_guard_path(workdir), "w"), indent=2)


def manifest_sha256(specs, chain):
    body = json.dumps({"chain": list(chain),
                       "specs": [(s.arm, s.theta_idx, s.k) for s in specs],
                       "thetas": [float(t) for t in THETAS],
                       "shots": SHOTS}, sort_keys=True)
    return hashlib.sha256(body.encode()).hexdigest()


def submit_batched(backend, circuits, shots=SHOTS, max_per_job=MAX_CIRCUITS_PER_JOB,
                   verbose=True):
    """Submit in <=100-circuit batches, failing fast on any terminal error."""
    jobs, job_ids = [], []
    for i in range(0, len(circuits), max_per_job):
        batch = circuits[i:i + max_per_job]
        job = backend.run(batch, shots=shots)
        jid = str(job.job_id())
        jobs.append(job)
        job_ids.append(jid)
        if verbose:
            print(f"[submit] batch {len(job_ids)}: {len(batch)} circuits -> {jid}", flush=True)
    return jobs, job_ids


def wait_and_collect(jobs, poll=5.0, timeout=1800, verbose=True):
    """Block until every job finishes; raise immediately on a terminal failure."""
    results, t0 = [], time.time()
    for n, job in enumerate(jobs, 1):
        while True:
            st = str(job.status())
            if st.upper() in ("DONE", "JOBSTATUS.DONE", "COMPLETED"):
                break
            if any(bad in st.upper() for bad in ("ERROR", "CANCELLED", "FAILED")):
                raise RuntimeError(f"job {job.job_id()} terminal state {st}")
            if time.time() - t0 > timeout:
                raise TimeoutError(f"job {job.job_id()} exceeded {timeout}s")
            time.sleep(poll)
        results.append(job.result())
        if verbose:
            print(f"[fetch] job {n}/{len(jobs)} complete", flush=True)
    return results


# ------------------------------------------------------------------ ANALYSIS
def analyze_counts(counts_by_name, verbose=True):
    """Turn raw counts into gates and a verdict. Same path for Aer and hardware.

    Conventions, frozen:
      signal population  = weight-1 postselected occupancy of the target site
      vacuum floor       = 1 - P(|00000>) at matched depth
      floor margin (G5)  = max_k (signal - vacuum leak)
      calibration (G6)   = single-bond occupancy at k=1, compared to sin^2(theta/2)
    """
    per_theta, w1_surv_by_theta, calib_points = {}, {}, []
    l1_ratios = []

    for ti, theta in enumerate(THETAS):
        ks, ps2, ps4, survs, margins = [], [], [], [], []
        for k in K_VALUES:
            sig = counts_by_name.get(f"signal_t{ti}_k{k}")
            vac = counts_by_name.get(f"vacuum_t{ti}_k{k}")
            if sig is None:
                continue
            pops, surv = weight1_populations(sig)
            leak = vacuum_leak(vac) if vac is not None else float("nan")
            ks.append(k)
            ps2.append(pops[LEG_PRIMARY[1]])
            ps4.append(pops[LEG_L1[1]])
            survs.append(surv)
            if np.isfinite(leak):
                margins.append(pops[LEG_PRIMARY[1]] - leak)

        kstar = interpolate_kstar(ks, ps2) if ks else None
        kstar_l1 = interpolate_kstar(ks, ps4) if ks else None
        if kstar and kstar_l1:
            l1_ratios.append(kstar_l1 / kstar)

        per_theta[ti] = {
            "theta": float(theta), "k": ks, "p_site2": ps2, "p_site4": ps4,
            "kstar": kstar, "kstar_l1": kstar_l1,
            "floor_margin": (max(margins) if margins else None),
            "w1_surv_max": (max(survs) if survs else None),
        }
        w1_surv_by_theta[ti] = max(survs) if survs else None

        cal = counts_by_name.get(f"calib_t{ti}_k1")
        if cal is not None:
            cpops, _ = weight1_populations(cal)
            calib_points.append((float(theta), cpops[1]))

    gates, slope, r2, n_valid = evaluate_gates(per_theta, w1_surv_by_theta, calib_points)
    verdict, reason = verdict_from(gates, slope, n_valid)

    report = {
        "frozen": {"thetas": [float(t) for t in THETAS], "k_max": K_MAX, "p_th": P_TH,
                   "shots": SHOTS, "n_chain": N_CHAIN, "dt": DT},
        "reference": {"pred_kstar": PRED_KSTAR, "pred_slope": PRED_SLOPE,
                      "pred_l1_ratio": PRED_L1_RATIO},
        "per_theta": per_theta,
        "calib_points": calib_points,
        "l1_ratio_mean": (float(np.mean(l1_ratios)) if l1_ratios else None),
        "gates": gates,
        "slope": slope, "r2": r2, "n_valid": n_valid,
        "verdict": verdict, "reason": reason,
    }
    if verbose:
        print_report(report)
    return report


def print_report(rep):
    def fmt(v, spec=".4f"):
        return "n/a" if v is None else format(v, spec)

    print("\n=== LMD Willow-IQM — frozen gate evaluation ===")
    for ti, v in rep["per_theta"].items():
        ks = "censored" if v["kstar"] is None else format(v["kstar"], ".3f")
        print(f"  theta={v['theta']:.4f}  k*={ks:>9}  (ref {PRED_KSTAR[ti]:>6})"
              f"  margin={fmt(v['floor_margin']):>8}"
              f"  w1_surv={fmt(v['w1_surv_max'], '.3f'):>6}")
    for name, g in rep["gates"].items():
        mark = "PASS" if g.get("pass") else "FAIL"
        detail = {k: (round(x, 5) if isinstance(x, float) else x)
                  for k, x in g.items() if k != "pass"}
        print(f"  [{mark}] {name}: {detail}")
    print(f"  slope={rep['slope']:.4f}  R2={rep['r2']:.6f}  n_valid={rep['n_valid']}")
    l1 = rep["l1_ratio_mean"]
    print(f"  L1 ratio: {fmt(l1)}  (null {PRED_L1_RATIO})")
    print(f"  VERDICT: {rep['verdict']} — {rep['reason']}\n")


def write_signed_report(report, raw_counts, workdir=".", prefix="lmd_willow_iqm"):
    """Write raw counts and the report, each with its own SHA-256."""
    raw_path = os.path.join(workdir, f"{prefix}_raw.json")
    rep_path = os.path.join(workdir, f"{prefix}_report.json")
    raw_blob = json.dumps(raw_counts, sort_keys=True, indent=2, default=str)
    open(raw_path, "w").write(raw_blob)
    report = dict(report)
    report["raw_sha256"] = hashlib.sha256(raw_blob.encode()).hexdigest()
    rep_blob = json.dumps(report, sort_keys=True, indent=2, default=str)
    open(rep_path, "w").write(rep_blob)
    rep_sha = hashlib.sha256(rep_blob.encode()).hexdigest()
    print(f"[report] {rep_path}\n[report] report SHA-256 = {rep_sha}")
    print(f"[report] raw SHA-256    = {report['raw_sha256']}")
    return rep_sha
