# Lab 4: Distributed blockchain over HTTP (Flask)

In Lab 3 the nodes were threads in one Python process. Here **each node is an
independent Flask server** (its own process). Nodes communicate only through
HTTP REST requests, so they can run on several ports of one machine or on
several computers of a local network.

| | Lab 3 (threads) | Lab 4 (Flask + HTTP) |
|---|---|---|
| Node | Python thread | Flask server, independent process |
| Communication | shared memory | HTTP REST requests |
| Stopping the mining | `threading.Event` | the `/bloc_recu` endpoint |
| Scope | same process | several ports or machines |
| Consensus | shared object | longest valid chain rule |

> The Lab 4 sheet we received only contains this introduction. The endpoints
> below are our own design around the `/bloc_recu` endpoint it names.

## Files

| File | Purpose |
|---|---|
| `node.py` | one node: Block, Blockchain, network logic and the Flask API |
| `run_demo.py` | starts 3 nodes, runs the whole scenario and checks the result |
| `requirements.txt` | Flask, requests |

## How to run

### Automatic demo
```
pip install -r requirements.txt
python run_demo.py            # runs the scenario, then stops the nodes
python run_demo.py --keep     # keeps the nodes running for screenshots
```
Each node's log is written in `logs/node_X.log`. With `--keep`, open
http://127.0.0.1:5000, :5001, :5002, :5003 to see each node's dashboard.

### By hand (3 terminals)
```
python node.py --name A --port 5000
python node.py --name B --port 5001 --peers http://127.0.0.1:5000
python node.py --name C --port 5002 --peers http://127.0.0.1:5000
```
Then, in PowerShell:
```
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:5000/transaction -ContentType application/json -Body '{"sender":"Alice","data":"Alice sends 10 coins to Bob"}'
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:5000/mine/network
Invoke-RestMethod http://127.0.0.1:5001/chain
```

### On several computers (local network)
Use each computer's IP address, open the port in the firewall, and give the
same `--difficulty` everywhere:
```
PC 1:  python node.py --name A --port 5000 --advertise http://192.168.1.10:5000
PC 2:  python node.py --name B --port 5000 --advertise http://192.168.1.11:5000 --peers http://192.168.1.10:5000
```

## API

| Method | Endpoint | Role |
|---|---|---|
| GET | `/` | HTML dashboard of the node (refreshes every 3 s) |
| GET | `/chain` | the node's chain, its length and whether it is valid |
| GET | `/pending` | transactions waiting to be mined |
| GET | `/peers` | known nodes |
| GET | `/scores` | blocks mined per node, counted from the chain |
| POST | `/nodes/register` | `{"peers": [...]}`: connect to nodes; they also learn each other (full mesh) |
| GET/POST | `/nodes/resolve` | longest chain rule: adopt the longest valid chain among the peers |
| POST | `/transaction` | `{"sender": "...", "data": "..."}`: new transaction, propagated to all peers |
| POST | `/mine` | mine the pending transactions on this node |
| POST | `/mine/network` | ask every node to mine at the same time (the competition of Lab 3) |
| POST | `/bloc_recu` | receive a block mined by a peer: validate, append, **stop our own mining** |

## How it works

- **Transactions** are sent to any node and propagated (gossip): a node that
  receives a new transaction forwards it to its peers, duplicates are ignored by id.
- **Mining**: each node builds a block with its pending transactions plus a
  reward transaction for itself, and searches the nonce. The mining loop checks
  a stop flag at every attempt.
- **`/bloc_recu`** replaces the `threading.Event`: when a node finds a block it
  POSTs it to every peer. A peer checks the index, the link to its last block,
  the hash and the proof of work. If everything is correct, it appends the block
  and sets its stop flag, so its own mining stops at once.
- **Longest chain rule**: if a block does not fit (the node is behind or on
  another branch), the node downloads its peers' chains (`/chain`) and adopts the
  longest valid one. A node that joins late does the same at start-up.
- **Forks**: two nodes can find a block at the same height before hearing of
  each other (this happened often in our tests at difficulty 4). Both blocks are
  valid; every node keeps the one with the **lowest hash**, so all nodes agree.
  Transactions of the dropped block go back to the pending list.
- **Scores** are counted from the chain (the `miner` field of each block), so
  every node computes the same scores.
- **Genesis block**: fixed content and timestamp, identical on every node.

## Results (one run, difficulty 5)

```
-> POST http://127.0.0.1:5001/mine/network  (all nodes mine at the same time)
   node A: stopped mining after 3.391s: received the block of B on /bloc_recu
   node B: found a valid block (nonce 1935282, 3.393s)
   node C: stopped mining after 3.578s: received the block of B on /bloc_recu
   WINNER of block 3 (kept by every node): node B

Attack 1: block without proof of work
   HTTP 409: the hash does not start with 5 zeros (no proof of work)
Attack 2: correctly mined block, modified after mining
   HTTP 409: the hash does not match the block content (block was modified)

Node D chain length: 6 (it downloaded the longest valid chain)

[OK] all nodes have the same length: {'A': 6, 'B': 6, 'C': 6, 'D': 6}
[OK] all nodes have the same last block
[OK] all chains are valid
[OK] sum of scores {'B': 1, 'C': 4} = 5 = mined blocks without genesis (5)
[OK] no forged transaction was accepted
```

## Report

The full report is `Lab4_Report.pdf`: each question of the lab sheet, our code, the real outputs and screenshots, and our answers.
The screenshots are also in `screenshots/` (node dashboards).
