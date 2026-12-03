"""
Quantum channel model used by BB84.

The channel between Alice and Bob can contain:
  * depolarizing noise with parameter p: with probability p the qubit is
    replaced by the maximally mixed state, so a correctly-measured bit is
    flipped with probability p/2;
  * an intercept-resend eavesdropper (Eve) who attacks a fraction of the qubits.

Everything is written as Qiskit circuit instructions so the noise and Eve's
measurement are really simulated on the qubit, not added afterwards to bits.
"""

from __future__ import annotations

from qiskit import QuantumCircuit
from qiskit_aer.noise import depolarizing_error


def apply_basis_change(qc: QuantumCircuit, qubit: int, basis: str) -> None:
    """Rotate from basis X to the computational basis (H is its own inverse)."""
    if basis == "X":
        qc.h(qubit)


def add_depolarizing_noise(qc: QuantumCircuit, qubit: int, p: float) -> None:
    """Insert a single-qubit depolarizing channel with parameter p on `qubit`."""
    if p <= 0:
        return
    if p > 1:
        raise ValueError("depolarizing parameter must be in [0, 1]")
    qc.append(depolarizing_error(p, 1).to_instruction(), [qubit])


def add_intercept_resend(qc: QuantumCircuit, qubit: int, eve_basis: str, eve_clbit: int) -> None:
    """
    Intercept-resend attack.

    Eve measures in her (random) basis and resends the state she observed.
    Measurement collapses the qubit to an eigenstate of Eve's basis, so
    "measure, then resend what you saw" is: rotate into her basis, measure,
    rotate back.
    """
    apply_basis_change(qc, qubit, eve_basis)
    qc.measure(qubit, eve_clbit)
    apply_basis_change(qc, qubit, eve_basis)


def depolarizing_qber(p: float) -> float:
    """Expected QBER caused by a depolarizing channel alone (no Eve)."""
    return p / 2


def expected_qber(p: float, eve_fraction: float = 0.0) -> float:
    """
    Expected QBER on the sifted key for depolarizing noise p followed by
    intercept-resend on a fraction f of the qubits (Eve acts first, then noise).

    Eve alone causes 25% errors on the attacked qubits:
        wrong basis (1/2) x Bob's result random (1/2) = 1/4.
    Combining an error probability e with a bit flip of probability q = p/2:
        e' = e(1-q) + (1-e)q
    """
    e = 0.25 * eve_fraction
    q = depolarizing_qber(p)
    return e * (1 - q) + (1 - e) * q
