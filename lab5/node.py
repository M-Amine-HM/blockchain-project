"""
Lab 5 - Lab 4 distributed blockchain + confidentiality and signatures.

Same network as Lab 4 (one Flask server per node, HTTP between nodes,
/bloc_recu, longest chain rule). The changes are marked "LAB 5":

- Transactions carry student transcripts, encrypted with the hybrid method
  (AES for the data, RSA for the AES key of each recipient), see transactions.py.
- Each user signs its transactions with its RSA private key. A node verifies
  the signature before accepting a transaction, and again for every
  transaction of a block received from a peer before validating the block.
- Each node has its own RSA key pair (cles/node_<name>_*.pem) and signs the
  blocks it mines; the other nodes verify this signature too.

Public keys are read from the cles/ folder, which plays the role of the public
key directory. On several computers, copy the *_publique.pem files to each one.

Start a node:
    python node.py --name A --port 5000
    python node.py --name B --port 5001 --peers http://127.0.0.1:5000
"""
import argparse
import hashlib
import html
import json
import logging
import threading
import time
import uuid

import requests
from flask import Flask, jsonify, request

# LAB 5: cryptography
from crypto_outils import (charger_cle_privee, charger_cle_publique, cle_existe, generer_paire_rsa,
                           signer, verifier_signature)
from transactions import check_transaction

DEFAULT_DIFFICULTY = 4
HTTP_TIMEOUT = 5          # seconds, for short requests between nodes
MINING_TIMEOUT = 600      # seconds, when a node asks its peers to mine


# ---------------------------------------------------------------------------
# Block and Blockchain (same ideas as Labs 2 and 3, plus conversion to JSON)
# ---------------------------------------------------------------------------
class Block:
    def __init__(self, index, transactions, previous_hash, miner, timestamp=None, nonce=0):
        self.index = index
        self.transactions = transactions        # list of transaction dicts
        self.previous_hash = previous_hash
        self.miner = miner                      # node that mined the block (gets the reward)
        self.timestamp = time.time() if timestamp is None else timestamp
        self.nonce = nonce
        self.hash = self.calculate_hash()
        self.signature = None                   # LAB 5: miner's RSA signature of the hash

    def header(self):
        # Every field except the nonce, in a fixed order, so all nodes compute the same hash
        return json.dumps({
            "index": self.index,
            "transactions": self.transactions,
            "previous_hash": self.previous_hash,
            "miner": self.miner,
            "timestamp": self.timestamp,
        }, sort_keys=True)

    def calculate_hash(self, header=None):
        header = header or self.header()
        return hashlib.sha256(f"{header}{self.nonce}".encode()).hexdigest()

    def proof_of_work(self, difficulty, stop_event):
        """Increase the nonce until the hash starts with `difficulty` zeros.
        Returns the hash, or None as soon as stop_event is set (another node won)."""
        header = self.header()  # computed once: only the nonce changes
        target = "0" * difficulty
        while not self.hash.startswith(target):
            if stop_event.is_set():
                return None
            self.nonce += 1
            self.hash = self.calculate_hash(header)
        return self.hash

    def to_dict(self):
        return {
            "index": self.index,
            "transactions": self.transactions,
            "previous_hash": self.previous_hash,
            "miner": self.miner,
            "timestamp": self.timestamp,
            "nonce": self.nonce,
            "hash": self.hash,
            "signature": self.signature,
        }

    @staticmethod
    def from_dict(data):
        block = Block(data["index"], data["transactions"], data["previous_hash"],
                      data["miner"], data["timestamp"], data["nonce"])
        block.hash = data["hash"]  # keep the hash as received: validation recomputes it
        block.signature = data.get("signature")
        return block


