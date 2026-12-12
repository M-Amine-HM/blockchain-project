"""
Lab 5 - Signed and encrypted transactions.

Protected data: student transcripts (grades, average, rank, comments).
A transaction stored on the blockchain looks like:

    {
      "id": "...", "type": "transcript", "timestamp": ...,
      "sender": "scolarite",                  # who issues it (public)
      "recipients": ["ali", "scolarite"],     # who may read it (public)
      "envelope": {                           # the transcript, encrypted (hybrid)
          "donnees": "<transcript encrypted with a random AES key>",
          "cles": {"ali": "<AES key encrypted with Ali's RSA public key>",
                   "scolarite": "<AES key encrypted with the school's RSA public key>"}
      },
      "signature": "<RSA signature of all the fields above, by the sender>"
    }

Encrypt-then-sign: the signature covers the encrypted envelope, so every node
can check it without being able to read the transcript.
"""
import json
import time
import uuid

from crypto_outils import charger_cle_publique, creer_enveloppe, ouvrir_enveloppe, signer, verifier_signature

# Only these users may issue transcripts (a student cannot write their own grades)
AUTHORIZED_ISSUERS = {"scolarite"}


def signed_content(transaction):
    """The exact text that is signed: every field except the signature, in a fixed order."""
    return json.dumps({k: v for k, v in transaction.items() if k != "signature"},
                      sort_keys=True, ensure_ascii=False)


def create_transcript_transaction(sender, sender_private_key, recipients, text):
    envelope = creer_enveloppe(text, {name: charger_cle_publique(name) for name in recipients})
    transaction = {
        "id": str(uuid.uuid4()),
        "type": "transcript",
        "sender": sender,
        "recipients": sorted(recipients),
        "envelope": envelope,
        "timestamp": time.time(),
    }
    transaction["signature"] = signer(sender_private_key, signed_content(transaction))
    return transaction


def check_transaction(transaction):
    """Return None if the transaction is acceptable, otherwise the reason why not."""
    required = {"id", "type", "sender", "recipients", "envelope", "timestamp", "signature"}
    if not required <= transaction.keys():
        return f"missing fields: {sorted(required - transaction.keys())}"
    if transaction["type"] != "transcript":
        return f"unknown transaction type {transaction['type']!r}"
    try:
        public_key = charger_cle_publique(transaction["sender"])
    except FileNotFoundError:
        return f"unknown sender {transaction['sender']!r} (no public key)"
    if not verifier_signature(public_key, signed_content(transaction), transaction["signature"]):
        return f"INVALID SIGNATURE: not signed by {transaction['sender']!r} or modified after signing"
    if transaction["sender"] not in AUTHORIZED_ISSUERS:
        return f"{transaction['sender']!r} is not allowed to issue transcripts"
    if set(transaction["envelope"].get("cles", {})) != set(transaction["recipients"]):
        return "the envelope keys do not match the recipients"
    return None


def read_transaction(transaction, name, private_key):
    """Decrypt the transcript. Raises PermissionError (not a recipient) or ValueError (wrong key)."""
    return ouvrir_enveloppe(transaction["envelope"], name, private_key)
