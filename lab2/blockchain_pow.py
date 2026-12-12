# Lab 2: Proof of Work (mining) with variable difficulty
#
# Run:  python blockchain_pow.py            (difficulty experiment from 1 to 5)
#       python blockchain_pow.py 6          (go up to difficulty 6, takes longer)

import hashlib  # cryptographic hashing (SHA-256)
import sys
import time     # timestamps and mining time


def compute_hash(index, previous_hash, data, nonce, difficulty):
    # One single hash function used by the Block and by the miner, so both
    # always compute exactly the same value. The difficulty is part of the hash:
    # otherwise an attacker could lower it to 0 on a block and skip the mining.
    block_string = f"{index}{previous_hash}{data}{nonce}{difficulty}"
    return hashlib.sha256(block_string.encode()).hexdigest()


# ---------------------------------------------------------------
# PART 2: Base classes
# ---------------------------------------------------------------
class Block:
    def __init__(self, index, previous_hash, data, nonce, difficulty=0, mining_time=0.0):
        self.index = index                  # position of the block in the chain
        self.previous_hash = previous_hash  # hash of the previous block
        self.data = data                    # data stored in the block
        self.nonce = nonce                  # number found by mining
        self.difficulty = difficulty        # number of leading zeros required for this block
        self.mining_time = mining_time      # seconds spent finding the nonce (information only)
        self.hash = self.calculate_hash()   # hash of the current block

    def calculate_hash(self):
        # SHA-256 of all the block attributes, in hexadecimal
        return compute_hash(self.index, self.previous_hash, self.data, self.nonce, self.difficulty)


class Blockchain:
    def __init__(self, difficulty=2):
        self.chain = []                 # list of all the blocks
        self.difficulty = difficulty    # number of zeros required at the start of the hash
        self.last_mining_time = 0.0     # statistics of the last mining
        self.last_attempts = 0
        self.create_genesis_block()

    def create_genesis_block(self):
        # The first block is not mined: nonce = 0
        genesis_block = Block(index=0, previous_hash="0", data=[], nonce=0, difficulty=0)
        self.chain.append(genesis_block)

    def calculate_block_hash(self, index, previous_hash, data, nonce):
        return compute_hash(index, previous_hash, data, nonce, self.difficulty)

    def find_valid_nonce(self, index, previous_hash, data):
        # Mining: try nonce = 0, 1, 2, ... until the hash starts with enough zeros
        nonce = 0
        start_time = time.time()
        target = "0" * self.difficulty

        while True:
            test_hash = self.calculate_block_hash(index, previous_hash, data, nonce)
            if test_hash.startswith(target):
                end_time = time.time()
                self.last_mining_time = end_time - start_time
                self.last_attempts = nonce + 1
                print(f"Nonce found: {nonce} in {self.last_mining_time:.2f} seconds")
                print(f"Valid hash: {test_hash}")
                return nonce
            nonce += 1

    def add_block(self, data):
        previous_block = self.chain[-1]
        index = len(self.chain)

        # Find the valid nonce
        nonce = self.find_valid_nonce(index, previous_block.hash, data)

        # Create the block with the valid nonce
        new_block = Block(
            index=index,
            previous_hash=previous_block.hash,
            data=data,
            nonce=nonce,
            difficulty=self.difficulty,
            mining_time=self.last_mining_time,
        )

        self.chain.append(new_block)
        print(f"Block {index} added with hash: {new_block.hash}")
        return new_block

    def find_problem(self):
        # Return a description of the first problem found, or None if the chain is valid
        for i in range(1, len(self.chain)):
            current_block = self.chain[i]
            previous_block = self.chain[i - 1]

            # Verify the hash of the current block
            if current_block.hash != current_block.calculate_hash():
                return f"Block {i} has been compromised (its hash does not match its content)."

            # Verify that the previous block's hash matches
            if current_block.previous_hash != previous_block.hash:
                return f"Block {i - 1} has been compromised (block {i} no longer points to it)."

            # Verify the proof of work
            if not current_block.hash.startswith("0" * current_block.difficulty):
                return f"Block {i} has no valid proof of work."
        return None

    def is_chain_valid(self):
        problem = self.find_problem()
        if problem:
            print(problem)
            return False
        return True


def display_chain(blockchain):
    for block in blockchain.chain:
        print(f"  Block Index {block.index}:")
        print(f"  Data: {block.data}")
        print(f"  Nonce: {block.nonce}")
        print(f"  Difficulty: {block.difficulty}")
        print(f"  Hash: {block.hash}")
        print(f"  Previous Hash: {block.previous_hash}")
        print()


