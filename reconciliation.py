"""
Classical post-processing step 1: information reconciliation.

A simplified version of the Cascade protocol (Brassard and Salvail, 1993).
Alice and Bob split the key into blocks, compare block parities over the public
(authenticated) channel and use binary search (BINARY) to locate and flip an
error in every block with odd parity. Later passes use a random permutation and
larger blocks, and a correction in one pass is traced back to earlier passes
(the "cascade" effect).

Every parity bit that is announced publicly leaks one bit of information to
Eve. We count these bits in `leaked_bits`, because privacy amplification must
remove them later.

After reconciliation, Alice and Bob check that their keys are equal by
comparing a short universal hash of the key (error verification).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class ReconciliationResult:
    bob_key: np.ndarray        # Bob's corrected key
    leaked_bits: int           # parity bits disclosed during Cascade
    verification_bits: int     # bits disclosed in the final hash check
    corrected_errors: int      # number of bit flips Bob applied
    success: bool              # True if the verification hashes match


def _parity(bits: np.ndarray) -> int:
    return int(np.sum(bits) % 2)


class _Leak:
    """Small counter so nested functions can add to the leakage."""

    def __init__(self) -> None:
        self.bits = 0


def _binary(alice: np.ndarray, bob: np.ndarray, idx: np.ndarray, leak: _Leak) -> int:
    """
    BINARY search: `idx` is a block with odd relative parity.
    Halve it repeatedly, each time revealing Alice's parity of the left half.
    Returns the position (in the original key) of one error.
    """
    while len(idx) > 1:
        half = len(idx) // 2
        left = idx[:half]
        leak.bits += 1  # Alice announces the parity of the left half
        if _parity(alice[left]) != _parity(bob[left]):
            idx = left
        else:
            idx = idx[half:]
    return int(idx[0])


def cascade(alice: np.ndarray, bob: np.ndarray, qber: float, passes: int = 4,
            rng: np.random.Generator | None = None) -> tuple[np.ndarray, int, int]:
    """Run simplified Cascade. Returns (corrected_bob_key, leaked_bits, corrected_errors)."""
    rng = rng or np.random.default_rng()
    n = len(alice)
    bob = bob.copy()
    leak = _Leak()
    corrected = 0
    if n == 0:
        return bob, 0, 0

    # Standard first block size for Cascade: about 0.73 / QBER.
    k1 = int(max(4, min(n, np.ceil(0.73 / max(qber, 1e-3)))))

    # For every pass keep the list of blocks (arrays of key positions).
    all_blocks: list[list[np.ndarray]] = []

    for p in range(passes):
        k = min(n, k1 * (2 ** p))
        perm = np.arange(n) if p == 0 else rng.permutation(n)
        blocks = [perm[i:i + k] for i in range(0, n, k)]
        all_blocks.append(blocks)

        # Blocks whose relative parity is odd still contain an error.
        queue = []
        for b in blocks:
            leak.bits += 1  # Alice announces the block parity
            if _parity(alice[b]) != _parity(bob[b]):
                queue.append(b)

        while queue:
            block = queue.pop()
            if _parity(alice[block]) == _parity(bob[block]):
                continue  # already fixed by an earlier correction
            pos = _binary(alice, bob, block, leak)
            bob[pos] ^= 1
            corrected += 1
            # Cascade effect: this flip changes the parity of the block that
            # contains `pos` in every other pass. Re-check those blocks.
            for earlier in all_blocks:
                for b in earlier:
                    if pos in b and _parity(alice[b]) != _parity(bob[b]):
                        queue.append(b)

    return bob, leak.bits, corrected


def verify_equal(alice: np.ndarray, bob: np.ndarray, tag_bits: int = 32,
                 rng: np.random.Generator | None = None) -> bool:
    """
    Error verification: both parties compute a random linear (universal) hash
    of their key and compare the outputs. If the keys differ, the tags differ
    with probability 1 - 2^(-tag_bits).
    """
    rng = rng or np.random.default_rng()
    if len(alice) != len(bob):
        return False
    m = rng.integers(0, 2, size=(tag_bits, len(alice)))
    return bool(np.array_equal(m @ alice % 2, m @ bob % 2))


def reconcile(alice: np.ndarray, bob: np.ndarray, qber: float, passes: int = 4,
              tag_bits: int = 32, rng: np.random.Generator | None = None) -> ReconciliationResult:
    rng = rng or np.random.default_rng()
    corrected_key, leaked, fixed = cascade(alice, bob, qber, passes=passes, rng=rng)
    ok = verify_equal(alice, corrected_key, tag_bits=tag_bits, rng=rng)
    return ReconciliationResult(
        bob_key=corrected_key,
        leaked_bits=leaked,
        verification_bits=tag_bits,
        corrected_errors=fixed,
        success=ok,
    )
