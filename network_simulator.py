"""
A small quantum network: one Alice connected to several Bobs (star topology).

QKD is point-to-point, so a network runs a separate BB84 session on every link.
Each link has its own noise level and may or may not be attacked by Eve.
The simulator reports, per link, whether a secure key was established.
"""

from __future__ import annotations

from dataclasses import dataclass

from bb84_protocol import BB84Config, BB84Result, run_bb84
from channel import expected_qber


@dataclass
class Link:
    name: str
    depolarizing_p: float = 0.0
    eve_fraction: float = 0.0


class QuantumNetworkSimulator:
    def __init__(self, links: list[Link], num_qubits: int = 20000, seed: int | None = None):
        self.links = links
        self.num_qubits = num_qubits
        self.seed = seed

    def run_simulation(self, verbose: bool = True) -> dict[str, BB84Result]:
        results: dict[str, BB84Result] = {}
        for i, link in enumerate(self.links):
            cfg = BB84Config(num_qubits=self.num_qubits,
                             depolarizing_p=link.depolarizing_p,
                             eve_fraction=link.eve_fraction,
                             seed=None if self.seed is None else self.seed + i)
            res = run_bb84(cfg)
            results[link.name] = res
            if verbose:
                print(f"\n=== Alice <-> {link.name} "
                      f"(noise p={link.depolarizing_p}, Eve on {link.eve_fraction:.0%} of qubits) ===")
                print(f"expected QBER        : "
                      f"{expected_qber(link.depolarizing_p, link.eve_fraction):.4f}")
                print(res.summary())
        return results