def check(blockchain):
    if blockchain.is_chain_valid():
        print("The blockchain is valid.")
    else:
        print("The blockchain is not valid.")


def difficulty_experiment(max_difficulty=5, start_difficulty=1):
    """Mine one block per difficulty and return the measurements."""
    blockchain = Blockchain(difficulty=start_difficulty)
    results = []
    for difficulty in range(start_difficulty, max_difficulty + 1):
        blockchain.difficulty = difficulty
        print(f"\n-- Mining with difficulty {difficulty} --")
        block = blockchain.add_block(f"Experiment block, difficulty {difficulty}")
        attempts = blockchain.last_attempts
        seconds = blockchain.last_mining_time
        results.append({
            "difficulty": difficulty,
            "nonce": block.nonce,
            "attempts": attempts,
            "expected_attempts": 16 ** difficulty,
            "seconds": seconds,
            "hash": block.hash,
            "hashes_per_second": attempts / seconds if seconds > 0 else None,
        })
    return results


# ---------------------------------------------------------------
# PART 3: Testing and validation
# ---------------------------------------------------------------
if __name__ == "__main__":
    max_difficulty = int(sys.argv[1]) if len(sys.argv) > 1 else 5

    print("=" * 70)
    print("1. Creating and testing the blockchain (difficulty 3)")
    print("=" * 70)
    blockchain = Blockchain(difficulty=3)
    blockchain.add_block("Alice pays Bob 10 coins")
    blockchain.add_block("Bob pays Charlie 5 coins")
    blockchain.add_block("Charlie pays Dave 2 coins")
    blockchain.add_block("Dave pays Alice 1 coin")

    print()
    display_chain(blockchain)
    check(blockchain)

    print("\n" + "=" * 70)
    print("2. Simulating attacks")
    print("=" * 70)
    attacked = blockchain.chain[1]

    print("\nAttack 1: modify the data of block 1")
    original_data, original_nonce, original_hash = attacked.data, attacked.nonce, attacked.hash
    attacked.data = "CONTENT MODIFICATION"  # Malicious modification
    check(blockchain)

    print("\nAttack 2: modify the data AND recompute the hash (without mining)")
    attacked.hash = attacked.calculate_hash()
    print(f"New hash: {attacked.hash}")
    check(blockchain)

    print("\nAttack 3: modify the data AND re-mine block 1")
    attacked.nonce = blockchain.find_valid_nonce(attacked.index, attacked.previous_hash, attacked.data)
    attacked.hash = attacked.calculate_hash()
    check(blockchain)
    print("-> Block 1 is valid again, but block 2 still points to the old hash.")
    print("   The attacker would have to re-mine block 1 AND every block after it,")
    print("   faster than the honest network keeps adding new ones.")

    # Restore the honest block
    attacked.data, attacked.nonce, attacked.hash = original_data, original_nonce, original_hash

    print("\n" + "=" * 70)
    print(f"3. Effect of the difficulty (1 to {max_difficulty})")
    print("=" * 70)
    results = difficulty_experiment(max_difficulty)

    print("\n" + "-" * 70)
    print(f"{'Difficulty':>10} | {'Nonce':>10} | {'Expected ~16^d':>14} | {'Time (s)':>9} | Hash")
    print("-" * 70)
    for r in results:
        print(f"{r['difficulty']:>10} | {r['nonce']:>10} | {r['expected_attempts']:>14} | "
              f"{r['seconds']:>9.3f} | {r['hash'][:20]}...")

    speeds = [r["hashes_per_second"] for r in results if r["hashes_per_second"]]
    speed = max(speeds) if speeds else 0
    print("\nAnalysis:")
    print(f"- Measured speed: about {speed:,.0f} hashes per second.")
    print("- Each hexadecimal character has 16 possible values, so each extra leading zero")
    print("  makes a valid hash about 16 times rarer: ~16^d attempts on average.")
    print("- The nonce found for one block can be lucky or unlucky; the trend is what counts.")
    if speed:
        for d in (6, 7, 8):
            seconds = 16 ** d / speed
            print(f"- Estimated average time for difficulty {d}: {seconds:,.0f} s (~{seconds / 3600:.1f} h)")
    print("- Checking a block is instant (one hash), while mining it is expensive: this")
    print("  asymmetry is what makes rewriting the history too costly for an attacker.")
