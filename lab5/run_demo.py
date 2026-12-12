"""
Lab 5 - Automatic demonstration of the 5 required proofs.

Starts 3 nodes (A, B, C), the school ("scolarite") publishes encrypted and
signed transcripts for Ali and Sarra, the nodes mine them, then:

    PROOF 1  encrypted data inside a block
    PROOF 2  decryption by the authorized person
    PROOF 3  failed decryption with a wrong key
    PROOF 4  verified signatures
    PROOF 5  rejected signatures (forged transactions and blocks)

    python run_demo.py           # stops the nodes at the end
    python run_demo.py --keep    # keeps them running: http://127.0.0.1:5000 ... 5002
"""
import argparse
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

import requests

from client import create_keys, read_transcripts, send_transcript, transcripts
from crypto_outils import charger_cle_privee, charger_cle_publique, signer, verifier_signature
from node import Block
from transactions import create_transcript_transaction, read_transaction, signed_content

HERE = Path(__file__).resolve().parent
LOGS = HERE / "logs"
NODES = {"A": 5000, "B": 5001, "C": 5002}


def url(name):
    return f"http://127.0.0.1:{NODES[name]}"


def title(text):
    print("\n" + "=" * 76 + f"\n{text}\n" + "=" * 76)


def shorten(value, size=60):
    """Cut long strings so that a block fits on the screen."""
    if isinstance(value, str):
        return value if len(value) <= size else value[:size] + "..."
    if isinstance(value, dict):
        return {k: shorten(v, size) for k, v in value.items()}
    if isinstance(value, list):
        return [shorten(v, size) for v in value]
    return value


def start_node(name, port, difficulty):
    LOGS.mkdir(exist_ok=True)
    log = open(LOGS / f"node_{name}.log", "w", encoding="utf-8")
    process = subprocess.Popen([sys.executable, "-u", str(HERE / "node.py"), "--name", name,
                                "--port", str(port), "--difficulty", str(difficulty)],
                               stdout=log, stderr=subprocess.STDOUT, cwd=HERE)
    for _ in range(50):
        try:
            requests.get(f"http://127.0.0.1:{port}/chain", timeout=1)
            return process
        except requests.RequestException:
            time.sleep(0.2)
    raise RuntimeError(f"node {name} did not start, see logs/node_{name}.log")


