"""
Blocks, grade transactions and the validation rules.

A grade transaction, as stored in a block:

    {
      "id": "...", "type": "grade", "timestamp": ...,
      "author":  "teacher",               # who publishes it (public)
      "student": "sami",                  # whose grade it is (public: the dean may see it)
      "course":  "Blockchain",            # (public: the dean may see it)
      "envelope": {                       # the grade value, encrypted (hybrid encryption)
          "data": "<'14/20' encrypted with a random AES key>",
          "keys": {"sami": "<AES key encrypted with Sami's RSA public key>",
                   "registrar": "<... with the registrar's public key>",
                   "teacher": "<... with the teacher's public key>"}
      },
      "signature": "<RSA signature of all the fields above, by the author>"
    }

Rules checked by every node (for a new transaction and for every block it receives):
- the signature matches the author's public key (no modification, no false author);
- only a teacher can publish a grade;
- the grade is readable by exactly: the student, the registrar(s) and the teacher who published it;
- a student has at most one grade per course: a published grade cannot be replaced;
- blocks: correct chaining, hash, proof of work, and signature of the node that mined it.
"""
import hashlib
import json
import time
import uuid

from config import ACTORS, actors_with_role, name_of
from crypto_utils import load_public_key, seal, sign, verify


# ---------------------------------------------------------------------------
# Grade transactions
# ---------------------------------------------------------------------------
def signed_content(tx):
    """The exact text that the author signs: every field except the signature, in a fixed order."""
    return json.dumps({k: v for k, v in tx.items() if k != "signature"}, sort_keys=True)


def readers_of(student, author):
    """Who may read the value of a grade (section 2 of the subject)."""
    return sorted({student, author, *actors_with_role("registrar")})


def create_grade(author, author_private_key, student, course, value):
    """Encrypt the value for its authorized readers, then sign (encrypt-then-sign)."""
    readers = {actor: load_public_key(actor) for actor in readers_of(student, author)}
    tx = {
        "id": str(uuid.uuid4()),
        "type": "grade",
        "author": author,
        "student": student,
        "course": course,
        "envelope": seal(value, readers),
        "timestamp": time.time(),
    }
    tx["signature"] = sign(author_private_key, signed_content(tx))
    return tx


def check_grade(tx):
    """None if the transaction is acceptable, otherwise the reason why not."""
    required = {"id", "type", "author", "student", "course", "envelope", "timestamp", "signature"}
    if not isinstance(tx, dict) or not required <= tx.keys():
        return "malformed transaction"
    if tx["type"] != "grade":
        return f"unknown transaction type {tx['type']!r}"
    try:
        author_key = load_public_key(tx["author"])
    except (FileNotFoundError, OSError, ValueError):
        return f"unknown author {tx['author']!r} (no public key)"
    if not verify(author_key, signed_content(tx), tx["signature"]):
        return (f"INVALID SIGNATURE: not signed by {name_of(tx['author'])!r} "
                f"or modified after signing")
    if ACTORS.get(tx["author"], {}).get("role") != "teacher":
        return f"{name_of(tx['author'])} is not allowed to publish grades (only a teacher can)"
    if ACTORS.get(tx["student"], {}).get("role") != "student":
        return f"{tx['student']!r} is not a student"
    if not isinstance(tx["course"], str) or not tx["course"].strip():
        return "missing course"
    keys = tx["envelope"].get("keys") if isinstance(tx["envelope"], dict) else None
    if not isinstance(keys, dict) or sorted(keys) != readers_of(tx["student"], tx["author"]):
        return "the grade must be encrypted for exactly the student, the registrar and its teacher"
    return None


def pair(tx):
    return tx["student"], tx["course"]


def duplicate_reason(tx):
    return (f"{name_of(tx['student'])} already has a grade in {tx['course']}: "
            f"a published grade cannot be replaced")


# ---------------------------------------------------------------------------
# Block
# ---------------------------------------------------------------------------
class Block:
    def __init__(self, index, transactions, previous_hash, miner, timestamp=None, nonce=0):
        self.index = index
        self.transactions = transactions        # list of grade transactions
        self.previous_hash = previous_hash
        self.miner = miner                      # actor whose node mined the block
        self.timestamp = time.time() if timestamp is None else timestamp
        self.nonce = nonce
        self.hash = self.compute_hash()
        self.signature = None                   # miner's RSA signature of the hash

    def header(self):
        return json.dumps({
            "index": self.index,
            "transactions": self.transactions,
            "previous_hash": self.previous_hash,
            "miner": self.miner,
            "timestamp": self.timestamp,
        }, sort_keys=True)

    def compute_hash(self, header=None):
        return hashlib.sha256(f"{header or self.header()}{self.nonce}".encode()).hexdigest()

    def proof_of_work(self, difficulty, stop_event):
        """Increase the nonce until the hash starts with `difficulty` zeros.
        Returns the hash, or None if stop_event is set (another node found the block first)."""
        header = self.header()
        target = "0" * difficulty
        self.hash = self.compute_hash(header)
        while not self.hash.startswith(target):
            if stop_event.is_set():
                return None
            self.nonce += 1
            self.hash = self.compute_hash(header)
        return self.hash

    def to_dict(self):
        return {"index": self.index, "transactions": self.transactions, "previous_hash": self.previous_hash,
                "miner": self.miner, "timestamp": self.timestamp, "nonce": self.nonce,
                "hash": self.hash, "signature": self.signature}

    @staticmethod
    def from_dict(data):
        block = Block(data["index"], data["transactions"], data["previous_hash"], data["miner"],
                      data["timestamp"], data["nonce"])
        block.hash = data["hash"]               # keep the received hash: validation recomputes it
        block.signature = data.get("signature")
        return block


