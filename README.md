# Quantum Network Simulator: BB84 QKD with Full Classical Post-Processing

A Python and Qiskit simulator of the **BB84 quantum key distribution protocol**, from qubit preparation to a final secret key. It includes a noisy quantum channel, an intercept-resend eavesdropper, parameter estimation with an abort rule, information reconciliation (Cascade), and privacy amplification (Toeplitz hashing).

Two separate educational modules are also included: a 3-qubit bit-flip code simulated on real qubits, and Grover's search algorithm.

## What the simulator does

```
Alice                       quantum channel                         Bob
random bits + bases  ->  [Eve: intercept-resend]  ->  [depolarizing noise]  ->  measure in random bases

                         classical (authenticated) channel
1. Sifting                 keep positions where bases match (~50%)
2. Parameter estimation    reveal a random sample, compute QBER, discard it
                           QBER > 11%  ->  ABORT (possible eavesdropping)
3. Reconciliation          Cascade: parity checks + binary search, count leaked bits
                           error verification with a random universal hash
4. Privacy amplification   random Toeplitz matrix compresses the key to
                           l = n(1 - h(Q_upper)) - leak_EC - verification - 2 log2(1/eps)
                           result: identical keys for Alice and Bob that Eve knows (almost) nothing about
```

All quantum steps (state preparation, Eve's measurement, depolarizing noise, Bob's measurement) are applied **to the qubits inside Qiskit circuits**, not added afterwards to classical bits.

## Results

### QBER vs channel noise

![QBER vs noise](network_quantum_project/results/qber_vs_noise.png)

Simulated QBER (20,000 qubits per point) follows the theory:

| Scenario | Expected QBER | Why |
|---|---|---|
| Depolarizing noise p, no Eve | p / 2 | the qubit is replaced by the maximally mixed state with probability p, which gives a wrong bit half of those times |
| Intercept-resend on every qubit | 25% | Eve picks the wrong basis 1/2 of the time, then Bob's result is random (1/2): 1/2 x 1/2 = 1/4 |
| Both | e(1 - q) + (1 - e)q with e = 0.25 f, q = p/2 | two independent bit-flip processes |

A full intercept-resend attack is always detected (QBER around 25%, far above the 11% threshold).

### Secure key length vs noise

![Key length vs noise](network_quantum_project/results/key_length_vs_noise.png)

More noise means more parity bits leaked during Cascade and a higher bound on Eve's information, so privacy amplification removes more bits. Near QBER of about 8% (with the finite-size correction on 2,000 sample bits) no secure key is left. A partial attack (Eve on 30% of qubits) can stay below the 11% threshold, but the key-rate formula still detects that no secure key can be extracted.

### Example network run (`python main.py`)

| Link | Expected QBER | Observed QBER | Outcome |
|---|---|---|---|
| Bob1, clean | 0.000 | 0.000 | 5,980-bit shared key |
| Bob2, noise p = 0.08 | 0.040 | 0.038 | 279 errors corrected, 2,632-bit shared key |
| Bob3, full intercept-resend | 0.255 | 0.256 | ABORT: eavesdropping detected |
| Bob4, Eve on 30% of qubits | 0.084 | 0.080 | ABORT: no secure key after privacy amplification |

### 3-qubit bit-flip code

![QEC](network_quantum_project/results/qec_logical_error.png)

The code encodes one logical qubit into three, applies independent bit flips with probability p, and decodes with CNOTs and a Toffoli gate (coherent majority vote). The logical error rate matches 3p² - 2p³ and is lower than p for p < 0.5.

### Grover's search

| Marked state | Iterations | Success probability (simulated / theory) |
|---|---|---|
| `11` | 1 | 1.000 / 1.000 |
| `101` | 2 | 0.940 / 0.945 |
| `0110` | 3 | 0.957 / 0.961 |

## Project structure

```
network_quantum_project/
├── bb84_protocol.py          BB84 end to end (quantum part + sifting + estimation + post-processing)
├── channel.py                depolarizing noise, intercept-resend Eve, theoretical QBER
├── reconciliation.py         simplified Cascade + error verification, counts leaked bits
├── privacy_amplification.py  Toeplitz hashing, binary entropy, finite-size QBER bound, key length
├── network_simulator.py      star network: one Alice, several Bobs, one BB84 session per link
├── qec_repetition_code.py    3-qubit bit-flip code on real qubits
├── grover_search.py          n-qubit Grover with oracle + diffusion operator
├── experiments.py            reproduces all plots in results/
├── main.py                   network demo
├── requirements.txt
├── results/                  generated plots
└── tests/test_simulation.py  13 automated tests (pytest)
```

## Installation and usage

