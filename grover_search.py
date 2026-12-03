"""
Grover's search algorithm over n qubits (N = 2^n items, one marked item).

Each Grover iteration = oracle + diffusion:
  * Oracle: flips the phase of the marked state |w>  (|w> -> -|w>).
  * Diffusion (inversion about the mean): H^n X^n (multi-controlled Z) X^n H^n.
The optimal number of iterations is about (pi/4) * sqrt(N), which gives the
quadratic speed-up over classical search (N/2 queries on average).
For n = 2 (N = 4) a single iteration finds the marked state with probability 1.

Relevance to cryptography: Grover reduces brute-force key search on a k-bit
key from 2^k to about 2^(k/2) steps, which is why AES-128 drops to roughly
64-bit security and AES-256 is recommended against quantum attackers.

Note: the earlier version of this project used Grover for "network
pathfinding". That was not a real routing algorithm (encoding a graph into an
oracle is expensive), so it is presented here only as a search demo.
"""

from __future__ import annotations

import math

from qiskit import QuantumCircuit
from qiskit_aer import AerSimulator


def _phase_flip_all_ones(qc: QuantumCircuit, n: int) -> None:
    """Multi-controlled Z on n qubits: flips the phase of |11...1>."""
    if n == 1:
        qc.z(0)
        return
    qc.h(n - 1)
    qc.mcx(list(range(n - 1)), n - 1)
    qc.h(n - 1)


def oracle(qc: QuantumCircuit, marked: str) -> None:
    """Phase oracle for the bit string `marked` (qubit 0 = rightmost character)."""
    n = len(marked)
    zeros = [q for q in range(n) if marked[::-1][q] == "0"]
    for q in zeros:
        qc.x(q)
    _phase_flip_all_ones(qc, n)
    for q in zeros:
        qc.x(q)


def diffusion(qc: QuantumCircuit, n: int) -> None:
    qc.h(range(n))
    qc.x(range(n))
    _phase_flip_all_ones(qc, n)
    qc.x(range(n))
    qc.h(range(n))


def optimal_iterations(n: int) -> int:
    return max(1, math.floor(math.pi / 4 * math.sqrt(2 ** n)))


def grover_circuit(marked: str, iterations: int | None = None) -> QuantumCircuit:
    n = len(marked)
    iterations = optimal_iterations(n) if iterations is None else iterations
    qc = QuantumCircuit(n, n)
    qc.h(range(n))
    for _ in range(iterations):
        oracle(qc, marked)
        diffusion(qc, n)
    qc.measure(range(n), range(n))
    return qc


def grover_search(marked: str = "11", shots: int = 2000, seed: int | None = None):
    """Run Grover. Returns (most_frequent_result, success_probability, counts)."""
    counts = AerSimulator(seed_simulator=seed).run(
        grover_circuit(marked), shots=shots).result().get_counts()
    best = max(counts, key=counts.get)
    return best, counts.get(marked, 0) / shots, counts


def theoretical_success(n: int, iterations: int) -> float:
    theta = math.asin(1 / math.sqrt(2 ** n))
    return math.sin((2 * iterations + 1) * theta) ** 2


if __name__ == "__main__":
    for target in ("11", "01", "101", "0110"):
        it = optimal_iterations(len(target))
        best, p, _ = grover_search(target, seed=3)
        print(f"marked={target}  iterations={it}  found={best}  "
              f"P(success)={p:.3f}  theory={theoretical_success(len(target), it):.3f}")
