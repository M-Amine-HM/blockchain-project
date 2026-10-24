# Importing libraries
import hashlib  # cryptographic hashing (SHA-256)
import time     # timestamp management


# Definition of the Block class
class Block:
    def __init__(self, index, previous_hash, data, timestamp=None):
        self.index = index                          # The index of the block
        self.previous_hash = previous_hash          # The hash of the previous block
        self.data = data                            # The transactions in the block
        self.timestamp = timestamp or time.time()   # Timestamp of the block
        self.hash = self.calculate_hash()           # The hash of the current block

    def calculate_hash(self):
        # Combine the block data to create a hash
        block_string = f"{self.index}{self.previous_hash}{self.data}{self.timestamp}"
        # Hash of the block
        return hashlib.sha256(block_string.encode()).hexdigest()


# Definition of the Blockchain class
class Blockchain:
    def __init__(self):
        self.chain = []                 # The list of blocks in the blockchain
        self.create_genesis_block()     # Create the first block

    def create_genesis_block(self):
        # Create the first block of the blockchain
        genesis_block = Block(index=0, previous_hash="0", data=[])
        self.chain.append(genesis_block)

    def add_block(self, data):
        # Add a new block to the blockchain
        previous_block = self.chain[-1]
        new_block = Block(
            index=len(self.chain),
            previous_hash=previous_block.hash,
            data=data,
        )
        self.chain.append(new_block)

    def is_chain_valid(self):
        # Check the integrity of the blockchain by comparing hashes
        for i in range(1, len(self.chain)):
            current_block = self.chain[i]
            previous_block = self.chain[i - 1]

            # Verify the hash of the current block
            if current_block.hash != current_block.calculate_hash():
                print(f"Block {i} has been compromised.")
                return False

            # Verify that the previous block's hash matches
            if current_block.previous_hash != previous_block.hash:
                print(f"Block {i - 1} has been compromised.")
                return False

        return True


# ---------------------------------------------------------------
# PART 3: Testing and Validation
# ---------------------------------------------------------------
if __name__ == "__main__":
    # Example of use:
    blockchain = Blockchain()

    # Add blocks with transactions
    blockchain.add_block("Alice pays Bob 10 coins")
    blockchain.add_block("Bob pays Charlie 5 coins")
    blockchain.add_block("Charlie pays Dave 2 coins")
    blockchain.add_block("Dave pays Alice 1 coin")

    # Display the blocks
    for block in blockchain.chain:
        print(f"Block Index {block.index}:")
        print(f"  Data: {block.data}")
        print(f"  Hash: {block.hash}")
        print(f"  Previous Hash: {block.previous_hash}")
        print()

    # Verify the integrity of the blockchain
    if blockchain.is_chain_valid():
        print("The blockchain is valid.")
    else:
        print("The blockchain is not valid.")

    # Simulate an attack: modify a transaction in an existing block
    print("\n--- Simulating an attack on block 1 ---")
    blockchain.chain[1].data = "CONTENT MODIFICATION"  # Malicious modification

    # Verify integrity again
    if blockchain.is_chain_valid():
        print("The blockchain is valid.")
    else:
        print("The blockchain is not valid.")
# Display the blocks
    for block in blockchain.chain:
        print(f"Block Index {block.index}:")
        print(f"  Data: {block.data}")
        print(f"  Hash: {block.hash}")
        print(f"  Previous Hash: {block.previous_hash}")
        print()
