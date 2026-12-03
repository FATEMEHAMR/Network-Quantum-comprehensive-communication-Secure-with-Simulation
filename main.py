"""Demo: a star network where each Alice-Bob link has different conditions."""

from network_simulator import Link, QuantumNetworkSimulator


def main() -> None:
    links = [
        Link("Bob1 (clean link)", depolarizing_p=0.0),
        Link("Bob2 (noisy link)", depolarizing_p=0.08),
        Link("Bob3 (full intercept-resend)", depolarizing_p=0.02, eve_fraction=1.0),
        Link("Bob4 (partial attack, 30%)", depolarizing_p=0.02, eve_fraction=0.3),
    ]
    QuantumNetworkSimulator(links, num_qubits=20000, seed=42).run_simulation()


if __name__ == "__main__":
    main()