```bash
git clone https://github.com/FATEMEHAMR/Network-Quantum-comprehensive-communication-Secure-with-Simulation.git
cd Network-Quantum-comprehensive-communication-Secure-with-Simulation/network_quantum_project
pip install -r requirements.txt

python main.py            # network demo (4 links)
python experiments.py     # regenerate the plots in results/
python qec_repetition_code.py
python grover_search.py
pytest -q tests           # run the test suite
```

Using BB84 directly:

```python
from bb84_protocol import BB84Config, run_bb84

result = run_bb84(BB84Config(num_qubits=20000, depolarizing_p=0.06, eve_fraction=0.0, seed=1))
print(result.summary())
print(result.keys_match, result.final_length)
```

Main parameters of `BB84Config`:

| Parameter | Default | Meaning |
|---|---|---|
| `num_qubits` | 20000 | qubits sent by Alice |
| `depolarizing_p` | 0.0 | channel noise parameter |
| `eve_fraction` | 0.0 | fraction of qubits Eve intercepts |
| `sample_fraction` | 0.2 | share of the sifted key revealed for QBER estimation |
| `qber_threshold` | 0.11 | abort threshold |
| `eps_pe`, `eps_pa` | 1e-3, 1e-6 | failure probabilities for estimation and privacy amplification |

## Tests

`pytest -q tests` checks that:

- a clean channel gives QBER 0 and identical final keys;
- sifting keeps about half of the qubits;
- full intercept-resend gives QBER around 25% and the protocol aborts;
- QBER matches p/2 for depolarizing noise;
- noise reduces the final key length;
- Cascade corrects all errors, and its leakage lies between n·h(Q) and 2·n·h(Q);
- Toeplitz hashing gives the same output for Alice and Bob with the same public seed;
- the repetition code beats an unencoded qubit and matches 3p² - 2p³;
- Grover finds the marked state with probability above 0.9.

## Assumptions and limitations

This is an educational simulator, not a security proof or a model of real hardware.

- **Authenticated classical channel is assumed.** Without authentication, a man-in-the-middle attack is possible. In practice, authentication uses an information-theoretic MAC with a short pre-shared key, so QKD is a key-expansion protocol.
- **Ideal devices.** Single-photon source, perfect detectors, no channel loss. Real systems need decoy states (against photon-number-splitting attacks) and must consider detector side channels.
- **Only intercept-resend attacks are simulated.** The key length formula is the asymptotic Shor-Preskill rate for BB84 with a simple Hoeffding correction on the estimated QBER. It is not a complete finite-key analysis and does not model coherent attacks explicitly.
- **Cascade is simplified** (fixed number of passes, doubling block size). Real systems often use LDPC codes for better efficiency.
- **The 3-qubit code corrects only bit flips**, not phase flips. It is a separate demo: BB84 does not use quantum error correction. Errors in QKD are corrected classically and paid for in privacy amplification.
- **Grover is a search demo**, not a network routing algorithm. Its role in cryptography is that it halves the bit security of symmetric keys.
- **Network model:** QKD is point-to-point, so each Alice-Bob link runs its own session. Trusted relay nodes and entanglement-based protocols are not modeled.

## What changed from the previous version

| Previous version | Current version |
|---|---|
| Final key = sifted bits | Reconciliation (Cascade) + error verification + privacy amplification |
| QBER computed on all sifted bits, no abort | Random sample revealed and discarded, 11% abort threshold, finite-size bound |
| Noise function never applied inside BB84; the QBER-vs-noise plot ignored the noise parameter | Depolarizing noise applied to each qubit in the channel; plot compared with theory |
| "QEC" was majority vote on classical bits with no errors introduced | Real 3-qubit bit-flip code on qubits, logical error rate measured |
| Grover circuit had no diffusion operator (uniform output) | Oracle + diffusion, optimal number of iterations, any number of qubits |
| `num_bobs` unused | Star network with per-link noise and attack settings |
| One circuit per qubit (slow) | Batched circuits with Aer's stabilizer method |
| No automated checks | 13 pytest tests |

## Possible extensions

- Decoy-state BB84 with a lossy channel and weak coherent pulses
- Entanglement-based QKD (E91 / BBM92) with a CHSH test
- LDPC-based reconciliation and a full finite-key analysis
- Using the final key in a hybrid encryption scheme (QKD key as the key of a symmetric data encapsulation mechanism)

## References

- C. H. Bennett and G. Brassard, "Quantum cryptography: Public key distribution and coin tossing," 1984.
- P. W. Shor and J. Preskill, "Simple proof of security of the BB84 quantum key distribution protocol," Physical Review Letters, 2000.
- G. Brassard and L. Salvail, "Secret-key reconciliation by public discussion," EUROCRYPT 1993.
- C. Portmann and R. Renner, "Security in quantum cryptography," Reviews of Modern Physics, 2022.
- M. A. Nielsen and I. L. Chuang, *Quantum Computation and Quantum Information*.
