# Lab 5: Confidentiality and signatures on the Lab 4 blockchain

Our Lab 4 network (one Flask server per node) now stores **student
transcripts** that only their recipients can read, and every transaction and
block is **signed**.

## Files

| File | Purpose |
|---|---|
| `crypto_outils.py` | crypto tools used by the examples and the project (Fernet/AES, RSA-OAEP, RSA-PSS signatures, digital envelope) |
| `etape2_symetrique.py`, `etape3_asymetrique.py`, `etape4_hybride.py` | the three provided examples, unchanged |
| `transactions.py` | building, signing, checking and reading transcript transactions |
| `node.py` | the Lab 4 node with the Lab 5 changes (marked `# LAB 5`) |
| `client.py` | user tool: create keys, send a transcript, read transcripts, show a block |
| `run_demo.py` | runs the whole scenario and prints the 5 required proofs |
| `data/releve_*.json` | sample transcripts |
| `cles/` | generated RSA keys (not committed: it contains private keys) |

## How to run

```
pip install -r requirements.txt
python etape2_symetrique.py      # the three examples
python etape3_asymetrique.py
python etape4_hybride.py
python run_demo.py               # the project: 3 nodes + the 5 proofs
python run_demo.py --keep        # same, and keep the nodes running (dashboards on :5000-:5002)
```

By hand, with nodes started as in Lab 4:
```
python client.py keys scolarite ali sarra
python client.py send --sender scolarite --recipients ali scolarite --file data/releve_ali.json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:5000/mine/network
python client.py block --index 1
python client.py read --user ali
python client.py read --user ali --key cles/sarra_privee.pem
```

## 1. Protected data

The application stores the transcripts of students, published by the school
office (`scolarite`): grades per subject, average, rank and comments. These are
personal data: on a blockchain every node keeps a copy forever, so in clear text
any node operator or student could read everybody's grades.

| Data | Visibility | Why |
|---|---|---|
| Transcript content (grades, average, rank, comment) | **encrypted** | personal and confidential |
| Sender, list of recipients, id, timestamp | public | the network needs them to check signatures and deliver; they reveal who received a transcript, not its content |
| Signatures, hashes, nonces, miner, reward | public | needed by every node to validate |

## 2. Chosen method: hybrid encryption + signatures

**Encryption: hybrid (digital envelope).**
- *Symmetric only* (`etape2`): fast and with no size limit, but the secret key
  must be sent to each student, and anyone intercepting it can read everything.
- *RSA only* (`etape3`): no secret to exchange, but RSA-2048 encrypts at most
  ~190 bytes, and a transcript is about 280 bytes.
- *Hybrid* (`etape4`): the transcript is encrypted once with a random AES key
  (Fernet), and this small key is encrypted with the **RSA public key of each
  recipient** (the student and the school, which keeps a copy). No secret ever
  travels in clear, size does not matter, and there can be several recipients.

**Signatures: RSA-PSS with SHA-256.**
- Every user and every node has its own RSA key pair.
- The school signs each transaction with its private key. The signature covers
  every field, including the **encrypted** envelope (encrypt-then-sign), so the
  nodes can verify it without being able to read the transcript.
- Each node checks the signature **when it receives the transaction**, and again
  for every transaction of a block received from a peer **before validating
  the block**. Only `scolarite` is allowed to issue transcripts.
- The node that mines a block signs its hash; the other nodes check this
  signature too, so nobody can publish a block in another node's name.
- Public keys are read from the `cles/` folder, which acts as the public key
  directory (on several computers, copy the `*_publique.pem` files; in
  production this would be a PKI with certificates).

## 3. Changes made to the Lab 4 project

