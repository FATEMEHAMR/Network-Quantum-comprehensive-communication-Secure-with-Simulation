"""
BB84 quantum key distribution, end to end.

Steps
  1. Preparation:   Alice picks random bits and random bases (Z or X) and
                    encodes each bit in a qubit.
  2. Channel:       optional intercept-resend Eve, then depolarizing noise.
  3. Measurement:   Bob measures each qubit in a random basis.
  4. Sifting:       Alice and Bob publicly compare bases (not bits) and keep the
                    positions where the bases match (about half).
  5. Parameter estimation: they reveal a random sample of the sifted key,
                    compute the QBER on it and throw those bits away.
                    If QBER > threshold (11%), they ABORT.
  6. Reconciliation: simplified Cascade (reconciliation.py).
  7. Privacy amplification: Toeplitz hashing (privacy_amplification.py).

Assumption: the classical channel is authenticated (otherwise a
man-in-the-middle attack is possible). Authentication is not simulated here.

Performance note: qubits are independent, so we simulate them in chunks of
many qubits per circuit with Aer's stabilizer method (all gates and errors
here are Clifford/Pauli), which is much faster than one circuit per qubit.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from qiskit import QuantumCircuit
from qiskit_aer import AerSimulator

from channel import add_depolarizing_noise, add_intercept_resend, apply_basis_change
from privacy_amplification import amplify, final_key_length, qber_upper_bound
from reconciliation import reconcile

QBER_THRESHOLD = 0.11  # standard limit for BB84 with one-way post-processing


@dataclass
class BB84Config:
    num_qubits: int = 20000
    depolarizing_p: float = 0.0       # channel noise parameter
    eve_fraction: float = 0.0         # fraction of qubits Eve intercepts (0..1)
    sample_fraction: float = 0.2      # part of the sifted key sacrificed for QBER estimation
    qber_threshold: float = QBER_THRESHOLD
    eps_pe: float = 1e-3              # failure probability of the QBER estimate
    eps_pa: float = 1e-6              # privacy amplification security parameter
    cascade_passes: int = 4
    chunk_size: int = 1000
    seed: int | None = None


@dataclass
class BB84Result:
    sifted_length: int
    sample_size: int
    observed_qber: float
    qber_upper: float
    aborted: bool
    abort_reason: str = ""
    reconciled_length: int = 0
    leaked_bits: int = 0
    corrected_errors: int = 0
    reconciliation_ok: bool = False
    final_key_alice: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=int))
    final_key_bob: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=int))

    @property
    def final_length(self) -> int:
        return len(self.final_key_alice)

    @property
    def keys_match(self) -> bool:
        return self.final_length > 0 and np.array_equal(self.final_key_alice, self.final_key_bob)

    def summary(self) -> str:
        lines = [
            f"sifted bits          : {self.sifted_length}",
            f"sample used for QBER : {self.sample_size}",
            f"observed QBER        : {self.observed_qber:.4f}",
            f"QBER upper bound     : {self.qber_upper:.4f}",
        ]
        if self.aborted:
            lines.append(f"ABORTED              : {self.abort_reason}")
        else:
            lines += [
                f"bits corrected       : {self.corrected_errors}",
                f"parity bits leaked   : {self.leaked_bits}",
                f"final key length     : {self.final_length}",
                f"keys identical       : {self.keys_match}",
            ]
        return "\n".join(lines)


def _simulate_quantum_part(cfg: BB84Config, rng: np.random.Generator):
    """Run the quantum transmission. Returns Alice's bits/bases and Bob's bases/results."""
    n = cfg.num_qubits
    alice_bits = rng.integers(0, 2, n)
    alice_bases = rng.choice(["Z", "X"], n)
    bob_bases = rng.choice(["Z", "X"], n)
    eve_attacks = rng.random(n) < cfg.eve_fraction
    eve_bases = rng.choice(["Z", "X"], n)

    backend = AerSimulator(method="stabilizer", seed_simulator=int(rng.integers(0, 2**31)))
    bob_results = np.zeros(n, dtype=int)

    for start in range(0, n, cfg.chunk_size):
        stop = min(n, start + cfg.chunk_size)
        m = stop - start
        # classical bits: [0, m) = Bob's results, [m, 2m) = Eve's results
        qc = QuantumCircuit(m, 2 * m)
        for q in range(m):
            i = start + q
            # 1. Alice prepares |bit> in her basis
            if alice_bits[i] == 1:
                qc.x(q)
            apply_basis_change(qc, q, alice_bases[i])
            # 2. Channel: Eve (if attacking this qubit), then noise
            if eve_attacks[i]:
                add_intercept_resend(qc, q, eve_bases[i], m + q)
            add_depolarizing_noise(qc, q, cfg.depolarizing_p)
            # 3. Bob measures in his basis
            apply_basis_change(qc, q, bob_bases[i])
            qc.measure(q, q)

        counts = backend.run(qc, shots=1).result().get_counts()
        bitstring = next(iter(counts)).replace(" ", "")
        # Qiskit bit strings are little-endian: clbit 0 is the rightmost character
        bits = bitstring[::-1]
        bob_results[start:stop] = [int(bits[q]) for q in range(m)]

    return alice_bits, alice_bases, bob_bases, bob_results


def run_bb84(cfg: BB84Config | None = None, **overrides) -> BB84Result:
    cfg = cfg or BB84Config()
    for k, v in overrides.items():
        setattr(cfg, k, v)
    rng = np.random.default_rng(cfg.seed)

    alice_bits, alice_bases, bob_bases, bob_results = _simulate_quantum_part(cfg, rng)

    # 4. Sifting
    keep = alice_bases == bob_bases
    a_sift = alice_bits[keep]
    b_sift = bob_results[keep]
    n_sift = len(a_sift)

    # 5. Parameter estimation on a random public sample, which is then discarded
    k = int(round(cfg.sample_fraction * n_sift))
    sample_idx = rng.choice(n_sift, size=k, replace=False)
    mask = np.zeros(n_sift, dtype=bool)
    mask[sample_idx] = True
    observed = float(np.mean(a_sift[mask] != b_sift[mask])) if k > 0 else 0.0
    q_up = qber_upper_bound(observed, k, cfg.eps_pe)

    result = BB84Result(sifted_length=n_sift, sample_size=k,
                        observed_qber=observed, qber_upper=q_up, aborted=False)

    if observed > cfg.qber_threshold:
        result.aborted = True
        result.abort_reason = (f"QBER {observed:.3f} > threshold {cfg.qber_threshold:.2f}: "
                               "possible eavesdropping, key discarded")
        return result

    a_key = a_sift[~mask]
    b_key = b_sift[~mask]

    # 6. Information reconciliation (Cascade) + error verification
    rec = reconcile(a_key, b_key, qber=max(observed, 1e-3),
                    passes=cfg.cascade_passes, rng=rng)
    result.reconciled_length = len(a_key)
    result.leaked_bits = rec.leaked_bits
    result.corrected_errors = rec.corrected_errors
    result.reconciliation_ok = rec.success
    if not rec.success:
        result.aborted = True
        result.abort_reason = "error verification failed: keys still differ after Cascade"
        return result

    # 7. Privacy amplification
    length = final_key_length(len(a_key), q_up, rec.leaked_bits,
                              rec.verification_bits, cfg.eps_pa)
    if length == 0:
        result.aborted = True
        result.abort_reason = ("no secure key: after subtracting Eve's information and "
                               "leaked bits, the final key length is zero")
        return result

    result.final_key_alice, seed = amplify(a_key, length, rng)
    result.final_key_bob, _ = amplify(rec.bob_key, length, seed_bits=seed)
    return result


def bb84_key_exchange(num_bits: int = 20000, eavesdropper: bool = False,
                      depolarizing_p: float = 0.0, seed: int | None = None):
    """Backward-compatible helper: returns (final_key_string, observed_qber)."""
    res = run_bb84(BB84Config(num_qubits=num_bits, depolarizing_p=depolarizing_p,
                              eve_fraction=1.0 if eavesdropper else 0.0, seed=seed))
    key = "".join(map(str, res.final_key_alice))
    return key, res.observed_qber
