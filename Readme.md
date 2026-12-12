# Blockchain labs

Blockchain labs in Python, from a simple hash-linked chain to a decentralized
application with several nodes, proof of work and encryption. Each lab builds on
the previous one.

| # | Project | What it adds | Folder |
|---|---|---|---|
| 1 | Simple blockchain + Streamlit | Blocks linked by SHA-256 hashes, integrity check, web interface | [this folder](#lab-1-simple-blockchain-with-streamlit) |
| 2 | Proof of Work | Mining with a nonce, difficulty, attack simulations | [lab2/](lab2/README.md) |
| 3 | Distributed blockchain (threads) | Several nodes mining in parallel, longest valid chain | [lab3/](lab3/README.md) |
| 4 | Distributed blockchain over HTTP | One Flask server per node, REST communication between nodes | [lab4/](lab4/README.md) |
| 5 | Confidentiality and signatures | AES + RSA encryption, digital envelope, signed transactions and blocks | [lab5/](lab5/README.md) |
| Exam | **Decentralized grade management (DApp)** | 5 actors with their own node, confidentiality, integrity, availability, online deployment | [grades_dapp/](grades_dapp/README.md) |

## Decentralized grade management (practical exam)

The final project uses Labs 4 and 5 as reference. A school manages grades with a
blockchain where every actor runs **their own node** with its own copy of the chain:

| Actor | Rights |
|---|---|
| Teacher | Publishes grades, sees the grades they published |
| Students (Mohamed ElAmine, Sami) | See only their own grades |
| Registrar | Sees all the grades |
| Dean | Sees which student has a grade in which course, but not the value |

- **Confidentiality:** each grade is encrypted (AES) with its key encrypted (RSA) only for the student, the registrar and the teacher.
- **Integrity:** chained hashes, proof of work (difficulty 4), teacher signature on each grade, miner signature on each block, one grade per student per course that can never be replaced.
- **Availability:** every node keeps a full copy; a stopped node catches up with the longest valid chain when it restarts.

Run it locally:
```
cd grades_dapp
pip install -r requirements.txt
python start_network.py --fresh --open
```
It is also deployed on Render, one web service per actor (described in [render.yaml](render.yaml)).
Details, demonstration steps and deployment: [grades_dapp/README.md](grades_dapp/README.md).

## Repository structure

| Path | Content |
|---|---|
| `SimpleBlockchain.py`, `Blockchainapp.py`, `Blockchainusersapp.py` | Lab 1 |
| `lab2/` to `lab5/` | Labs 2 to 5, each with its own README |
| `grades_dapp/` | Exam project: decentralized grade management |
| `render.yaml` | Render Blueprint for the exam project (5 services) |
| `labs/` | Lab sheets and provided examples |
| `reports/` | PDF reports of the labs |
| `submission/` | Submission zips |
| `demo/` | Lab 1 screenshots |

Every project has its own `requirements.txt`: run `pip install -r requirements.txt`
in its folder (Python 3.10 or newer).

---

# Lab 1: Simple blockchain with Streamlit

Mini blockchain built in Python to understand block structure, hashing and
integrity verification, with an interactive web interface made with Streamlit.

A blockchain is a list of blocks. Each block stores its data and the hash
(SHA-256 fingerprint) of the previous block, so changing an old block breaks
the chain and is detected.

**Parts 1 to 3: `SimpleBlockchain.py`**
- `Block`: holds `index`, `previous_hash`, `data`, `timestamp` and `hash`;
  `calculate_hash()` builds the hash from the first four with SHA-256.
- `Blockchain`: keeps the list of blocks, creates the genesis block and adds
  new blocks with `add_block()`.
- `is_chain_valid()`: checks that each stored hash matches the recalculated one
  and that `previous_hash` matches the previous block's hash.
- Test: create a chain, verify it, modify a block and verify again to see the
  attack detected.

**Part 4: Streamlit interfaces**
- `Blockchainapp.py`: the interface from the lab sheet (add a block, view the
  blocks, verify integrity).
- `Blockchainusersapp.py`: extended version with one block per user (name, age,
  ID number, Oui/Non choice), verification, and data modification to show the
  chain becoming invalid.

## How to run

```
python -m venv venv
venv\Scripts\activate            # macOS / Linux: source venv/bin/activate
pip install -r requirements.txt

python SimpleBlockchain.py       # console version (Parts 1 to 3)
streamlit run Blockchainapp.py   # lab interface
streamlit run Blockchainusersapp.py
```
Streamlit opens the app in the browser (usually http://localhost:8501).

To test the integrity check in the users app: create the blockchain, click
"Vérifier la validité de la blockchain" (valid), change a value in
"Modifier des données", then verify again (not valid, the compromised block is shown).

## Screenshots

| Creating the blockchain | Valid blockchain |
|---|---|
| ![Creating the blockchain](demo/01_creation.png) | ![Valid blockchain](demo/03_valid.png) |

| Invalid after modification | Lab interface |
|---|---|
| ![Invalid blockchain](demo/04_invalid.png) | ![Lab interface](demo/05_lab_interface.png) |
