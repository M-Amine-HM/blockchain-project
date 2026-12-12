# Lab 2: Proof of Work

The Lab 1 blockchain plus mining: before a block is added, we must find a
**nonce** so that the block's SHA-256 hash starts with `difficulty` zeros.

## Files

| File | Purpose |
|---|---|
| `blockchain_pow.py` | `Block` (with `nonce`), `Blockchain` (with `difficulty`, `find_valid_nonce()`), tests, attacks, difficulty experiment |
| `BlockchainPowApp.py` | Streamlit interface: difficulty slider, mining, blocks with nonce, validity check, attack simulation, experiment table |
| `requirements.txt` | Streamlit |

## How to run

In this folder, with Python 3.10+:

```
pip install -r requirements.txt
python blockchain_pow.py          # tests + attacks + difficulty 1 to 5
python blockchain_pow.py 6        # experiment up to difficulty 6 (about 30 s more)
streamlit run BlockchainPowApp.py
```

## What was changed from Lab 1

- `Block` has a `nonce` and the `difficulty` it was mined with. Both are part of
  the hash (if the difficulty were not hashed, an attacker could set it to 0).
- `Blockchain(difficulty)`: the genesis block is created with `nonce = 0`.
- `find_valid_nonce(index, previous_hash, data)` tries nonce = 0, 1, 2... until
  the hash starts with `"0" * difficulty`, and prints the nonce and the time.
- `add_block()` finds the nonce first, then creates the block.
- `is_chain_valid()` also checks the proof of work of each block.

## Tests and attacks

1. Four blocks are mined (difficulty 3), displayed with their nonce, and the chain is valid.
2. **Attack 1**: change the data of block 1 → its hash no longer matches → invalid.
3. **Attack 2**: change the data and recompute the hash without mining → the
   hash does not start with the zeros → invalid.
4. **Attack 3**: change the data and re-mine block 1 → block 1 is valid again,
   but block 2 still points to the old hash → invalid. To succeed, the attacker
   must re-mine **every following block**, which is what Proof of Work makes expensive.

## Results: impact of the difficulty

Measured on this PC (about 680,000 hashes per second, one block per difficulty):

| Difficulty | Nonce found | Expected attempts (16^d) | Time (s) |
|---:|---:|---:|---:|
| 1 | 4 | 16 | 0.000 |
| 2 | 76 | 256 | 0.000 |
| 3 | 2,632 | 4,096 | 0.004 |
| 4 | 162,391 | 65,536 | 0.24 |
| 5 | 930,246 | 1,048,576 | 1.40 |
| 6 (estimate) | | 16,777,216 | ~25 |
| 8 (estimate) | | 4,294,967,296 | ~6,300 (~1.7 h) |

## Analysis

- A hash is written in hexadecimal: each character has 16 possible values. Each
  extra leading zero makes a valid hash **16 times rarer**, so the average
  number of attempts is 16^d and the mining time is multiplied by about 16.
- For a single block the nonce can be lucky (difficulty 4 needed more attempts
  than average here, difficulty 5 slightly fewer). The trend is what counts.
- Difficulty 8 (suggested in the lab sheet) would take about 1.7 hours in Python
  on this PC, so it is estimated from the measured speed instead.
- Checking a block costs **one** hash, while finding it costs 16^d hashes. This
  asymmetry protects the chain: rewriting an old block means re-mining it and
  all the following blocks, faster than the honest network.

## Report

The full report is `Lab2_Report.pdf`: each question of the lab sheet, our code, the real outputs and screenshots, and our answers.
The screenshots are also in `screenshots/` (Streamlit interface).
