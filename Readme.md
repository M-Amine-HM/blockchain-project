# Blockchain labs

| Lab | Topic | Folder |
|---|---|---|
| 1 | Simple blockchain + Streamlit | this folder (described below) |
| 2 | Proof of Work, difficulty | [lab2/](lab2/README.md) |
| 3 | Distributed blockchain with threads | [lab3/](lab3/README.md) |
| 4 | Distributed blockchain over HTTP (Flask) | [lab4/](lab4/README.md) |
| 5 | Encryption and signatures | [lab5/](lab5/README.md) |

Install everything with `pip install -r requirements.txt` in each lab folder.

# Lab 1: Private Blockchain with Python and Streamlit

Mini blockchain built in Python to understand block structure, hashing, and
integrity verification, with an interactive web interface made with Streamlit.

## Screenshots

### Creating the blockchain

![Creating the blockchain with several users](demo/01_creation.png)

### Verifying the blockchain

![Verifying a blockchain with Streamlit](demo/03_valid.png)

### Detecting an invalid blockchain after data modification

![Detecting an invalid blockchain after data modification](demo/04_invalid.png)

### Lab interface

![Lab interface for the blockchain exercise](demo/05_lab_interface.png)

## What we did

A blockchain is a list of blocks. Each block stores its data and the hash
(SHA-256 fingerprint) of the previous block, so changing an old block breaks
the chain and is detected.

**Part 1 to 3: `SimpleBlockchain.py`**
- `Block`: holds `index`, `previous_hash`, `data`, `timestamp` and `hash`.
  `calculate_hash()` builds the hash from the first four with SHA-256.
- `Blockchain`: keeps the list of blocks, creates the genesis (first) block,
  and adds new blocks with `add_block()`.
- `is_chain_valid()`: for each block, checks that the stored hash matches the
  recalculated hash, and that `previous_hash` matches the previous block's hash.
- Test: create a chain, print it, verify it, then modify a block and verify
  again to see that the attack is detected.

**Part 4: Streamlit interfaces**
- `Blockchainapp.py`: the interface from the lab sheet (add a block, view
  the blocks, verify integrity).
- `Blockchainusersapp.py`: extended version. Choose the number of users,
  enter name, age, ID number and a Oui/Non choice for each, then create the
  chain (one block per user). Verify it, modify some data, and verify again to
  see that the chain becomes invalid.

## Files

| File | Purpose |
|---|---|
| `SimpleBlockchain.py` | Block and Blockchain classes, plus test and attack simulation |
| `Blockchainapp.py` | Streamlit interface from the lab sheet |
| `Blockchainusersapp.py` | Streamlit interface with user data, verification, and modification |
| `requirements.txt` | Python dependency (Streamlit) |

## How to run

Keep all files in the same folder and open a terminal there.

**1. Create and activate a virtual environment (recommended)**

Windows:
```
python -m venv venv
venv\Scripts\activate
```
macOS / Linux:
```
python -m venv venv
source venv/bin/activate
```

**2. Install the requirements**
```
pip install -r requirements.txt
```

**3. Run the console version (Parts 1 to 3)**
```
python SimpleBlockchain.py
```
It prints the blocks, then "The blockchain is valid.", then simulates an
attack and prints "The blockchain is not valid."

**4. Run a web interface (Part 4)**

Lab interface:
```
streamlit run Blockchainapp.py
```
Users interface:
```
streamlit run Blockchainusersapp.py
```
Streamlit opens the app in your browser (usually http://localhost:8501).

## How to test the integrity check in the users app

1. Choose the number of users, fill in the form, and click "Créer la blockchain".
2. Click "Vérifier la validité de la blockchain": the result is valid.
3. In "Modifier des données", change a value in one block.
4. Click verify again: the result is not valid, and the compromised block is shown.