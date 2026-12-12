# Decentralized grade management (blockchain DApp)

Student: **Mohamed ElAmine**

A school replaces its grade management system with a decentralized application.
Each actor runs **its own node** (its own server and its own copy of the
blockchain). The teacher publishes grades as transactions; every node verifies
them, mines them with proof of work and keeps the longest valid chain. Each actor
consults, from its own node, only what it is allowed to see.

## Actors, nodes and rights

| Actor | Node (web interface) | Can write? | Can consult |
|---|---|---|---|
| Teacher | http://127.0.0.1:5001 | Yes: publishes grades | All the grades they published |
| Mohamed ElAmine (student) | http://127.0.0.1:5002 | No | Only his own grades |
| Sami (student) | http://127.0.0.1:5003 | No | Only his own grades |
| Registrar | http://127.0.0.1:5004 | No | All the grades |
| Dean | http://127.0.0.1:5005 | No | The list of published grades (student, course), not the values |

## How to run

Python 3.10 or newer.

```
pip install -r requirements.txt
python start_network.py --fresh --open
```

This creates an RSA key pair for each actor (`keys/`), then starts the 5 nodes,
each one in its own console window, and opens the 5 web pages.

- Stop a node: close its console window (or Ctrl+C in it).
- Restart it: `python node.py --actor sami` (actors: `teacher`, `mohamed_elamine`, `sami`, `registrar`, `dean`).
- `--fresh` deletes the saved blockchains (`data/`); without it, every node continues from its saved copy.

## Deploy on Render (online, one service per actor)

Each actor's node becomes a Render web service with its own public address. The file
`render.yaml` at the root of the repository describes the 5 services.

1. **Prepare the secrets** (on your computer, in this folder):
   ```
   python make_render_secrets.py
   ```
   This writes `render_secrets.txt` (ignored by git). For each actor it holds:
   - `ACTOR_PASSWORD`: the password to open that actor's page;
   - `PRIVATE_KEY_B64`: the actor's private key.

   Keep this file private. The public keys (`keys/*_public.pem`) are committed: every node needs them.
2. **Push the repository to GitHub**, including `render.yaml` and `grades_dapp/keys/*_public.pem`.
3. On https://dashboard.render.com: **New > Blueprint**, connect the GitHub repository, then **Apply**.
   For each of the 5 services, Render asks for `PRIVATE_KEY_B64` and `ACTOR_PASSWORD`: paste the
   values of that actor from `render_secrets.txt`.
4. When the services are live, check their URLs in the dashboard. If one differs from `render.yaml`
   (the name was already taken), edit `NODE_URLS` in the environment group `grades-dapp`.
5. Open each actor's URL. The browser asks for a login: any user name, plus the actor's password.

Notes on the free plan:
- **Sleep:** a service sleeps after 15 minutes without visits; the first visit takes about a minute to wake it.
- **No lasting disk:** a node that restarts starts empty, then downloads the chain from the others (availability).
  If all 5 nodes restart at the same time, the grades are lost; a paid plan with a disk avoids that.
- **Free hours:** 5 services that stay awake use more than the 750 free hours of a month, so keep the
  deployment for demonstrations.

## Functional requirements (section 3)

| Requirement | How it is done |
|---|---|
| Decentralized, at least 4 nodes on different ports | 5 nodes, one per actor, ports 5001 to 5005 (`config.py`). Each one keeps its own blockchain in `data/<actor>.json`. |
| A web interface per node | `web.py`: the teacher has a form to publish a grade; every actor sees the grades it is allowed to read, the network status, its copy of the blockchain and its activity log. |
| One grade per student per course, never replaced | `Blockchain.add_transaction()` and `check_block()` refuse a second grade for the same (student, course), on every node. |
| Proof of work, difficulty 4; longest valid chain | `Block.proof_of_work()`: the hash must start with `0000`. Every node mines; the first one to find the block sends it, the others verify it and stop. `Node.sync()` adopts the longest **valid** chain. When two blocks are found at the same height, every node keeps the lower hash. |
| Language | Python (Flask, requests, cryptography). |

## Security: the three pillars

