"""
3-qubit bit-flip (repetition) code, simulated on real qubits.

    encode:  |psi> = a|0> + b|1>  ->  a|000> + b|111>   (two CNOTs)
    channel: each of the 3 qubits gets an X (bit-flip) error with probability p
    decode:  CNOT(0,1), CNOT(0,2) compute the syndrome into qubits 1 and 2,
             then a Toffoli CCX(1,2 -> 0) flips qubit 0 when both say "error",
             i.e. majority vote done coherently.

The logical qubit fails only if 2 or 3 physical qubits flip:
    P_logical = 3p^2 - 2p^3, which is smaller than p when p < 1/2.

Important limitations (and why this module is separate from BB84):
  * The code only corrects bit flips (X errors), not phase flips (Z errors).
    A depolarizing channel causes both, so a real quantum memory needs a code
    like Shor's 9-qubit code or a surface code.
  * BB84 does NOT use quantum error correction on the channel. Errors in QKD
    are corrected classically after measurement (Cascade, in reconciliation.py),
    and the leaked parity bits are paid for in privacy amplification.
"""

from __future__ import annotations

from qiskit import QuantumCircuit
from qiskit_aer import AerSimulator
from qiskit_aer.noise import pauli_error


def _bit_flip(p: float):
    return pauli_error([("X", p), ("I", 1 - p)]).to_instruction()


def encoded_circuit(logical_bit: int, p: float) -> QuantumCircuit:
    qc = QuantumCircuit(3, 1)
    if logical_bit:
        qc.x(0)
    qc.cx(0, 1)
    qc.cx(0, 2)
    if p > 0:
        for q in range(3):
            qc.append(_bit_flip(p), [q])
    qc.cx(0, 1)
    qc.cx(0, 2)
    qc.ccx(1, 2, 0)
    qc.measure(0, 0)
    return qc


def unencoded_circuit(logical_bit: int, p: float) -> QuantumCircuit:
    qc = QuantumCircuit(1, 1)
    if logical_bit:
        qc.x(0)
    if p > 0:
        qc.append(_bit_flip(p), [0])
    qc.measure(0, 0)
    return qc


def logical_error_rate(p: float, shots: int = 4000, encoded: bool = True,
                       seed: int | None = None) -> float:
    """Estimate the probability that the decoded bit is wrong (logical bit = 0 and 1)."""
    backend = AerSimulator(seed_simulator=seed)
    errors = 0
    for bit in (0, 1):
        qc = encoded_circuit(bit, p) if encoded else unencoded_circuit(bit, p)
        counts = backend.run(qc, shots=shots).result().get_counts()
        errors += counts.get(str(1 - bit), 0)
    return errors / (2 * shots)


def theoretical_logical_error(p: float) -> float:
    return 3 * p**2 - 2 * p**3


def apply_repetition_code_classical(bits: str) -> str:
    """
    Classical majority decoding of a bit string that was sent with each bit
    repeated 3 times (len(bits) must be a multiple of 3). Kept only as a
    simple classical illustration; it is not quantum error correction.
    """
    if len(bits) % 3:
        raise ValueError("length must be a multiple of 3")
    out = []
    for i in range(0, len(bits), 3):
        out.append("1" if bits[i:i + 3].count("1") >= 2 else "0")
    return "".join(out)


if __name__ == "__main__":
    for p in (0.01, 0.05, 0.1, 0.2, 0.3):
        enc = logical_error_rate(p, seed=7)
        raw = logical_error_rate(p, encoded=False, seed=7)
        print(f"p={p:.2f}  unencoded={raw:.4f}  encoded={enc:.4f}  "
              f"theory={theoretical_logical_error(p):.4f}")