def genesis_block():
    # Same fixed content on every node
    return Block(0, [], "0", miner="genesis", timestamp=0)


def check_block(block, previous, taken, difficulty):
    """None if `block` can follow `previous`, otherwise the reason why not.
    `taken` = the (student, course) pairs already graded in the blocks before it."""
    if block.index != previous.index + 1:
        return f"wrong index {block.index} (expected {previous.index + 1})"
    if block.previous_hash != previous.hash:
        return f"previous_hash does not match the hash of block {previous.index}"
    if block.hash != block.compute_hash():
        return "the hash does not match the content: the block was MODIFIED"
    if not block.hash.startswith("0" * difficulty):
        return f"no proof of work (the hash does not start with {difficulty} zeros)"
    seen = set()
    for tx in block.transactions:
        reason = check_grade(tx)
        if reason:
            return f"grade {str(tx.get('id'))[:8]}: {reason}"
        if pair(tx) in taken or pair(tx) in seen:
            return duplicate_reason(tx)
        seen.add(pair(tx))
    try:
        miner_key = load_public_key(block.miner)
    except (FileNotFoundError, OSError, ValueError):
        return f"unknown miner {block.miner!r}"
    if not block.signature or not verify(miner_key, block.hash, block.signature):
        return f"INVALID SIGNATURE of the miner {name_of(block.miner)!r}"
    return None


def chain_report(blocks, difficulty):
    """One entry per block: None if the block is valid, otherwise the reason."""
    if not blocks or blocks[0].to_dict() != genesis_block().to_dict():
        return ["different genesis block"] + [None] * (len(blocks) - 1)
    report, taken = [None], set()
    for previous, block in zip(blocks, blocks[1:]):
        report.append(check_block(block, previous, taken, difficulty))
        taken |= {pair(tx) for tx in block.transactions if isinstance(tx, dict) and "student" in tx}
    return report


def check_chain(blocks, difficulty):
    """None if the whole chain is valid, otherwise 'block N: reason' for the first invalid block."""
    for index, reason in enumerate(chain_report(blocks, difficulty)):
        if reason:
            return f"block {index}: {reason}"
    return None


# ---------------------------------------------------------------------------
# Blockchain: the chain and the pending transactions of one node
# ---------------------------------------------------------------------------
class Blockchain:
    def __init__(self, difficulty):
        self.difficulty = difficulty
        self.chain = [genesis_block()]
        self.pending = []

    @property
    def last_block(self):
        return self.chain[-1]

    def check(self):
        return check_chain(self.chain, self.difficulty)

    def grades(self, blocks=None):
        """[(block, tx)] for every grade in the chain."""
        return [(block, tx) for block in (blocks or self.chain) for tx in block.transactions]

    def taken(self, blocks=None):
        return {pair(tx) for _, tx in self.grades(blocks)}

    def add_transaction(self, tx):
        """Returns (status, reason) with status 'added', 'known' or 'rejected'."""
        if tx["id"] in {t["id"] for _, t in self.grades()} | {t["id"] for t in self.pending}:
            return "known", None
        if pair(tx) in self.taken() | {pair(t) for t in self.pending}:
            return "rejected", duplicate_reason(tx)
        self.pending.append(tx)
        return "added", None

    def add_block(self, block):
        self.chain.append(block)
        self._clean_pending()

    def replace_last_block(self, block):
        """Fork at the same height: swap our last block for `block`."""
        old = self.chain.pop()
        self.pending = old.transactions + self.pending
        self.add_block(block)

    def replace_chain(self, blocks):
        # grades of our old chain that the new chain does not contain go back to pending
        # (only if they are still valid: a modified copy is simply dropped)
        orphans = [tx for _, tx in self.grades() if check_grade(tx) is None]
        self.chain = blocks
        self.pending = orphans + self.pending
        self._clean_pending()

    def _clean_pending(self):
        """Drop pending grades already in the chain (or whose student/course is already graded)."""
        in_chain = {t["id"] for _, t in self.grades()}
        taken = self.taken()
        kept, seen = [], set()
        for tx in self.pending:
            if tx["id"] in in_chain or pair(tx) in taken or pair(tx) in seen:
                continue
            seen.add(pair(tx))
            kept.append(tx)
        self.pending = kept

    # ----- saving to disk ---------------------------------------------------
    def to_dict(self):
        return {"chain": [b.to_dict() for b in self.chain], "pending": self.pending}

    def load_dict(self, data):
        self.chain = [Block.from_dict(b) for b in data["chain"]]
        self.pending = data.get("pending", [])
