# Lab 3: Distributed blockchain (threads)

Three nodes, each with its own copy of the blockchain. For every transaction,
all nodes mine in parallel (one thread each). The first to find a valid hash
stops the others with a shared `threading.Event`, adds the block, earns the
reward (+1 score) and shares its chain; the longest valid chain wins.

## How to run

```
python blockchain_distribuee.py
```

Only the Python standard library is used. Difficulty is 4 (`DIFFICULTÉ`).

## Implementation (names follow the lab sheet)

**`Bloc`**: `index`, `horodatage`, `données`, `hachage_précédent`, `nonce`, `hachage`.
- `calculer_hachage()`: SHA-256 of all the fields.
- `proof_of_work(difficulté, stop_event)`: increases the nonce until the hash
  starts with `difficulté` zeros; checks `stop_event` at every attempt and
  returns `None` if another node has already won.

**`Blockchain`**: `chaîne`, `transactions_en_attente`, `ajouter_transaction()`,
`ajouter_bloc()` (adds the block and empties the pending list), `valide()`
(checks hashes, links and proof of work). The genesis block has a fixed
timestamp so every node creates exactly the same one.

**`Node`**: `nom`, its own `blockchain`, `noeuds_connectés`, `score`.
- `connecter_a_noeud()`: adds a peer.
- `partager_blockchain()`: if its chain is longer and valid, it gives a
  **copy** to each peer (`copy.deepcopy`). With `noeud.blockchain = self.blockchain`
  all nodes would share one object, which is not decentralized.
- `miner(stop_event, résultat)`: builds a block with the pending transactions
  plus a reward line for itself, runs the proof of work, and if it finds the
  hash first: sets `stop_event`, stores the block and itself in `résultat`.
  A lock guarantees a single winner if two threads finish at the same moment.
- `ajouter_et_miner_transaction(données)`: sends the transaction to every node,
  starts one mining thread per node, waits for them (`join()`), then the winner
  gets +1, adds the block and shares its chain.

## Results (one run)

The winner changes from run to run: it is a real race.

```
--- Nœud A soumet : Alice envoie 10 jetons à Bob
Nœud B a miné le bloc : 1 (nonce 29650)
...
Scores finaux :
  Nœud A : 1 bloc(s) miné(s)
  Nœud B : 4 bloc(s) miné(s)
  Nœud C : 1 bloc(s) miné(s)

Vérifications :
  [OK] Toutes les chaînes ont la même longueur : [7, 7, 7]
  [OK] Toutes les blockchains sont valides
  [OK] Tous les nœuds ont le même dernier bloc
  [OK] Somme des scores (6) = nombre de blocs minés hors genèse (6)
```

A final test modifies block 1 in node B's copy: node B's chain becomes invalid
while node A's copy stays valid, which shows that each node holds its own copy.

## Limits (motivation for Lab 4)

All nodes live in one Python process and share memory; the "network" is a
list of Python objects and the stop signal is a shared `threading.Event`.
Because of Python's GIL the threads take turns rather than running truly in
parallel. Lab 4 replaces this with real processes talking over HTTP.

## Report

The full report is `Lab3_Report.pdf`: each question of the lab sheet, our code, the real outputs and screenshots, and our answers.