### Confidentiality: hybrid encryption (`crypto_utils.py`, `blockchain.create_grade`)
- The grade value (for example `14/20`) is encrypted with a random AES key (Fernet).
- That AES key is encrypted with the RSA public key of each authorized reader:
  **the student, the registrar and the teacher who published it**.
- The student and the course stay in clear text, so the dean can see that a grade
  was published, but nobody else can read its value.
- Each node holds only its own actor's private key, so the rights are enforced by
  cryptography, not only by the page: Sami's node has no way to decrypt Mohamed
  ElAmine's grade, and the dean's node cannot decrypt any grade.
- Every node verifies that a grade is encrypted for exactly these readers, otherwise it is refused.

### Integrity: hashes, chaining and signatures (`blockchain.py`)
- **Modification**: each block contains the hash of the previous block and its own
  hash. Changing any data in a block no longer matches its hash, and recomputing
  the hash breaks the link to the next block and the miner's signature. Every node
  checks its whole copy continuously: the page shows an **INTEGRITY ALERT** with
  the invalid block, and the other nodes **refuse** the modified chain.
- **Forgery or false author**: the teacher signs every grade with an RSA private key
  (encrypt-then-sign, so nodes check the signature without reading the grade). A
  grade claiming to be from the teacher but signed with another key is refused by
  every node, and only the teacher may publish grades.
- Each block is also signed by the node that mined it.

### Availability: replication and resynchronization (`node.py`)
- Every node has a complete copy of the blockchain and the network has no central
  server: if a node stops, the others keep publishing, mining and consulting.
- Each node checks the others every 5 seconds (shown as online or OFFLINE).
- A restarted node loads its saved copy, then downloads the blocks it missed:
  it adopts the longest valid chain of the network.

## Demonstration (screenshots of section 5)

The "Security tests" panel at the bottom of each page contains the tests.

1. **Confidentiality.** On the Teacher page, publish *Sami, Blockchain, 14*. Then open the same record on:
   - the Registrar page: it shows 14/20;
   - Sami's page: it shows 14/20;
   - Mohamed ElAmine's page: Sami's grade does not appear in his grades; his copy of the blockchain
     shows only "encrypted record (not for me)" and the ciphertext (a student sees nothing of the others);
   - the Dean's page: Sami / Blockchain is listed, but the value shows "not authorized".
2. **Integrity.**
   - On the Registrar page, use "Modify my copy" to change Sami's grade value to 20/20. The page shows the INTEGRITY ALERT and the block in red.
   - Click "Send my copy to the other nodes": every node answers REJECTED.
   - Optional: tick "recompute the proof of work". The block is still detected, because the teacher's signature no longer matches.
   - On Sami's page, "Send to the network" a grade that claims to come from the Teacher: every node refuses it (INVALID SIGNATURE).
   - "Repair" downloads the valid chain again.
3. **Availability.**
   - Close Sami's console window. The other pages show "Sami OFFLINE".
   - Publish a new grade: it is still mined and added by the other nodes.
   - Restart Sami's node with `python node.py --actor sami`. Its activity log shows "saved copy has N blocks", then "SYNCHRONIZED (N -> N+1 blocks)".

Take full-screen screenshots so that the Windows taskbar clock (date and time) is visible, as the subject requires.

## Files

| File | Content |
|---|---|
| `config.py` | Actors, ports, difficulty, courses |
| `crypto_utils.py` | RSA keys, signatures, hybrid encryption (digital envelope) |
| `blockchain.py` | Grade transactions, blocks, validation rules, chain |
| `node.py` | One node: mining, gossip, longest chain, API, security tests |
| `web.py` | Web interface of a node (what its actor can do and see) |
| `start_network.py` | Creates the keys and starts the 5 nodes |
| `make_render_secrets.py` | Prepares the secrets of the online deployment (private keys, passwords) |
| `../render.yaml` | Render Blueprint: the 5 online services |
| `screenshots/` | Screenshots of the demonstration |

## Limits

- All the nodes run on one computer and read public keys from the same `keys/` folder,
  which plays the role of a public key directory. In a real deployment each actor would
  keep its private key on its own machine, and the public keys would be certified (PKI).
- Private keys are stored without a password, to keep the demonstration simple.
- Who received a grade in which course is public by design: the dean must see it.
