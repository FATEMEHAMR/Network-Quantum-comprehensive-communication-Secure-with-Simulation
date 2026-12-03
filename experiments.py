"""
Reproducible experiments and plots (saved in results/).

  1. qber_vs_noise.png     : measured vs theoretical QBER, with and without Eve
  2. key_length_vs_noise.png: final secure key length vs channel noise
  3. qec_logical_error.png : 3-qubit bit-flip code vs unencoded qubit

Run:  python experiments.py
"""

from __future__ import annotations

import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from bb84_protocol import QBER_THRESHOLD, BB84Config, run_bb84  # noqa: E402
from channel import expected_qber  # noqa: E402
from qec_repetition_code import logical_error_rate, theoretical_logical_error  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
NOISE = [0.0, 0.04, 0.08, 0.12, 0.16, 0.20, 0.24]


def qber_and_key_length(num_qubits: int = 20000, seed: int = 0):
    rows = []
    for eve in (0.0, 1.0):
        for p in NOISE:
            r = run_bb84(BB84Config(num_qubits=num_qubits, depolarizing_p=p,
                                    eve_fraction=eve, seed=seed))
            rows.append((eve, p, r.observed_qber, expected_qber(p, eve), r.final_length,
                         r.aborted))
            status = "ABORT" if r.aborted else f"key={r.final_length}"
            print(f"Eve={eve:.0%}  p={p:.2f}  QBER={r.observed_qber:.4f} "
                  f"(theory {expected_qber(p, eve):.4f})  {status}")
    return rows


def plot_qber(rows) -> None:
    plt.figure(figsize=(7, 4.5))
    for eve, label, marker in ((0.0, "No Eve", "o"), (1.0, "Intercept-resend Eve", "s")):
        sel = [r for r in rows if r[0] == eve]
        ps = [r[1] for r in sel]
        plt.plot(ps, [r[2] for r in sel], marker, label=f"{label} (simulated)")
        plt.plot(ps, [r[3] for r in sel], "--", label=f"{label} (theory)")
    plt.axhline(QBER_THRESHOLD, color="red", lw=1, label="11% abort threshold")
    plt.xlabel("Depolarizing parameter p")
    plt.ylabel("QBER on the sifted key")
    plt.title("BB84: QBER vs channel noise")
    plt.grid(alpha=0.3)
    plt.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT, "qber_vs_noise.png"), dpi=150)
    plt.close()


def plot_key_length(rows, num_qubits: int) -> None:
    sel = [r for r in rows if r[0] == 0.0]
    plt.figure(figsize=(7, 4.5))
    plt.plot([r[1] for r in sel], [r[4] for r in sel], "o-")
    plt.xlabel("Depolarizing parameter p")
    plt.ylabel("Final secure key length (bits)")
    plt.title(f"BB84 without Eve: secure key from {num_qubits} qubits")
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT, "key_length_vs_noise.png"), dpi=150)
    plt.close()


def plot_qec() -> None:
    ps = np.linspace(0.0, 0.5, 11)
    enc = [logical_error_rate(p, shots=3000, seed=1) for p in ps]
    raw = [logical_error_rate(p, shots=3000, encoded=False, seed=1) for p in ps]
    plt.figure(figsize=(7, 4.5))
    plt.plot(ps, raw, "o", label="Unencoded qubit (simulated)")
    plt.plot(ps, ps, "--", label="Unencoded (theory: p)")
    plt.plot(ps, enc, "s", label="3-qubit bit-flip code (simulated)")
    plt.plot(ps, [theoretical_logical_error(p) for p in ps], "--",
             label="Code (theory: 3p^2 - 2p^3)")
    plt.xlabel("Physical bit-flip probability p")
    plt.ylabel("Logical error rate")
    plt.title("3-qubit repetition code (bit-flip errors only)")
    plt.grid(alpha=0.3)
    plt.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT, "qec_logical_error.png"), dpi=150)
    plt.close()


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    n = 20000
    data = qber_and_key_length(n)
    plot_qber(data)
    plot_key_length(data, n)
    plot_qec()
    print(f"\nPlots saved in {OUT}")