def post_transaction(node, transaction):
    response = requests.post(f"{node}/transaction", json={"transaction": transaction}, timeout=10)
    return response.status_code, response.json()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--difficulty", type=int, default=4)
    parser.add_argument("--keep", action="store_true")
    args = parser.parse_args()

    processes = []
    try:
        title("0. Keys: every user and every node has its own RSA key pair")
        create_keys(["scolarite", "ali", "sarra"])
        for name, port in NODES.items():
            processes.append(start_node(name, port, args.difficulty))
            print(f"node {name}: running on {url(name)}, key pair cles/node_{name}_privee.pem / _publique.pem")
        requests.post(f"{url('A')}/nodes/register", json={"peers": [url("B"), url("C")]}, timeout=10)

        title("1. The school publishes two encrypted and signed transcripts")
        for student in ("ali", "sarra"):
            text = (HERE / "data" / f"releve_{student}.json").read_text(encoding="utf-8").strip()
            status, reply, _ = send_transcript(url("A"), "scolarite", [student, "scolarite"], text)
            print(f"transcript of {student} -> node A: HTTP {status} {reply['status']}")
        pending = {n: len(requests.get(f"{url(n)}/pending", timeout=5).json()["pending"]) for n in NODES}
        print(f"pending transactions on each node (each one checked the signature): {pending}")

        result = requests.post(f"{url('A')}/mine/network", timeout=600).json()
        print(f"block {result['index']} mined by node {result['winner']}, signed by it, "
              f"accepted by the other nodes after checking every signature")
        time.sleep(0.5)

        index, tx_ali = next((i, tx) for i, tx in transcripts(url("C")) if "ali" in tx["recipients"])
        block = requests.get(f"{url('C')}/chain", timeout=5).json()["chain"][index]

        title(f"PROOF 1 - Encrypted data inside block {index} (as stored on node C)")
        print(json.dumps(shorten(block), indent=2, ensure_ascii=False))
        print("\nThe grades never appear in clear: only 'donnees' (AES ciphertext) and one RSA-encrypted")
        print("AES key per recipient. The sender and recipients stay public so the network can route.")

        title("PROOF 2 - Decryption by the authorized person (Ali, with his private key)")
        read_transcripts(url("C"), "ali")

        title("PROOF 3 - Failed decryption with a wrong key")
        sarra_key = charger_cle_privee("sarra")
        print("a) Sarra reads the blockchain with her own key:")
        read_transcripts(url("C"), "sarra")
        print("\nb) Sarra tries to open the AES key reserved for Ali, using HER private key:")
        try:
            read_transaction(tx_ali, "ali", sarra_key)
            print("   decrypted?! (should not happen)")
        except ValueError:
            print("   DECRYPTION FAILED: RSA refuses, this AES key was encrypted for Ali's public key")
        print("\nc) Same thing with the client tool (python client.py read --user ali --key cles/sarra_privee.pem):")
        read_transcripts(url("C"), "ali", str(HERE / "cles" / "sarra_privee.pem"))

        title("PROOF 4 - Verified signatures")
        school_key = charger_cle_publique("scolarite")
        ok = verifier_signature(school_key, signed_content(tx_ali), tx_ali["signature"])
        print(f"signature of the transcript by 'scolarite', checked with cles/scolarite_publique.pem: "
              f"{'VALID' if ok else 'INVALID'}")
        miner_key = charger_cle_publique(f"node_{block['miner']}")
        ok = verifier_signature(miner_key, block["hash"], block["signature"])
        print(f"signature of block {index} by its miner node {block['miner']}: {'VALID' if ok else 'INVALID'}")
        print("every node also checked them before accepting (see logs/node_*.log: 'signature ... OK')")

        title("PROOF 5 - Rejected signatures")
        print("a) Sarra intercepts Ali's transcript transaction and adds herself to the recipients:")
        fresh = create_transcript_transaction("scolarite", charger_cle_privee("scolarite"), ["ali", "scolarite"],
                                              "{\"etudiant\": \"Ali\", \"moyenne\": 14.5}")
        tampered = json.loads(json.dumps(fresh))
        tampered["recipients"].append("sarra")
        status, reply = post_transaction(url("B"), tampered)
        print(f"   HTTP {status}: {reply['reason']}")

        print("b) Sarra writes herself a fake transcript and signs it with HER key, pretending to be the school:")
        fake = create_transcript_transaction("sarra", sarra_key, ["sarra"], "{\"etudiant\": \"Sarra\", \"moyenne\": 20}")
        fake["sender"] = "scolarite"
        status, reply = post_transaction(url("B"), fake)
        print(f"   HTTP {status}: {reply['reason']}")

        print("c) Same fake transcript, honestly signed as 'sarra':")
        fake = create_transcript_transaction("sarra", sarra_key, ["sarra"], "{\"etudiant\": \"Sarra\", \"moyenne\": 20}")
        status, reply = post_transaction(url("B"), fake)
        print(f"   HTTP {status}: {reply['reason']}")

        print("d) A mined block containing the tampered transaction, claiming to come from node A,")
        print("   but signed with Sarra's key (she does not have node A's private key):")
        last = Block.from_dict(requests.get(f"{url('C')}/chain", timeout=5).json()["chain"][-1])
        forged = Block(last.index + 1, [tampered], last.hash, "A")
        forged.proof_of_work(args.difficulty, threading.Event())
        forged.signature = signer(sarra_key, forged.hash)
        response = requests.post(f"{url('C')}/bloc_recu", json={"block": forged.to_dict(), "sender": "sarra"},
                                 timeout=10)
        print(f"   HTTP {response.status_code}: {response.json()['reason']}")

        title("6. Verification")
        chains = {n: requests.get(f"{url(n)}/chain", timeout=5).json() for n in NODES}
        same = len({c["chain"][-1]["hash"] for c in chains.values()}) == 1
        print(f"[{'OK' if same else 'FAILED'}] all nodes have the same chain "
              f"(lengths {[c['length'] for c in chains.values()]})")
        print(f"[{'OK' if all(c['valid'] for c in chains.values()) else 'FAILED'}] all chains are valid "
              f"(hashes, proof of work, miner signatures, transaction signatures)")

        if args.keep:
            print("\nNodes are still running:", ", ".join(url(n) for n in NODES), "- Ctrl+C to stop.")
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