class Blockchain:
    def __init__(self, difficulty):
        self.difficulty = difficulty
        self.chain = [self.genesis_block()]
        self.pending = []           # transactions not yet in a block

    @staticmethod
    def genesis_block():
        # Fixed content and timestamp: every node creates exactly the same genesis block
        return Block(0, [], "0", miner="genesis", timestamp=0)

    @property
    def last_block(self):
        return self.chain[-1]

    def check_block(self, block, previous):
        """Return None if `block` can follow `previous`, otherwise the reason why not."""
        if block.index != previous.index + 1:
            return f"wrong index {block.index} (expected {previous.index + 1})"
        if block.previous_hash != previous.hash:
            return "previous_hash does not match the hash of the last block"
        if block.hash != block.calculate_hash():
            return "the hash does not match the block content (block was modified)"
        if not block.hash.startswith("0" * self.difficulty):
            return f"the hash does not start with {self.difficulty} zeros (no proof of work)"
        rewards = [t for t in block.transactions if t.get("type") == "reward"]
        if len(rewards) > 1 or (rewards and rewards[0].get("to") != block.miner):
            return "invalid reward transaction"
        # LAB 5: the block must be signed by the node that mined it
        try:
            miner_key = charger_cle_publique(f"node_{block.miner}")
        except FileNotFoundError:
            return f"unknown miner {block.miner!r} (no public key)"
        if not block.signature or not verifier_signature(miner_key, block.hash, block.signature):
            return f"INVALID SIGNATURE of the miner {block.miner!r}"
        # LAB 5: every transaction must carry a valid signature of its sender
        for tx in block.transactions:
            if tx.get("type") == "reward":
                continue
            reason = check_transaction(tx)
            if reason:
                return f"transaction {tx.get('id', '?')[:8]}: {reason}"
        return None

    def check_chain(self, chain):
        """Return None if the whole chain is valid, otherwise the reason why not."""
        if not chain or chain[0].to_dict() != self.genesis_block().to_dict():
            return "different genesis block"
        for previous, block in zip(chain, chain[1:]):
            reason = self.check_block(block, previous)
            if reason:
                return f"block {block.index}: {reason}"
        return None

    def is_valid(self):
        return self.check_chain(self.chain) is None

    def ids_in_chain(self, chain=None):
        return {tx["id"] for block in (chain or self.chain) for tx in block.transactions}

    def add_transaction(self, transaction):
        known = self.ids_in_chain() | {tx["id"] for tx in self.pending}
        if transaction["id"] in known:
            return False
        self.pending.append(transaction)
        return True

    def add_block(self, block):
        self.chain.append(block)
        included = {tx["id"] for tx in block.transactions}
        self.pending = [tx for tx in self.pending if tx["id"] not in included]

    def replace_last_block(self, block):
        """Fork at the same height: swap our last block for `block`.
        The transactions of our block go back to pending (rewards are dropped)."""
        old = self.chain.pop()
        self.pending = [tx for tx in old.transactions if tx.get("type") != "reward"] + self.pending
        self.add_block(block)
        seen, unique = set(), []
        for tx in self.pending:
            if tx["id"] not in seen:
                seen.add(tx["id"])
                unique.append(tx)
        self.pending = unique

    def replace_chain(self, new_chain):
        # Transactions of our own blocks that are not in the new chain go back to pending
        in_new_chain = self.ids_in_chain(new_chain)
        orphans = [tx for block in self.chain for tx in block.transactions
                   if tx.get("type") != "reward" and tx["id"] not in in_new_chain]
        self.chain = new_chain
        pending_ids = set()
        merged = []
        for tx in orphans + self.pending:
            if tx["id"] not in in_new_chain and tx["id"] not in pending_ids:
                pending_ids.add(tx["id"])
                merged.append(tx)
        self.pending = merged


