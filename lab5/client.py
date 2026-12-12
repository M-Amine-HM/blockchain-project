"""
Lab 5 - User tool.

    python client.py keys scolarite ali sarra
        create an RSA key pair for each user (cles/<name>_privee.pem / _publique.pem)

    python client.py send --sender scolarite --recipients ali scolarite --file data/releve_ali.json
        encrypt the transcript for the recipients, sign it, send it to a node

    python client.py read --user ali
        decrypt every transcript addressed to ali (with ali's private key)
    python client.py read --user ali --key cles/sarra_privee.pem
        same, but with somebody else's private key: decryption fails

    python client.py block --index 1
        show a block as stored on the blockchain (encrypted)

Add --node http://IP:PORT to talk to another node (default http://127.0.0.1:5000).
"""
import argparse
import json
from pathlib import Path

import requests

from crypto_outils import (charger_cle_privee, charger_cle_privee_fichier, charger_cle_publique, cle_existe,
                           generer_paire_rsa, verifier_signature)
from transactions import create_transcript_transaction, read_transaction, signed_content

DEFAULT_NODE = "http://127.0.0.1:5000"


def create_keys(names):
    for name in names:
        if cle_existe(name):
            print(f"{name}: key pair already exists")
        else:
            generer_paire_rsa(name)
            print(f"{name}: key pair created (cles/{name}_privee.pem is SECRET, "
                  f"cles/{name}_publique.pem can be shared)")


def send_transcript(node, sender, recipients, text, private_key=None):
    """Encrypt + sign + POST. Returns (http status, reply, transaction)."""
    private_key = private_key or charger_cle_privee(sender)
    transaction = create_transcript_transaction(sender, private_key, recipients, text)
    response = requests.post(f"{node}/transaction", json={"transaction": transaction}, timeout=10)
    return response.status_code, response.json(), transaction


def transcripts(node):
    chain = requests.get(f"{node}/chain", timeout=10).json()["chain"]
    for block in chain:
        for tx in block["transactions"]:
            if tx.get("type") == "transcript":
                yield block["index"], tx


def read_transcripts(node, user, key_file=None):
    private_key = charger_cle_privee_fichier(key_file) if key_file else charger_cle_privee(user)
    key_label = key_file or f"cles/{user}_privee.pem"
    print(f"{user} reads the blockchain of {node} with the key {key_label}")
    for index, tx in transcripts(node):
        signature_ok = verifier_signature(charger_cle_publique(tx["sender"]), signed_content(tx), tx["signature"])
        print(f"\n  block {index}, transaction {tx['id'][:8]}: {tx['sender']} -> {tx['recipients']}, "
              f"signature {'VALID' if signature_ok else 'INVALID'}")
        try:
            text = read_transaction(tx, user, private_key)
            print(f"  DECRYPTED: {text}")
        except PermissionError:
            print(f"  {user} is not a recipient: only the ciphertext is visible "
                  f"({tx['envelope']['donnees'][:40]}...)")
        except ValueError:
            print("  DECRYPTION FAILED: wrong private key")


def main():
    parser = argparse.ArgumentParser(description="Lab 5 user tool")
    parser.add_argument("--node", default=DEFAULT_NODE)
    commands = parser.add_subparsers(dest="command", required=True)

    keys = commands.add_parser("keys", help="create RSA key pairs")
    keys.add_argument("names", nargs="+")

    send = commands.add_parser("send", help="send an encrypted, signed transcript")
    send.add_argument("--sender", required=True)
    send.add_argument("--recipients", nargs="+", required=True)
    group = send.add_mutually_exclusive_group(required=True)
    group.add_argument("--file")
    group.add_argument("--text")

    read = commands.add_parser("read", help="decrypt the transcripts addressed to a user")
    read.add_argument("--user", required=True)
    read.add_argument("--key", help="private key file to use (default: the user's own key)")

    block = commands.add_parser("block", help="show a block as stored (encrypted)")
    block.add_argument("--index", type=int, required=True)

    args = parser.parse_args()
    if args.command == "keys":
        create_keys(args.names)
    elif args.command == "send":
        text = Path(args.file).read_text(encoding="utf-8") if args.file else args.text
        status, reply, _ = send_transcript(args.node, args.sender, args.recipients, text)
        print(f"HTTP {status}: {reply}")
    elif args.command == "read":
        read_transcripts(args.node, args.user, args.key)
    elif args.command == "block":
        chain = requests.get(f"{args.node}/chain", timeout=10).json()["chain"]
        print(json.dumps(chain[args.index], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
