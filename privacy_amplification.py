"""
Classical post-processing step 2: privacy amplification.

After reconciliation Alice and Bob hold the same key, but Eve may know part of
it: (1) from her attack on the quantum channel, estimated from the QBER, and
(2) from the parity bits announced during reconciliation.

They compress the key with a randomly chosen 2-universal hash function. We use
a random binary Toeplitz matrix T of size (l x n): final_key = T * key (mod 2).
By the leftover hash lemma, if Eve's min-entropy about the n-bit key is at
least l + 2*log2(1/eps), the output is eps-close to a uniform key that is
independent of Eve's information.

The length l is estimated with the standard asymptotic BB84 key-rate formula
(Shor-Preskill), with a simple finite-size correction on the QBER estimate:

    l = n * (1 - h(Q_upper))        # phase-error correction (Eve's information)
        - leak_EC                   # parity bits revealed by Cascade
        - verification_bits         # bits revealed by the error-verification hash
        - 2 * log2(1 / eps_pa)      # leftover hash lemma penalty

This is a teaching-level estimate, not a full finite-key security proof.
"""

from __future__ import annotations

import math

import numpy as np


def binary_entropy(x: float) -> float:
    if x <= 0 or x >= 1:
        return 0.0
    return -x * math.log2(x) - (1 - x) * math.log2(1 - x)


def qber_upper_bound(observed_qber: float, sample_size: int, eps: float = 1e-6) -> float:
    """
    Upper confidence bound on the QBER of the unsampled bits
    (Hoeffding bound: Q + sqrt(ln(1/eps) / (2k))). Random sampling only
    estimates the error rate, so we must be pessimistic.
    """
    if sample_size == 0:
        return 0.5
    return min(0.5, observed_qber + math.sqrt(math.log(1 / eps) / (2 * sample_size)))


def final_key_length(n: int, qber_upper: float, leaked_bits: int,
                     verification_bits: int, eps_pa: float = 1e-6) -> int:
    length = n * (1 - binary_entropy(qber_upper)) - leaked_bits - verification_bits \
        - 2 * math.log2(1 / eps_pa)
    return max(0, int(math.floor(length)))


def toeplitz_hash(key: np.ndarray, out_len: int, seed_bits: np.ndarray) -> np.ndarray:
    """
    Multiply `key` (length n) by an (out_len x n) Toeplitz matrix defined by
    `seed_bits` (length out_len + n - 1). T[i, j] = seed[i - j + n - 1].
    The seed is public: it is chosen at random and sent over the classical channel.
    """
    n = len(key)
    if out_len == 0:
        return np.zeros(0, dtype=int)
    if len(seed_bits) != out_len + n - 1:
        raise ValueError("seed must have out_len + n - 1 bits")
    i = np.arange(out_len)[:, None]
    j = np.arange(n)[None, :]
    t = seed_bits[i - j + n - 1]
    return (t @ key) % 2


def amplify(key: np.ndarray, out_len: int, rng: np.random.Generator | None = None,
            seed_bits: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Return (final_key, public_seed)."""
    rng = rng or np.random.default_rng()
    if seed_bits is None:
        seed_bits = rng.integers(0, 2, size=out_len + len(key) - 1)
    return toeplitz_hash(key, out_len, seed_bits), seed_bits
