"""Zero-cost verification of the frozen design. No hardware, no token, no credits.

Run this before every submission. It proves, on this machine:
  1. the XY bond equals exp(-i*phi*(XX+YY)/2) to machine precision
  2. the Qiskit circuit agrees with the independent exact simulator
     (catches any XXPlusYYGate convention drift -- the silent killer)
  3. the four v1 reference values reproduce
  4. the vacuum arm is clean under ideal simulation
  5. the manifest is exactly 185 circuits
  6. the whole pipeline returns CONFIRM_CONTRACTION on noiseless data

Item 6 is the dress rehearsal: if the analysis cannot recover -1/2 from perfect
data, no hardware result from it would mean anything.
"""
import sys

import numpy as np

import lmd_willow_iqm as m

# Honour a protocol chosen by the caller: `python3 verify_design.py v2`
if len(sys.argv) > 1 and sys.argv[1] in m.PROTOCOLS:
    m.set_protocol(sys.argv[1])

FAIL = []


def check(name, ok, detail=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}{(' — ' + detail) if detail else ''}")
    if not ok:
        FAIL.append(name)


def aer_counts(qc, shots=m.SHOTS, seed=1234):
    from qiskit_aer import AerSimulator
    from qiskit import transpile
    sim = AerSimulator(seed_simulator=seed)
    return sim.run(transpile(qc, sim), shots=shots).result().get_counts()


print("=== 1. XY bond vs matrix exponential ===")
from scipy.linalg import expm
worst = max(np.abs(m.xy_bond_matrix(p) - expm(-1j * p * m._XXYY / 2)).max()
            for p in (0.055, 0.1375, 0.3))
check("xy_bond_matrix == expm(-i phi (XX+YY)/2)", worst < 1e-12, f"max dev {worst:.2e}")

print("\n=== 2. Qiskit circuit vs independent exact simulator ===")
from qiskit.quantum_info import Statevector
worst = 0.0
for ti in (0, 2, 4):
    for k in (1, 5, 12):
        spec = m.CircuitSpec("signal", ti, k)
        qc = m.build_qiskit_circuit(spec).remove_final_measurements(inplace=False)
        sv = np.asarray(Statevector(qc)).reshape([2] * m.N_CHAIN)
        for site in (2, 4):
            idx = [0] * m.N_CHAIN
            idx[site] = 1
            # Qiskit is little-endian: logical qubit q is axis (N-1-q)
            qp = float(np.abs(sv[tuple(reversed(idx))]) ** 2)
            ep = m.exact_population(float(m.THETAS[ti]), k, site)
            worst = max(worst, abs(qp - ep))
check("Qiskit XXPlusYYGate convention matches exact sim", worst < 1e-9,
      f"max dev {worst:.2e}")

print("\n=== 3. v1 reference values ===")
calib = np.sin(m.THETAS / 2) ** 2
check("calib sin^2(theta/2)",
      np.allclose(calib, [0.0121, 0.019, 0.0299, 0.0471, 0.0737], atol=5e-5),
      np.array2string(np.round(calib, 4)))

kk = [m.exact_kstar(float(t), m.LEG_PRIMARY[1]) for t in m.THETAS]
rel = max(abs(a - b) / b for a, b in zip(kk, m.PRED_KSTAR))
check("pred_kstar", rel < 1e-3, f"max rel dev {rel:.4%}")

d = np.sqrt(np.array(kk) * m.DT)
slope = float(np.polyfit(np.log10(m.THETAS), np.log10(d), 1)[0])
r2 = float(np.corrcoef(np.log10(m.THETAS), np.log10(d))[0, 1] ** 2)
check("pred_slope -0.4956", abs(slope - m.PRED_SLOPE) < 5e-4,
      f"slope {slope:.4f}, R2 {r2:.6f}")

ratios = []
for t in m.THETAS:
    a = m.exact_kstar(float(t), 2)
    b = m.exact_kstar(float(t), 4)
    if a and b:
        ratios.append(b / a)
check("L1 ratio null 1.72", ratios and abs(np.mean(ratios) - 1.72) < 0.02,
      f"mean {np.mean(ratios):.4f} over {len(ratios)} uncensored")

print("\n=== 4. ideal vacuum arm is clean ===")
vac = aer_counts(m.build_qiskit_circuit(m.CircuitSpec("vacuum", 4, m.K_MAX)))
check("vacuum k=12 gives {'00000': shots}", vac == {"0" * m.N_CHAIN: m.SHOTS}, str(vac))

print(f"\n=== 5. manifest (protocol {m.ACTIVE_PROTOCOL}, K_MAX={m.K_MAX}) ===")
specs = m.build_circuit_specs()
exp_n = m.PROTOCOLS[m.ACTIVE_PROTOCOL]["n_circuits"]
check(f"exactly {exp_n} circuits", len(specs) == exp_n, f"{len(specs)}")
K = m.K_MAX
check(f"arm counts {5*K}/{5*K}/{5*K}/5",
      [sum(s.arm == a for s in specs) for a in ("signal", "vacuum", "calib", "spam")]
      == [5 * K, 5 * K, 5 * K, 5])

print("\n=== 6. noiseless dress rehearsal through the real analysis path ===")
counts = {}
for s in specs:
    counts[s.name] = aer_counts(m.build_qiskit_circuit(s))
rep = m.analyze_counts(counts, verbose=True)
check("G1 Trotter", rep["gates"]["G1_trotter"]["pass"])
check("G5 floor", rep["gates"]["G5_floor"]["pass"])
check("G6 calib", rep["gates"]["G6_calib"]["pass"])
check("slope recovers -1/2", abs(rep["slope"] + 0.5) <= 0.05, f"{rep['slope']:.4f}")
check("verdict CONFIRM_CONTRACTION on perfect data",
      rep["verdict"] == "CONFIRM_CONTRACTION", rep["verdict"])

print("\n" + ("ALL CHECKS PASSED" if not FAIL else f"FAILURES: {FAIL}"))
sys.exit(1 if FAIL else 0)
