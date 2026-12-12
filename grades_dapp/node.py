"""
One node of the decentralized grades application.

Each actor (teacher, students, registrar, dean) runs its own node:
    python node.py --actor sami

A node is a Flask server with:
- its own copy of the blockchain, saved in data/<actor>.json;
- its actor's RSA private key (to sign and to decrypt what the actor may read);
- a web interface for its actor (http://127.0.0.1:<port>/);
- an HTTP API used by the other nodes (/transaction, /block, /chain, /status ...).

Consensus: every node mines the pending grades (proof of work, difficulty 4). The first
node that finds a block sends it to the others, which verify it and stop mining.
When nodes disagree, they adopt the longest valid chain.
"""
import argparse
import hmac
import json
import logging
import os
import random
import threading
import time
from collections import deque

import requests
from flask import Flask, jsonify, redirect, request

import web
from blockchain import Block, Blockchain, check_block, check_chain, check_grade, create_grade
from config import ACTORS, COURSES, DATA_DIR, DIFFICULTY, address_of, name_of
from crypto_utils import create_keys, encrypt_with_key, envelope_key, has_private_key, load_private_key, sign

HTTP_TIMEOUT = 3      # seconds
SYNC_EVERY = 5        # seconds between two checks of the other nodes


class Node:
    def __init__(self, actor):
        self.actor = actor
        self.role = ACTORS[actor]["role"]
        self.address = address_of(actor)
        self.peers = {other: address_of(other) for other in ACTORS if other != actor}
        self.peer_online = {other: None for other in self.peers}   # None = not checked yet

        if not has_private_key(actor):
            if os.environ.get("NODE_URLS"):
                raise SystemExit(f"online deployment: set PRIVATE_KEY_B64 to the private key of {actor} "
                                 f"(see make_render_secrets.py)")
            create_keys(actor)
        self.private_key = load_private_key(actor)

        self.blockchain = Blockchain(DIFFICULTY)
        self.lock = threading.RLock()
        self.stop_mining = threading.Event()     # set when a block from another node is accepted
        self.work = threading.Event()            # set when there are grades to mine
        self.mining = False
        self.events = deque(maxlen=40)           # activity log shown on the page
        self.message = None                      # result of the last action, shown once
        self.version = 0                         # changes => the open web page reloads
        self.chain_file = DATA_DIR / f"{actor}.json"
        self.load()

    # ----- activity log, saving ---------------------------------------------
    def event(self, kind, text):
        """kind: info, ok, warn or alert."""
        print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] [{name_of(self.actor)}] {text}", flush=True)
        with self.lock:
            self.events.appendleft((time.time(), kind, text))
            self.version += 1

    def changed(self):
        with self.lock:
            self.version += 1
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            tmp = self.chain_file.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.blockchain.to_dict(), indent=1))
            tmp.replace(self.chain_file)

    def load(self):
        if not self.chain_file.exists():
            self.event("info", "node started with a new blockchain (genesis block only)")
            return
        self.blockchain.load_dict(json.loads(self.chain_file.read_text()))
        reason = self.blockchain.check()
        if reason:
            self.event("alert", f"node started: my saved copy is INVALID ({reason})")
        else:
            self.event("info", f"node started: my saved copy has {len(self.blockchain.chain)} blocks")

    # ----- network ---------------------------------------------------------
    def set_online(self, peer, online):
        previous = self.peer_online.get(peer)
        self.peer_online[peer] = online
        if previous is not None and previous != online:
            if online:
                self.event("ok", f"the node of {name_of(peer)} is back online")
            else:
                self.event("warn", f"the node of {name_of(peer)} is UNREACHABLE (stopped?)")
        elif previous is None:
            self.version += 1

    def post(self, peer, path, payload, timeout=HTTP_TIMEOUT):
        try:
            reply = requests.post(self.peers[peer] + path, json=payload, timeout=timeout)
            self.set_online(peer, True)
            return reply.json()
        except (requests.RequestException, ValueError):
            self.set_online(peer, False)
            return None

    def get(self, peer, path):
        try:
            reply = requests.get(self.peers[peer] + path, timeout=HTTP_TIMEOUT)
            self.set_online(peer, True)
            return reply.json()
        except (requests.RequestException, ValueError):
            self.set_online(peer, False)
            return None

    def broadcast(self, path, payload):
        """POST to every other node in parallel. Returns {peer: reply or None if unreachable}."""
        replies = {}

        def send(peer):
            replies[peer] = self.post(peer, path, payload)

        threads = [threading.Thread(target=send, args=(peer,)) for peer in self.peers]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        return replies

    def gossip(self, path, payload):
        threading.Thread(target=self.broadcast, args=(path, payload), daemon=True).start()

    # ----- grades ------------------------------------------------------------
    def publish(self, student, course, value):
        """Teacher only: create, encrypt and sign a grade, then send it to the network."""
        if self.role != "teacher":
            return "rejected", f"{name_of(self.actor)} is not allowed to publish grades"
        tx = create_grade(self.actor, self.private_key, student, course, value)
        return self.receive_transaction(tx, "this node")

    def receive_transaction(self, tx, source):
        """Every node verifies a grade before storing it or passing it on."""
        reason = check_grade(tx)
        if reason:
            self.event("alert", f"REFUSED a grade received from {source}: {reason}")
            return "rejected", reason
        with self.lock:
            status, reason = self.blockchain.add_transaction(tx)
        if status == "rejected":
            self.event("alert", f"REFUSED a grade received from {source}: {reason}")
        elif status == "added":
            if self.role == "student" and tx["student"] != self.actor:   # a student sees nothing of the others
                self.event("ok", f"new encrypted grade received (not for me, signature OK)")
            else:
                self.event("ok", f"new grade from {source}: {name_of(tx['student'])} / {tx['course']} "
                                 f"(signature of {name_of(tx['author'])} OK, value encrypted)")
            self.changed()
            self.work.set()
            self.gossip("/transaction", {"transaction": tx, "sender": self.actor})
        return status, reason

    # ----- mining ------------------------------------------------------------
    def miner_loop(self):
        while True:
            self.work.wait(timeout=2)
            self.work.clear()
            if not self.blockchain.pending:
                continue
            time.sleep(random.uniform(0.2, 3.0))   # nodes do not all start at the same instant
            self.mine()
            if self.blockchain.pending:
                self.work.set()

    def mine(self):
        with self.lock:
            if self.mining or not self.blockchain.pending or self.blockchain.check():
                return        # nothing to do, or our copy is invalid: never build on it
            self.mining = True
            self.stop_mining.clear()
            last = self.blockchain.last_block
            block = Block(last.index + 1, list(self.blockchain.pending), last.hash, self.actor)

        start = time.time()
        found = block.proof_of_work(DIFFICULTY, self.stop_mining)
        seconds = time.time() - start
        if found:
            block.signature = sign(self.private_key, block.hash)

        with self.lock:
            self.mining = False
            won = found is not None and self.blockchain.last_block.hash == block.previous_hash
            if won:
                self.blockchain.add_block(block)
        if not won:
            return
        self.changed()
        self.event("ok", f"MINED block {block.index} ({len(block.transactions)} grade(s), nonce {block.nonce}, "
                         f"{seconds:.2f}s), sent to the other nodes")
        self.broadcast("/block", {"block": block.to_dict(), "sender": self.actor})

    # ----- blocks from other nodes ------------------------------------------
    def receive_block(self, data, sender):
        block = Block.from_dict(data)
        with self.lock:
            chain = self.blockchain.chain
            last = chain[-1]
            if block.index == last.index and block.hash != last.hash and block.previous_hash == last.previous_hash:
                # Two nodes found a block at the same height: every node keeps the lowest hash
                if block.hash > last.hash:
                    return {"status": "rejected", "reason": "fork: we keep the block with the lower hash"}
                reason = check_block(block, chain[-2], self.blockchain.taken(chain[:-1]), DIFFICULTY)
                if reason:
                    self.event("alert", f"REFUSED block {block.index} from {name_of(sender)}: {reason}")
                    return {"status": "rejected", "reason": reason}
                self.blockchain.replace_last_block(block)
                self.stop_mining.set()
                self.changed()
                self.event("info", f"fork at block {block.index}: switched to the block of {name_of(block.miner)} "
                                   f"(lower hash, so every node keeps the same block)")
                self.gossip("/block", {"block": data, "sender": self.actor})
                return {"status": "accepted", "fork": True}
            elif block.index <= last.index:
                same = chain[block.index].hash == block.hash
                return {"status": "known" if same else "rejected",
                        "reason": None if same else "we already have a block at this height"}
            elif block.index == last.index + 1:
                reason = check_block(block, last, self.blockchain.taken(), DIFFICULTY)
                if reason and "previous_hash" not in reason:
                    self.event("alert", f"REFUSED block {block.index} from {name_of(sender)}: {reason}")
                    return {"status": "rejected", "reason": reason}
                accepted = reason is None
                if accepted:
                    self.blockchain.add_block(block)
                    self.stop_mining.set()
            else:
                accepted = False

        if accepted:
            self.changed()
            self.event("info", f"accepted block {block.index} mined by {name_of(block.miner)} "
                               f"(hash, proof of work and signatures verified)")
            self.gossip("/block", {"block": data, "sender": self.actor})
            return {"status": "accepted"}
        # The block follows a chain we do not have: are we behind?
        if self.sync():
            return {"status": "synced"}
        return {"status": "rejected", "reason": "does not extend a longer valid chain"}

    def sync(self, repair=False):
        """Longest chain rule: adopt the longest VALID chain of the other nodes if it is longer
        than ours. With repair=True (or if our copy is invalid), also replace an invalid copy."""
        with self.lock:
            my_length = len(self.blockchain.chain)
            my_reason = self.blockchain.check() if repair else None
        best, best_peer = None, None
        for peer in self.peers:
            status = self.get(peer, "/status")
            if not status:
                continue
            needed = len(best) if best else (0 if my_reason else my_length)
            if status.get("length", 0) <= needed:
                continue
            data = self.get(peer, "/chain")
            if not data:
                continue
            blocks = [Block.from_dict(b) for b in data["chain"]]
            reason = check_chain(blocks, DIFFICULTY)
            if reason:
                self.event("warn", f"ignored the chain of {name_of(peer)}: {reason}")
                continue
            best, best_peer = blocks, peer
        if not best:
            return False
        with self.lock:
            old_length = len(self.blockchain.chain)
            if len(best) <= old_length and not (repair and self.blockchain.check()):
                return False
            self.blockchain.replace_chain(best)
            self.stop_mining.set()
        self.changed()
        if my_reason:
            self.event("ok", f"REPAIRED: my modified copy was replaced by the valid chain of "
                             f"{name_of(best_peer)} ({len(best)} blocks)")
        else:
            self.event("ok", f"SYNCHRONIZED: adopted the longer chain of {name_of(best_peer)} "
                             f"({old_length} -> {len(best)} blocks)")
        return True

    def sync_loop(self):
        time.sleep(1)
        if not self.sync():
            self.event("info", f"synchronization: my copy is up to date ({len(self.blockchain.chain)} blocks)")
        while True:
            time.sleep(SYNC_EVERY)
            try:
                self.sync()
            except Exception as error:      # never let the background thread die
                self.event("warn", f"synchronization error: {error}")

    def receive_chain(self, data, sender):
        """Another node proposes its whole chain: accept it only if valid and longer."""
        blocks = [Block.from_dict(b) for b in data]
        reason = check_chain(blocks, DIFFICULTY)
        if reason:
            self.event("alert", f"REFUSED the chain sent by {name_of(sender)}: {reason}")
            return {"status": "rejected", "reason": reason}
        with self.lock:
            if len(blocks) <= len(self.blockchain.chain):
                return {"status": "ignored", "reason": "not longer than my chain"}
            self.blockchain.replace_chain(blocks)
        self.changed()
        self.event("ok", f"adopted the longer chain sent by {name_of(sender)}")
        return {"status": "accepted"}

    # ----- security tests (buttons of the web page) -------------------------
    def tamper(self, tx_id, field, value, remine):
        """INTEGRITY TEST: modify a grade directly in this node's copy of the blockchain."""
        with self.lock:
            found = [(b, t) for b, t in self.blockchain.grades() if t["id"] == tx_id]
            if not found:
                return "error", "grade not found"
            block, tx = found[0]
            before = ("(encrypted record)" if self.role == "student" and tx["student"] != self.actor
                      else f"{name_of(tx['student'])} / {tx['course']}")
            if field == "student":
                tx["student"] = value
            elif field == "course":
                tx["course"] = value
            elif field == "grade":
                # Re-encrypt a new value with the AES key of the envelope: only a reader can do it
                try:
                    aes_key = envelope_key(tx["envelope"], self.actor, self.private_key)
                except PermissionError:
                    return "error", (f"{name_of(self.actor)} cannot read this grade, so cannot even "
                                     f"produce a new encrypted value")
                tx["envelope"]["data"] = encrypt_with_key(aes_key, value)
            else:
                return "error", "unknown field"
            if remine:
                block.nonce = 0
                block.proof_of_work(DIFFICULTY, threading.Event())
        self.changed()
        label = {"grade": "grade value", "student": "student", "course": "course"}[field]
        text = (f"TAMPERING TEST: changed the {label} of the record {before} in block {block.index} "
                f"to {value!r}" + (" and recomputed its proof of work" if remine else ""))
        self.event("alert", text)
        return "warn", text

    def propose_chain(self):
        """Send our (maybe modified) chain to the other nodes and report their answers."""
        with self.lock:
            data = [b.to_dict() for b in self.blockchain.chain]
        replies = self.broadcast("/chain/propose", {"chain": data, "sender": self.actor})
        lines = []
        for peer, reply in replies.items():
            if reply is None:
                lines.append(f"{name_of(peer)}: unreachable")
            else:
                lines.append(f"{name_of(peer)}: {reply['status'].upper()}"
                             + (f" ({reply['reason']})" if reply.get("reason") else ""))
        self.event("info", "sent my chain to the other nodes: " + "; ".join(lines))
        return "info", "Answers of the other nodes:\n" + "\n".join(lines)

    def forge(self, claim, student, course, value):
        """INTEGRITY TEST: try to publish a grade without being the teacher."""
        author = "teacher" if claim == "teacher" else self.actor
        tx = create_grade(author, self.private_key, student, course, value)   # signed with OUR key
        what = (f"grade {value} for {name_of(student)} in {course}, claiming to be {name_of(author)}, "
                f"signed with the key of {name_of(self.actor)}")
        replies = self.broadcast("/transaction", {"transaction": tx, "sender": self.actor})
        lines = []
        for peer, reply in replies.items():
            if reply is None:
                lines.append(f"{name_of(peer)}: unreachable")
            else:
                lines.append(f"{name_of(peer)}: {reply['status'].upper()}"
                             + (f" ({reply['reason']})" if reply.get("reason") else ""))
        self.event("info", f"FORGERY TEST: sent a {what}. Answers: " + "; ".join(lines))
        return "info", f"Sent a {what}.\nAnswers of the other nodes:\n" + "\n".join(lines)