# ---------------------------------------------------------------------------
# Node: the blockchain plus the network logic
# ---------------------------------------------------------------------------
class Node:
    def __init__(self, name, address, difficulty):
        self.name = name
        self.address = address.rstrip("/")
        self.blockchain = Blockchain(difficulty)
        self.peers = set()                      # addresses of the other nodes
        self.lock = threading.RLock()           # requests are served by several threads
        self.stop_mining = threading.Event()    # set when a block from a peer is accepted
        self.mining = False
        # LAB 5: the node's own RSA key pair, used to sign the blocks it mines
        self.key_name = f"node_{name}"
        if not cle_existe(self.key_name):
            generer_paire_rsa(self.key_name)
        self.private_key = charger_cle_privee(self.key_name)

    def log(self, message):
        print(f"[{time.strftime('%H:%M:%S')}] [{self.name}] {message}", flush=True)

    # ----- peers ---------------------------------------------------------
    def join(self, peer):
        """Connect to `peer`, then to the peers it knows (builds a full mesh)."""
        peer = peer.rstrip("/")
        with self.lock:
            if not peer or peer == self.address or peer in self.peers:
                return
            self.peers.add(peer)
        self.log(f"connected to {peer}")
        try:
            reply = requests.post(f"{peer}/nodes/register", json={"peers": [self.address]},
                                  timeout=HTTP_TIMEOUT).json()
        except (requests.RequestException, ValueError) as error:
            self.log(f"could not reach {peer}: {error}")
            return
        for other in reply.get("peers", []):
            self.join(other)

    def broadcast(self, path, payload, timeout=HTTP_TIMEOUT):
        """POST `payload` to every peer in parallel. Returns {peer: json reply or error}."""
        replies = {}

        def send(peer):
            try:
                replies[peer] = requests.post(peer + path, json=payload, timeout=timeout).json()
            except (requests.RequestException, ValueError) as error:
                replies[peer] = {"status": "unreachable", "error": str(error)}

        threads = [threading.Thread(target=send, args=(peer,)) for peer in list(self.peers)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        return replies

    # ----- transactions --------------------------------------------------
    def receive_transaction(self, transaction):
        """Returns (added, reason). LAB 5: the signature is checked before anything else."""
        reason = check_transaction(transaction)
        if reason:
            self.log(f"REJECTED transaction {str(transaction.get('id'))[:8]} "
                     f"from {transaction.get('sender')!r}: {reason}")
            return False, reason
        with self.lock:
            added = self.blockchain.add_transaction(transaction)
        if added:
            self.log(f"new transaction {transaction['id'][:8]}: signature of {transaction['sender']!r} OK, "
                     f"encrypted transcript for {transaction['recipients']}")
            # Gossip: pass it on; peers that already know it ignore it
            self.broadcast("/transaction", {"transaction": transaction})
        return added, None

    # ----- mining --------------------------------------------------------
    def mine(self):
        with self.lock:
            if self.mining:
                return {"node": self.name, "status": "busy"}
            if not self.blockchain.pending:
                return {"node": self.name, "status": "nothing_to_mine"}
            self.mining = True
            self.stop_mining.clear()
            last = self.blockchain.last_block
            reward = {"id": str(uuid.uuid4()), "type": "reward", "sender": "network",
                      "to": self.name, "data": f"Reward: 1 coin to {self.name}",
                      "timestamp": time.time()}
            block = Block(last.index + 1, list(self.blockchain.pending) + [reward], last.hash, self.name)

        self.log(f"mining block {block.index} ({len(block.transactions) - 1} transaction(s), "
                 f"difficulty {self.blockchain.difficulty})...")
        start = time.time()
        found = block.proof_of_work(self.blockchain.difficulty, self.stop_mining)
        seconds = time.time() - start
        if found is not None:
            block.signature = signer(self.private_key, block.hash)  # LAB 5: sign the mined block

        with self.lock:
            self.mining = False
            # We win only if nobody added a block in the meantime
            won = found is not None and self.blockchain.last_block.hash == block.previous_hash
            if won:
                self.blockchain.add_block(block)
            chain = self.blockchain.chain

        if not won:
            winner = chain[block.index].miner if len(chain) > block.index else "another node"
            self.log(f"stopped mining block {block.index} after {seconds:.2f}s: {winner} found it first")
            return {"node": self.name, "status": "lost", "index": block.index,
                    "winner": winner, "seconds": round(seconds, 3)}

        self.log(f"MINED block {block.index} in {seconds:.2f}s (nonce {block.nonce}), sending it to peers")
        replies = self.broadcast("/bloc_recu", {"block": block.to_dict(), "sender": self.name})
        return {"node": self.name, "status": "won", "index": block.index, "nonce": block.nonce,
                "hash": block.hash, "seconds": round(seconds, 3),
                "peers": {peer: reply.get("status") for peer, reply in replies.items()}}

    def mine_network(self):
        """Ask every node (this one and its peers) to mine at the same time."""
        results = {}

        def local():
            results[self.address] = self.mine()

        thread = threading.Thread(target=local)
        thread.start()
        remote = self.broadcast("/mine", {}, timeout=MINING_TIMEOUT)
        thread.join()
        results.update(remote)
        # Several nodes may have found a block (fork); the winner is the one the network kept
        index = next((r["index"] for r in results.values() if r.get("status") in ("won", "lost")), None)
        with self.lock:
            chain = self.blockchain.chain
            winner = chain[index].miner if index is not None and index < len(chain) else None
        return {"winner": winner, "index": index, "results": results}

    # ----- blocks from peers --------------------------------------------
    def receive_block(self, data, sender):
        block = Block.from_dict(data)
        with self.lock:
            last = self.blockchain.last_block
            if (block.index == last.index and block.hash != last.hash
                    and block.previous_hash == last.previous_hash):
                # Fork: two nodes found a block at the same height before hearing of each other.
                # Deterministic tie-break so that every node keeps the same block: lowest hash wins.
                if block.hash > last.hash:
                    self.log(f"fork at block {block.index}: kept the block of {last.miner} (lower hash than {block.miner}'s)")
                    return {"status": "rejected", "reason": "fork: the block we have has a lower hash"}
                reason = self.blockchain.check_block(block, self.blockchain.chain[-2])
                if reason:
                    self.log(f"REJECTED block {block.index} from {sender}: {reason}")
                    return {"status": "rejected", "reason": reason}
                self.blockchain.replace_last_block(block)
                self.log(f"fork at block {block.index}: replaced my block with {block.miner}'s (lower hash)")
                return {"status": "accepted", "fork": True}
            if block.index <= last.index:
                if self.blockchain.chain[block.index].hash == block.hash:
                    return {"status": "known"}
                self.log(f"rejected block {block.index} from {sender}: we already have a block at this height")
                return {"status": "rejected", "reason": "stale block"}
            if block.index == last.index + 1:
                reason = self.blockchain.check_block(block, last)
                if reason is None:
                    self.blockchain.add_block(block)
                    self.stop_mining.set()  # replaces the threading.Event of Lab 3
                    self.log(f"accepted block {block.index} mined by {block.miner} (from {sender}), "
                             f"stopping my mining")
                    accepted = True
                elif "previous_hash" not in reason:
                    self.log(f"REJECTED block {block.index} from {sender}: {reason}")
                    return {"status": "rejected", "reason": reason}
                else:
                    accepted = False    # it follows a different chain: check who is longer
            else:
                accepted = False        # we are behind: check who is longer

        if accepted:
            # Gossip in the background so the sender gets its answer immediately
            threading.Thread(target=self.broadcast, daemon=True,
                             args=("/bloc_recu", {"block": data, "sender": self.name})).start()
            return {"status": "accepted"}

        replaced = self.resolve_conflicts()
        if replaced:
            return {"status": "synced"}
        self.log(f"REJECTED block {block.index} from {sender}: it does not extend a longer valid chain")
        return {"status": "rejected", "reason": "does not extend a longer valid chain"}

    def resolve_conflicts(self):
        """Longest chain rule: adopt the longest valid chain among the peers."""
        best, best_peer = None, None
        for peer in list(self.peers):
            try:
                data = requests.get(f"{peer}/chain", timeout=HTTP_TIMEOUT).json()
                chain = [Block.from_dict(b) for b in data["chain"]]
            except (requests.RequestException, ValueError, KeyError):
                continue
            current = len(best) if best else len(self.blockchain.chain)
            if len(chain) > current and self.blockchain.check_chain(chain) is None:
                best, best_peer = chain, peer
        if not best:
            return False
        with self.lock:
            if len(best) <= len(self.blockchain.chain):
                return False
            self.blockchain.replace_chain(best)
            self.stop_mining.set()
        self.log(f"replaced my chain with the longer chain of {best_peer} (length {len(best)})")
        return True

    # ----- state ---------------------------------------------------------
    def scores(self):
        result = {}
        for block in self.blockchain.chain[1:]:
            result[block.miner] = result.get(block.miner, 0) + 1
        return result


# ---------------------------------------------------------------------------
# HTTP API
# ---------------------------------------------------------------------------
def create_app(node):
    app = Flask(__name__)

    @app.get("/")
    def dashboard():
        return render_dashboard(node)

    @app.get("/chain")
    def chain():
        with node.lock:
            blocks = [b.to_dict() for b in node.blockchain.chain]
            reason = node.blockchain.check_chain(node.blockchain.chain)
        return jsonify({"node": node.name, "length": len(blocks), "valid": reason is None,
                        "difficulty": node.blockchain.difficulty, "chain": blocks})

    @app.get("/pending")
    def pending():
        return jsonify({"node": node.name, "pending": node.blockchain.pending})

    @app.get("/peers")
    def peers():
        return jsonify({"node": node.name, "peers": sorted(node.peers)})

    @app.get("/scores")
    def scores():
        return jsonify({"node": node.name, "scores": node.scores()})

    @app.post("/nodes/register")
    def register():
        # Body: {"peers": ["http://127.0.0.1:5001", ...]}
        for peer in (request.get_json(silent=True) or {}).get("peers", []):
            node.join(peer)
        return jsonify({"node": node.name, "peers": sorted(node.peers | {node.address})})

    @app.route("/nodes/resolve", methods=["GET", "POST"])
    def resolve():
        replaced = node.resolve_conflicts()
        return jsonify({"node": node.name, "replaced": replaced,
                        "length": len(node.blockchain.chain)})

    @app.post("/transaction")
    def transaction():
        # LAB 5: only signed transactions, built by client.py: {"transaction": {...}}
        tx = (request.get_json(silent=True) or {}).get("transaction")
        if not isinstance(tx, dict):
            return jsonify({"error": "field 'transaction' is required"}), 400
        added, reason = node.receive_transaction(tx)
        if reason:
            return jsonify({"node": node.name, "status": "rejected", "reason": reason}), 400
        return jsonify({"node": node.name, "status": "added" if added else "known", "id": tx["id"]}), \
            (201 if added else 200)

    @app.post("/mine")
    def mine():
        return jsonify(node.mine())

    @app.post("/mine/network")
    def mine_network():
        return jsonify(node.mine_network())

    @app.post("/bloc_recu")
    def bloc_recu():
        body = request.get_json(silent=True) or {}
        if "block" not in body:
            return jsonify({"error": "field 'block' is required"}), 400
        try:
            result = node.receive_block(body["block"], body.get("sender", "unknown"))
        except (KeyError, TypeError) as error:
            return jsonify({"status": "rejected", "reason": f"malformed block: {error}"}), 400
        return jsonify(result), (409 if result["status"] == "rejected" else 200)

    return app


def describe(tx):
    # LAB 5: what anybody can see of a transaction: metadata and ciphertext only
    if tx.get("type") == "reward":
        return html.escape(tx["data"])
    return (f"<b>transcript</b> {html.escape(tx['sender'])} &rarr; {html.escape(', '.join(tx['recipients']))}"
            f"<br><code>{html.escape(tx['envelope']['donnees'][:48])}...</code> (signed)")


def render_dashboard(node):
    with node.lock:
        blocks = list(node.blockchain.chain)
        pending = list(node.blockchain.pending)
        valid = node.blockchain.is_valid()
    rows = "".join(
        f"<tr><td>{b.index}</td><td>{html.escape(b.miner)}</td><td>{b.nonce}</td>"
        f"<td><code>{b.hash[:20]}...</code></td><td><code>{b.previous_hash[:20]}...</code></td>"
        f"<td>{'<br>'.join(describe(t) for t in b.transactions)}</td></tr>"
        for b in blocks)
    pending_items = "".join(f"<li>{describe(t)}</li>" for t in pending) or "<li>none</li>"
    peer_items = "".join(f"<li><a href='{p}'>{p}</a></li>" for p in sorted(node.peers)) or "<li>none</li>"
    score_items = "".join(f"<li>{html.escape(k)}: {v}</li>" for k, v in node.scores().items()) or "<li>none</li>"
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><meta http-equiv="refresh" content="3">
<title>Node {html.escape(node.name)}</title>
<style>body{{font-family:system-ui,sans-serif;margin:24px;color:#1f2937}}
table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #d1d5db;padding:6px;text-align:left;
vertical-align:top;font-size:14px}}th{{background:#f3f4f6}}.ok{{color:#047857}}.ko{{color:#b91c1c}}
.grid{{display:flex;gap:48px}}</style></head><body>
<h1>Node {html.escape(node.name)} <small>{node.address}</small></h1>
<p>Difficulty {node.blockchain.difficulty} &middot; length {len(blocks)} &middot;
<b class="{'ok' if valid else 'ko'}">{'valid chain' if valid else 'INVALID chain'}</b>
&middot; {'mining...' if node.mining else 'idle'}</p>
<div class="grid"><div><h3>Peers</h3><ul>{peer_items}</ul></div>
<div><h3>Scores</h3><ul>{score_items}</ul></div>
<div><h3>Pending transactions</h3><ul>{pending_items}</ul></div></div>
<h3>Blockchain</h3><table><tr><th>#</th><th>Miner</th><th>Nonce</th><th>Hash</th><th>Previous hash</th>
<th>Transactions</th></tr>{rows}</table></body></html>"""


def main():
    parser = argparse.ArgumentParser(description="Start one blockchain node (Flask server).")
    parser.add_argument("--name", required=True, help="node name, e.g. A")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--bind", default="0.0.0.0", help="interface to listen on")
    parser.add_argument("--advertise", help="address other nodes use to reach this one "
                                            "(default http://127.0.0.1:PORT)")
    parser.add_argument("--peers", default="", help="comma-separated addresses of nodes to join")
    parser.add_argument("--difficulty", type=int, default=DEFAULT_DIFFICULTY,
                        help="must be the same on every node")
    args = parser.parse_args()

    address = args.advertise or f"http://127.0.0.1:{args.port}"
    node = Node(args.name, address, args.difficulty)
    app = create_app(node)
    logging.getLogger("werkzeug").setLevel(logging.ERROR)  # hide the access log

    def join_network():
        time.sleep(1)  # let the server start first
        for peer in filter(None, (p.strip() for p in args.peers.split(","))):
            node.join(peer)
        if node.peers:
            node.resolve_conflicts()

    threading.Thread(target=join_network, daemon=True).start()
    node.log(f"listening on {address} (difficulty {args.difficulty})")
    app.run(host=args.bind, port=args.port, threaded=True)


if __name__ == "__main__":
    main()