| Where | Change |
|---|---|
| `crypto_outils.py` (new) | the crypto functions expected by the examples |
| `transactions.py` (new) | transcript transaction format; `create_transcript_transaction()` encrypts and signs; `check_transaction()` verifies the sender's signature, the issuer's right and the envelope; `read_transaction()` decrypts |
| `node.py`, `Block` | new `signature` field (miner's signature of the hash), kept out of the hash |
| `node.py`, `Blockchain.check_block()` | also verifies the miner's signature and the signature of every transaction |
| `node.py`, `Node.__init__()` | each node creates or loads its RSA key pair `cles/node_<name>_*.pem` |
| `node.py`, `Node.receive_transaction()` | rejects a transaction whose signature is invalid, before storing or forwarding it |
| `node.py`, `Node.mine()` | signs the block after the proof of work |
| `node.py`, `/transaction` | only accepts signed transactions (400 with the reason otherwise) |
| `node.py`, dashboard | shows sender → recipients and the ciphertext, never the content |
| `client.py` (new) | the user side: keys, encrypt + sign + send, decrypt |

## 4. Results: the 5 required proofs (from `run_demo.py`)

**Proof 1: encrypted data in a block** (block 1 as stored on node C, shortened):
```
"transactions": [{
  "type": "transcript", "sender": "scolarite", "recipients": ["ali", "scolarite"],
  "envelope": {
    "donnees": "gAAAAABrHPcxi9v6BFEshZzvtJLUHtENeb9g7VJUGfy5CtQuBISlZ6uOPuSA...",
    "cles": {"ali": "PIvhtgkOaOGHptLGjQtacBWeIHU9SCBM0jSiXSavdIuh...",
             "scolarite": "qC/K2hgm4xthYIq6LhVLa0DMNSOqnUIBp28oE49l5QJh..."}},
  "signature": "PG7Tpk2wkJ7pz5s6TBRKoa0NqiwSbHNQGhBM44ouC4nPkjEM..."}, ...]
```

**Proof 2: decryption by the authorized person**
```
ali reads the blockchain of http://127.0.0.1:5002 with the key cles/ali_privee.pem
  block 1, transaction d02b9220: scolarite -> ['ali', 'scolarite'], signature VALID
  DECRYPTED: {"etudiant": "Ali", ..., "moyenne": 14.5, "rang": 7, ...}
  block 1, transaction c3dc0adf: scolarite -> ['sarra', 'scolarite'], signature VALID
  ali is not a recipient: only the ciphertext is visible (gAAAAABrHPcxmZnN...)
```

**Proof 3: failed decryption with a wrong key**
```
Sarra tries to open the AES key reserved for Ali, using HER private key:
   DECRYPTION FAILED: RSA refuses, this AES key was encrypted for Ali's public key
python client.py read --user ali --key cles/sarra_privee.pem
   DECRYPTION FAILED: wrong private key
```

**Proof 4: verified signatures**
```
signature of the transcript by 'scolarite', checked with cles/scolarite_publique.pem: VALID
signature of block 1 by its miner node A: VALID
```

**Proof 5: rejected signatures**
```
a) Sarra adds herself to the recipients of a signed transaction:
   HTTP 400: INVALID SIGNATURE: not signed by 'scolarite' or modified after signing
b) Sarra signs a fake transcript with her key, pretending to be the school:
   HTTP 400: INVALID SIGNATURE: not signed by 'scolarite' or modified after signing
c) The same fake transcript, honestly signed as 'sarra':
   HTTP 400: 'sarra' is not allowed to issue transcripts
d) A mined block in the name of node A, signed with Sarra's key:
   HTTP 409: INVALID SIGNATURE of the miner 'A'
```

Finally, all nodes have the same chain and every chain is valid (hashes, proof
of work, miner signatures and transaction signatures).

## Report

The full report is `Lab5_Report.pdf`: each question of the lab sheet, our code, the real outputs and screenshots, and our answers.
The screenshots are also in `screenshots/` (node dashboards).

## Limits

- The recipients list is public: it shows who received a transcript (not the grades).
- Anything written on a blockchain stays forever: if a private key leaks, its
  old transcripts can be read. Key rotation does not re-encrypt the past.
- Private keys are stored unencrypted in `cles/` for the demo; in practice they
  would be protected by a password or a hardware token.
