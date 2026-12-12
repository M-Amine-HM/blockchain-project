"""
Lab 4 - Automatic demonstration.

Starts 3 nodes (A, B, C) as separate processes on ports 5000-5002, connects
them, sends transactions to different nodes, makes all nodes mine in
competition, attacks the network with forged blocks, adds a late node D that
synchronises with the longest chain rule, then checks that everything agrees.

    python run_demo.py            # stops the nodes at the end
    python run_demo.py --keep     # keeps them running: open http://127.0.0.1:5000 ... 5003

Each node writes its own log in logs/node_X.log.
"""
import argparse
import subprocess
import sys
import threading
import time
from pathlib import Path

import requests

from node import Block

HERE = Path(__file__).resolve().parent
NODE_SCRIPT = HERE / "node.py"
LOGS = HERE / "logs"
NODES = {"A": 5000, "B": 5001, "C": 5002}
LATE_NODE = ("D", 5003)


def url(name):
    port = NODES.get(name) or LATE_NODE[1]
    return f"http://127.0.0.1:{port}"


def title(text):
    print("\n" + "=" * 72 + f"\n{text}\n" + "=" * 72)


def start_node(name, port, difficulty, peers=""):
    LOGS.mkdir(exist_ok=True)
    log = open(LOGS / f"node_{name}.log", "w", encoding="utf-8")
    command = [sys.executable, "-u", str(NODE_SCRIPT), "--name", name, "--port", str(port),
               "--difficulty", str(difficulty)]
    if peers:
        command += ["--peers", peers]
    process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, cwd=HERE)
    for _ in range(50):
        try:
            requests.get(f"http://127.0.0.1:{port}/chain", timeout=1)
            return process
        except requests.RequestException:
            time.sleep(0.2)
    raise RuntimeError(f"node {name} did not start, see logs/node_{name}.log")


def get(name, path):
    return requests.get(url(name) + path, timeout=10).json()


def post(name, path, body=None, timeout=10):
    response = requests.post(url(name) + path, json=body or {}, timeout=timeout)
    return response.status_code, response.json()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--difficulty", type=int, default=5)
    parser.add_argument("--keep", action="store_true", help="keep the nodes running at the end")
    args = parser.parse_args()

    processes = []
    try:
        title("1. Starting 3 independent nodes (one Flask process each)")
        for name, port in NODES.items():
            processes.append(start_node(name, port, args.difficulty))
            print(f"Node {name} running on {url(name)}")

        title("2. Building the peer-to-peer network")
        post("A", "/nodes/register", {"peers": [url("B"), url("C")]})
        for name in NODES:
            print(f"Node {name} peers: {get(name, '/peers')['peers']}")

        title("3. Transactions sent to different nodes, then competitive mining")
        rounds = [
            ("A", "Alice", "Alice sends 10 coins to Bob"),
            ("B", "Bob", "Bob sends 4 coins to Charlie"),
            ("C", "Charlie", "Charlie sends 2 coins to Alice"),
            ("A", "Alice", "Alice sends 1 coin to Dave"),
            ("B", "Dave", "Dave sends 3 coins to Bob"),
        ]
        for entry, sender, data in rounds:
            print(f"\n-> POST {url(entry)}/transaction  ({sender}: {data})")
            post(entry, "/transaction", {"sender": sender, "data": data})
            pending = {name: len(get(name, "/pending")["pending"]) for name in NODES}
            print(f"   pending transactions on each node after propagation: {pending}")
            print(f"-> POST {url(entry)}/mine/network  (all nodes mine at the same time)")
            _, result = post(entry, "/mine/network", timeout=600)
            for peer, reply in result["results"].items():
                reply.setdefault("node", peer)
                if reply["status"] == "won":
                    detail = f"found a valid block (nonce {reply['nonce']}, {reply['seconds']}s)"
                elif reply["status"] == "lost":
                    detail = (f"stopped mining after {reply['seconds']}s: received the block of "
                              f"{reply['winner']} on /bloc_recu")
                else:
                    detail = f"{reply['status']} {reply.get('error', '')}"
                print(f"   node {reply.get('node', '?')}: {detail}")
            print(f"   WINNER of block {result['index']} (kept by every node): node {result['winner']}")

        title("4. Attacks: forged blocks sent to /bloc_recu")
        chain = get("A", "/chain")["chain"]
        last = Block.from_dict(chain[-1])

        print("Attack 1: block without proof of work")
        fake = Block(last.index + 1, [{"id": "fake-1", "type": "transfer", "sender": "Mallory",
                                       "data": "Mallory receives 1000 coins"}], last.hash, "Mallory")
        status, reply = post("B", "/bloc_recu", {"block": fake.to_dict(), "sender": "Mallory"})
        print(f"   HTTP {status}: {reply}")

        print("Attack 2: correctly mined block, modified after mining")
        honest = Block(last.index + 1, [{"id": "fake-2", "type": "transfer", "sender": "Mallory",
                                         "data": "Mallory sends 1 coin to Bob"}], last.hash, "Mallory")
        honest.proof_of_work(args.difficulty, threading.Event())
        forged = honest.to_dict()
        forged["transactions"][0]["data"] = "Bob sends 1000 coins to Mallory"
        status, reply = post("C", "/bloc_recu", {"block": forged, "sender": "Mallory"})
        print(f"   HTTP {status}: {reply}")

        title("5. Late node D joins and applies the longest chain rule")
        processes.append(start_node(*LATE_NODE, args.difficulty, peers=url("A")))
        time.sleep(2)
        print(f"Node D peers: {get('D', '/peers')['peers']}")
        print(f"Node D chain length: {get('D', '/chain')['length']} (it downloaded the longest valid chain)")

        title("6. Verification")
        names = list(NODES) + [LATE_NODE[0]]
        chains = {name: get(name, "/chain") for name in names}
        lengths = {name: c["length"] for name, c in chains.items()}
        last_hashes = {c["chain"][-1]["hash"] for c in chains.values()}
        all_valid = all(c["valid"] for c in chains.values())
        scores = get("A", "/scores")["scores"]
        mined = lengths["A"] - 1

        def show(ok, text):
            print(f"[{'OK' if ok else 'FAILED'}] {text}")

        show(len(set(lengths.values())) == 1, f"all nodes have the same length: {lengths}")
        show(len(last_hashes) == 1, "all nodes have the same last block")
        show(all_valid, "all chains are valid")
        show(sum(scores.values()) == mined,
             f"sum of scores {scores} = {sum(scores.values())} = mined blocks without genesis ({mined})")
        show(not any(tx["id"].startswith("fake") for b in chains["A"]["chain"] for tx in b["transactions"]),
             "no forged transaction was accepted")

        if args.keep:
            print("\nNodes are still running. Dashboards:")
            for name in names:
                print(f"  {url(name)}")
            print("Press Ctrl+C to stop them.")
            while True:
                time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        for process in processes:
            process.terminate()
        print("\nNodes stopped. Logs are in", LOGS)


if __name__ == "__main__":
    main()