# ---------------------------------------------------------------------------
# HTTP: web interface + API between nodes
# ---------------------------------------------------------------------------
def create_app(node):
    app = Flask(__name__)
    password = os.environ.get("ACTOR_PASSWORD")

    @app.before_request
    def login():
        """Online deployment: the actor's page and actions require its password.
        The API between nodes stays open: every grade and block is verified with signatures."""
        if not password or not (request.path == "/" or request.path.startswith("/ui/")):
            return None
        auth = request.authorization
        if auth and hmac.compare_digest(auth.password or "", password):
            return None
        return ("Login required: user name = anything, password = the password of this actor", 401,
                {"WWW-Authenticate": f'Basic realm="Node of {name_of(node.actor)}"'})

    def done(kind, text):
        node.message = (kind, text)
        node.version += 1
        return redirect("/")

    # ----- web interface -----
    @app.get("/")
    def page():
        return web.render(node)

    @app.post("/ui/publish")
    def ui_publish():
        form = request.form
        student, course = form.get("student", ""), form.get("course", "").strip()
        try:
            grade = float(form.get("grade", ""))
        except ValueError:
            return done("error", "the grade must be a number")
        if not 0 <= grade <= 20:
            return done("error", "the grade must be between 0 and 20")
        if ACTORS.get(student, {}).get("role") != "student" or not course:
            return done("error", "choose a student and a course")
        status, reason = node.publish(student, course, f"{grade:g}/20")
        if status == "added":
            return done("ok", f"Grade {grade:g}/20 published for {name_of(student)} in {course}: "
                              f"encrypted, signed and sent to the network")
        return done("error", f"Refused: {reason}")

    @app.post("/ui/sync")
    def ui_sync():
        if node.sync(repair=True):
            return done("ok", "My copy was replaced by the longest valid chain of the network")
        return done("info", "No longer (or valid) chain found: my copy is kept")

    @app.post("/ui/tamper")
    def ui_tamper():
        form = request.form
        return done(*node.tamper(form.get("tx", ""), form.get("field", ""), form.get("value", "").strip(),
                                 form.get("remine") == "on"))

    @app.post("/ui/propose")
    def ui_propose():
        return done(*node.propose_chain())

    @app.post("/ui/forge")
    def ui_forge():
        form = request.form
        return done(*node.forge(form.get("claim", "teacher"), form.get("student", ""),
                                form.get("course", COURSES[0]), form.get("grade", "20") + "/20"))

    # ----- API between nodes -----
    @app.get("/status")
    def status():
        return jsonify({"actor": node.actor, "version": node.version, "length": len(node.blockchain.chain),
                        "time": time.time()})

    @app.get("/chain")
    def chain():
        with node.lock:
            return jsonify({"actor": node.actor, "chain": [b.to_dict() for b in node.blockchain.chain]})

    @app.post("/transaction")
    def transaction():
        body = request.get_json(silent=True) or {}
        status, reason = node.receive_transaction(body.get("transaction"), name_of(body.get("sender", "?")))
        return jsonify({"status": status, "reason": reason}), (400 if status == "rejected" else 200)

    @app.post("/block")
    def block():
        body = request.get_json(silent=True) or {}
        try:
            result = node.receive_block(body["block"], body.get("sender", "?"))
        except (KeyError, TypeError, IndexError) as error:
            return jsonify({"status": "rejected", "reason": f"malformed block: {error}"}), 400
        return jsonify(result)

    @app.post("/chain/propose")
    def chain_propose():
        body = request.get_json(silent=True) or {}
        try:
            return jsonify(node.receive_chain(body["chain"], body.get("sender", "?")))
        except (KeyError, TypeError) as error:
            return jsonify({"status": "rejected", "reason": f"malformed chain: {error}"}), 400

    return app


def main():
    parser = argparse.ArgumentParser(description="Start the node of one actor.")
    # Online (Render): the actor and the port come from the environment variables ACTOR and PORT
    parser.add_argument("--actor", default=os.environ.get("ACTOR"), choices=list(ACTORS))
    args = parser.parse_args()
    if not args.actor:
        parser.error("--actor is required")

    if os.name == "nt":   # name the console window, so the user knows which node to close
        import ctypes
        ctypes.windll.kernel32.SetConsoleTitleW(f"Node of {name_of(args.actor)} - {address_of(args.actor)}")

    node = Node(args.actor)
    app = create_app(node)
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    threading.Thread(target=node.miner_loop, daemon=True).start()
    threading.Thread(target=node.sync_loop, daemon=True).start()
    node.event("info", f"web interface: {node.address}/")

    if os.environ.get("PORT"):            # online: listen on every interface, production server
        from waitress import serve
        serve(app, host="0.0.0.0", port=int(os.environ["PORT"]), threads=16)
    else:                                 # on this computer only
        app.run(host="127.0.0.1", port=ACTORS[args.actor]["port"], threaded=True)


if __name__ == "__main__":
    main()
